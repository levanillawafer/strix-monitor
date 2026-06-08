"""
Strix Halo System Monitor - Main Application
A real-time system monitoring dashboard for AMD Strix Halo APU systems.
"""

import logging
import signal
import sys
import time
from functools import lru_cache
from threading import Lock, Thread
import os
import secrets
import socket
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from flask_socketio import SocketIO

# Strix.Monitor reads from sysfs (/sys) and procfs (/proc), which only exist on Linux.
# Fail fast with a clear message rather than letting downstream imports throw a
# confusing FileNotFoundError on Windows or macOS.
if not sys.platform.startswith('linux'):
    print("ERROR: Strix.Monitor requires Linux.", file=sys.stderr)
    print(f"Detected platform: {sys.platform}", file=sys.stderr)
    print("See README for platform support details.", file=sys.stderr)
    sys.exit(1)

# Import our modules
from config import ConfigError, VERSION, get_cached_config, load_config, save_config
from system_stats import (
    get_cpu_stats,
    get_all_gpu_metrics,
    get_network_stats,
    get_system_uptime,
    get_top_processes,
    get_unified_memory,
)
import historical

# Import database module if available
try:
    from database import MetricsDB
    DATABASE_AVAILABLE = True
except ImportError:
    DATABASE_AVAILABLE = False
    # Will setup logger below to log this warning

logger = logging.getLogger(__name__)

if not DATABASE_AVAILABLE:
    logger.warning("database.py not found - historical data features disabled")

# Flask app setup
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get(
    'STRIX_SECRET_KEY', 
    secrets.token_hex(32)
)
if 'STRIX_SECRET_KEY' not in os.environ:
    logger.warning("STRIX_SECRET_KEY not set in environment — using random key. Sessions will not persist across server restarts.")

# Allow all origins for SocketIO so LAN connections work seamlessly.
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    compression_threshold=1024,
    async_mode='threading'
)

# Global database instance
db = None

# Track active client count
active_clients = 0
client_lock = Lock()

# Metrics buffer for batched database writes
metrics_buffer = []
buffer_lock = Lock()

# Shutdown flag
shutdown_flag = False


@lru_cache(maxsize=1)
def get_hostname_display():
    """Get the bare hostname."""
    try:
        return socket.gethostname()
    except Exception:
        return "unknown-host"

def signal_handler(sig, frame):
    """Handle shutdown signals gracefully."""
    global shutdown_flag
    logger.info(f"Received signal {sig}, initiating graceful shutdown...")
    shutdown_flag = True
    
    # Flush any remaining buffered metrics
    flush_metrics_buffer()
    
    # Close database connection
    if db:
        logger.info("Closing database connection...")
        db.close()
    
    logger.info("Shutdown complete")
    sys.exit(0)

# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    global active_clients
    with client_lock:
        active_clients += 1
    logger.info(f"Client connected. Total active clients: {active_clients}")

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    global active_clients
    with client_lock:
        active_clients = max(0, active_clients - 1)
    logger.info(f"Client disconnected. Total active clients: {active_clients}")
    if active_clients == 0:
        flush_metrics_buffer()

def has_active_clients():
    """Check if there are any active clients."""
    with client_lock:
        return active_clients > 0

def flush_metrics_buffer():
    """Flush buffered metrics to database."""
    global metrics_buffer
    
    if not db or not metrics_buffer:
        return
    
    with buffer_lock:
        if metrics_buffer:
            try:
                success = db.store_batch(metrics_buffer)
                if success:
                    logger.debug(f"Flushed {len(metrics_buffer)} buffered metrics to database")
                metrics_buffer = []
            except Exception as e:
                logger.error(f"Error flushing metrics buffer: {e}")
                metrics_buffer = []

def initialize_database():
    """Initialize database at startup if enabled."""
    global db
    config = get_cached_config()
    
    if config.get('enable_database') and DATABASE_AVAILABLE:
        try:
            db = MetricsDB(config['db_path'], config['db_retention_days'])
            logger.info(f"Database initialized: {config['db_path']}")
            
            # Cleanup old data at startup
            deleted = db.cleanup_old_data()
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old records from database")
            
            # Clean up corrupted/NULL data left by previous serialization bug
            corrupted = db.cleanup_corrupted_data()
            if corrupted > 0:
                logger.info(f"Cleaned up {corrupted} corrupted records (NULL GPU metrics) from database")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            db = None
    else:
        logger.info("Database disabled or not available")
        db = None

def aggregate_metrics(samples):
    """Aggregate 1-second sample snapshots over the sample interval."""
    if not samples:
        return None
        
    import copy
    # Use the last sample as base template
    base = copy.deepcopy(samples[-1])
    
    # Collect lists of numeric values
    gpu_utilizations = []
    gpu_clocks = []
    gpu_temps = []
    gpu_powers = []
    vcn_utilizations = []
    vram_useds = []
    
    for s in samples:
        gpus = s.get('gpus', [])
        if gpus:
            gpu = gpus[0]
            if gpu.get('gpu_utilization') is not None:
                try: gpu_utilizations.append(float(gpu['gpu_utilization']))
                except (ValueError, TypeError): pass
            if gpu.get('gpu_clock_mhz') is not None:
                try: gpu_clocks.append(float(gpu['gpu_clock_mhz']))
                except (ValueError, TypeError): pass
            if gpu.get('temp_celsius') is not None:
                try: gpu_temps.append(float(gpu['temp_celsius']))
                except (ValueError, TypeError): pass
            if gpu.get('power_watts') is not None:
                try: gpu_powers.append(float(gpu['power_watts']))
                except (ValueError, TypeError): pass
            if gpu.get('vcn_utilization') is not None:
                try: vcn_utilizations.append(float(gpu['vcn_utilization']))
                except (ValueError, TypeError): pass
            if gpu.get('vram_used_mb') is not None:
                try: vram_useds.append(float(gpu['vram_used_mb']))
                except (ValueError, TypeError): pass

    if base.get('gpus'):
        gpu = base['gpus'][0]
        if gpu_utilizations:
            gpu['gpu_utilization'] = sum(gpu_utilizations) / len(gpu_utilizations)
        if gpu_clocks:
            gpu['gpu_clock_mhz'] = max(gpu_clocks)
        if gpu_temps:
            gpu['temp_celsius'] = max(gpu_temps)
        if gpu_powers:
            gpu['power_watts'] = max(gpu_powers)
        if vcn_utilizations:
            gpu['vcn_utilization'] = sum(vcn_utilizations) / len(vcn_utilizations)
        if vram_useds:
            gpu['vram_used_mb'] = max(vram_useds)

    # Memory
    mem_used_percents = []
    mem_used_mbs = []
    mem_cached_mbs = []
    for s in samples:
        mem = s.get('memory', {})
        if mem.get('used_percent') is not None:
            try: mem_used_percents.append(float(mem['used_percent']))
            except (ValueError, TypeError): pass
        if mem.get('used_mb') is not None:
            try: mem_used_mbs.append(float(mem['used_mb']))
            except (ValueError, TypeError): pass
        if mem.get('cached_mb') is not None:
            try: mem_cached_mbs.append(float(mem['cached_mb']))
            except (ValueError, TypeError): pass

    if base.get('memory'):
        mem = base['memory']
        if mem_used_percents:
            mem['used_percent'] = sum(mem_used_percents) / len(mem_used_percents)
        if mem_used_mbs:
            mem['used_mb'] = sum(mem_used_mbs) / len(mem_used_mbs)
        if mem_cached_mbs:
            mem['cached_mb'] = sum(mem_cached_mbs) / len(mem_cached_mbs)

    # CPU
    cpu_1min = []
    cpu_5min = []
    cpu_15min = []
    for s in samples:
        cpu = s.get('cpu', {})
        if cpu.get('load_1min') is not None:
            try: cpu_1min.append(float(cpu['load_1min']))
            except (ValueError, TypeError): pass
        if cpu.get('load_5min') is not None:
            try: cpu_5min.append(float(cpu['load_5min']))
            except (ValueError, TypeError): pass
        if cpu.get('load_15min') is not None:
            try: cpu_15min.append(float(cpu['load_15min']))
            except (ValueError, TypeError): pass

    if base.get('cpu'):
        cpu = base['cpu']
        if cpu_1min:
            cpu['load_1min'] = sum(cpu_1min) / len(cpu_1min)
        if cpu_5min:
            cpu['load_5min'] = sum(cpu_5min) / len(cpu_5min)
        if cpu_15min:
            cpu['load_15min'] = sum(cpu_15min) / len(cpu_15min)

    # Network
    net_uploads = []
    net_downloads = []
    for s in samples:
        net = s.get('network', {})
        if net.get('upload_speed_mbps') is not None:
            try: net_uploads.append(float(net['upload_speed_mbps']))
            except (ValueError, TypeError): pass
        if net.get('download_speed_mbps') is not None:
            try: net_downloads.append(float(net['download_speed_mbps']))
            except (ValueError, TypeError): pass

    if base.get('network'):
        net = base['network']
        if net_uploads:
            avg_upload = sum(net_uploads) / len(net_uploads)
            net['upload_speed_mbps'] = avg_upload
            net['upload_speed_kb'] = avg_upload * 1024 / 8
        if net_downloads:
            avg_download = sum(net_downloads) / len(net_downloads)
            net['download_speed_mbps'] = avg_download
            net['download_speed_kb'] = avg_download * 1024 / 8

    return base

def background_metrics_broadcaster():
    """
    Background thread to broadcast metrics via WebSocket and save to database.
    Only collects metrics if clients are connected.
    Uses buffered writes to reduce database I/O.
    """
    global db, metrics_buffer, shutdown_flag
    
    # Load config to check database sample interval
    config = get_cached_config()
    buffer_size = config.get('db_write_buffer_size', 6)
    
    last_net_stats = get_network_stats()
    last_time = time.time()
    last_db_save = time.time()
    last_db_stats_update = time.time()
    
    # List to store 1-second sample snapshots for aggregation
    samples_in_interval = []
    
    logger.info("Metrics broadcaster thread started")
    
    while not shutdown_flag:
        time.sleep(1)
        
        # Determine if we need to collect metrics:
        # We must collect if there are active clients OR if the database is enabled.
        db_enabled = db is not None
        has_clients = has_active_clients()
        
        if not has_clients and not db_enabled:
            samples_in_interval.clear()
            continue
            
        current_time = time.time()
        current_net_stats = get_network_stats()
        time_delta = current_time - last_time
        
        # Avoid division by zero if system time jumps or ticks too fast
        if time_delta <= 0:
            time_delta = 1.0
            
        # Calculate network speeds
        bytes_sent_per_sec = (current_net_stats['bytes_sent'] - last_net_stats['bytes_sent']) / time_delta
        bytes_recv_per_sec = (current_net_stats['bytes_recv'] - last_net_stats['bytes_recv']) / time_delta
        
        # Collect all metrics
        metrics = {
            'timestamp': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
            'gpus': get_all_gpu_metrics(),
            'memory': get_unified_memory(),
            'cpu': get_cpu_stats(),
            'processes': get_top_processes(),
            'network': {
                'upload_speed_mbps': round(bytes_sent_per_sec * 8 / 1_000_000, 2),
                'download_speed_mbps': round(bytes_recv_per_sec * 8 / 1_000_000, 2),
                'upload_speed_kb': round(bytes_sent_per_sec / 1024, 1),
                'download_speed_kb': round(bytes_recv_per_sec / 1024, 1)
            },
            'uptime': get_system_uptime()
        }
        
        # Add to sample buffer
        samples_in_interval.append(metrics)
        
        # Add DB stats every 10 seconds if DB is enabled and clients are connected
        if db_enabled and has_clients and (current_time - last_db_stats_update >= 10):
            try:
                metrics['db_stats'] = {
                    'record_count': db.get_record_count(),
                    'db_size_mb': round(db.get_db_size(), 2)
                }
                last_db_stats_update = current_time
            except Exception as e:
                logger.error(f"Error getting DB stats: {e}")
        
        # Broadcast to connected clients
        if has_clients:
            socketio.emit('metrics_update', metrics)
        
        # Buffer metrics for database if enabled and interval has passed
        if db_enabled and (current_time - last_db_save >= config.get('db_sample_interval', 10)):
            # Aggregate the collected 1-second samples
            aggregated = aggregate_metrics(samples_in_interval)
            samples_in_interval.clear()
            
            if aggregated:
                with buffer_lock:
                    metrics_buffer.append(aggregated)
                
                # Flush buffer if it reaches the configured size
                if len(metrics_buffer) >= buffer_size:
                    flush_metrics_buffer()
            
            last_db_save = current_time
        
        last_net_stats = current_net_stats
        last_time = current_time
    
    logger.info("Metrics broadcaster thread stopped")

@app.route('/')
def index():
    """Main dashboard page with live monitoring."""
    config = get_cached_config()
    
    # Check if database is enabled and get stats
    db_enabled = config.get('enable_database', False) and DATABASE_AVAILABLE
    db_stats = {}
    if db_enabled and db:
        try:
            db_stats = {
                'record_count': db.get_record_count(),
                'db_size_mb': round(db.get_db_size(), 2)
            }
        except Exception as e:
            logger.error(f"Error getting DB stats: {e}")
            db_stats = {'record_count': 0, 'db_size_mb': 0}
    
    hostname = get_hostname_display()
    
    # Load the main dashboard template
    from templates import get_main_dashboard_html
    return get_main_dashboard_html(config, VERSION, db_enabled, db_stats, DATABASE_AVAILABLE, hostname)

@app.route('/history')
def history():
    """Historical data view page."""
    config = get_cached_config()
    
    # Check database availability properly
    if not config.get('enable_database') or not DATABASE_AVAILABLE or db is None:
        logger.warning("Attempt to access history page with database disabled")
        return "Database not enabled", 404
    
    hostname = get_hostname_display()
    
    return historical.get_historical_page_html(config, hostname)

@app.route('/health')
def health():
    """
    Health check endpoint for monitoring and container orchestration.
    Returns service status, version, and key metrics.
    """
    try:
        health_status = {
            'status': 'healthy',
            'version': VERSION,
            'database': {
                'enabled': db is not None,
                'available': DATABASE_AVAILABLE
            },
            'active_clients': active_clients,
            'metrics_buffer_size': len(metrics_buffer) if db else 0
        }
        
        if db:
            try:
                health_status['database']['record_count'] = db.get_record_count()
                health_status['database']['size_mb'] = round(db.get_db_size(), 2)
            except Exception as e:
                logger.error(f"Error getting DB health stats: {e}", exc_info=True)
                health_status['status'] = 'degraded'
                health_status['database']['error'] = 'Database error occurred'
        
        return jsonify(health_status), 200
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return jsonify({
            'status': 'unhealthy',
            'error': 'Internal health check failed'
        }), 500

@app.route('/api/historical')
def api_historical():
    """API endpoint to get historical data."""
    return historical.handle_historical_query(db)

@app.route('/api/export_csv')
def api_export_csv():
    """Export historical data as CSV."""
    return historical.handle_csv_export(db)

@app.route('/api/db_stats')
def api_db_stats():
    """Get database statistics."""
    if not db:
        return jsonify({'error': 'Database not enabled'}), 404
    
    try:
        return jsonify({
            'record_count': db.get_record_count(),
            'db_size_mb': round(db.get_db_size(), 2),
            'retention_days': db.retention_days
        })
    except Exception as e:
        logger.error(f"Error getting DB stats: {e}", exc_info=True)
        return jsonify({'error': 'Internal database error'}), 500

@app.route('/save_config', methods=['POST'])
def save_config_route():
    """Save configuration."""
    global db
    try:
        config = request.json
        old_config = get_cached_config()
        db_toggled = config.get('enable_database') != old_config.get('enable_database')
        
        save_config(config)
        # Clear the config cache
        get_cached_config.cache_clear()
        
        # Re-initialize database if toggled
        if db_toggled:
            if not config.get('enable_database') and db is not None:
                db.close()
            initialize_database()
            
        logger.info("Configuration updated via web interface")
        return jsonify({'success': True})
    except ConfigError as e:
        logger.error(f"Config save error: {e}")
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        logger.error(f"Unexpected error saving config: {e}", exc_info=True)
        return jsonify({'error': 'An internal error occurred'}), 500

@app.route('/reset_config', methods=['POST'])
def reset_config_route():
    """Reset configuration to defaults."""
    global db
    try:
        from config import reset_config
        old_config = get_cached_config()
        
        reset_config()
        # Clear the config cache
        get_cached_config.cache_clear()
        
        new_config = get_cached_config()
        if new_config.get('enable_database') != old_config.get('enable_database'):
            if not new_config.get('enable_database') and db is not None:
                db.close()
            initialize_database()
            
        logger.info("Configuration reset to defaults")
        return jsonify({'success': True})
    except ConfigError as e:
        logger.error(f"Config reset error: {e}")
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        logger.error(f"Unexpected error resetting config: {e}", exc_info=True)
        return jsonify({'error': 'An internal error occurred'}), 500

@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    # Removed X-Frame-Options to allow IDE preview (iframe) embedding
    return response

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description="Strix Halo System Monitor")
    parser.add_argument('--port', '-p', type=int, default=5000, help="Port to run the server on (default: 5000)")
    args = parser.parse_args()
    port = args.port

    # Print startup banner
    logger.info("=" * 60)
    logger.info(f"Strix Halo System Monitor v{VERSION}")
    logger.info("=" * 60)
    
    # Initialize database at startup
    initialize_database()
    
    # Start background metrics broadcaster
    metrics_thread = Thread(target=background_metrics_broadcaster, daemon=True)
    metrics_thread.start()
    logger.info("Background metrics broadcaster started")
    
    # Print server info
    logger.info(f"Server: http://0.0.0.0:{port}")
    logger.info(f"Database: {'Enabled' if db is not None else 'Disabled'}")
    logger.info(f"Health check: http://0.0.0.0:{port}/health")
    logger.info("=" * 60)
    logger.info("Press Ctrl+C to shutdown gracefully")
    logger.info("=" * 60)
    
    # Run the app
    try:
        socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
        signal_handler(signal.SIGINT, None)
