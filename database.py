"""
Strix Halo Monitor - Historical Metrics Database Module
Optional module for storing and querying historical system metrics.
"""

import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
import csv
import threading

logger = logging.getLogger(__name__)


def safe_int(value, default=None):
    """Safely convert a value to integer, handling strings, floats, and units."""
    if value is None:
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    try:
        return int(value)
    except (ValueError, TypeError):
        try:
            return int(float(value))
        except (ValueError, TypeError):
            if isinstance(value, str):
                import re
                digits = re.search(r'\d+', value)
                if digits:
                    try:
                        return int(digits.group())
                    except ValueError:
                        pass
            return default


def safe_float(value, default=None):
    """Safely convert a value to float, handling strings with units."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (ValueError, TypeError):
        if isinstance(value, str):
            import re
            match = re.search(r'-?\d+(?:\.\d+)?', value)
            if match:
                try:
                    return float(match.group())
                except ValueError:
                    pass
        return default


class MetricsDB:
    """
    Handles storage and retrieval of historical system metrics.
    Uses SQLite for simple, file-based storage with no external dependencies.
    """
    
    def __init__(self, db_path, retention_days=7):
        """
        Initialize database connection and create schema if needed.
        
        Args:
            db_path: Path to SQLite database file
            retention_days: Number of days to retain historical data
        """
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.retention_days = retention_days
        self._connections = {}  # Thread-local connections
        self._connection_lock = threading.Lock()
        self._init_db()
        logger.info(f"Database initialized at {self.db_path}")
    
    def _get_thread_connection(self):
        """Get thread-local connection to avoid threading issues."""
        thread_id = threading.get_ident()
        
        with self._connection_lock:
            if thread_id not in self._connections:
                conn = sqlite3.connect(self.db_path, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                self._tune_connection(conn)
                self._connections[thread_id] = conn
                logger.debug(f"Created new DB connection for thread {thread_id}")
            
            return self._connections[thread_id]
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections with connection pooling."""
        conn = self._get_thread_connection()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise e
    
    @contextmanager
    def _get_new_connection(self):
        """Create a new connection for operations that might lock the database."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        self._tune_connection(conn)
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise e
        finally:
            conn.close()

    def _tune_connection(self, conn):
        """Tune connection settings for performance, concurrent access, and SSD protection."""
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.execute("PRAGMA temp_store = MEMORY")
        except Exception as e:
            logger.warning(f"Failed to set database PRAGMAs: {e}")

    def _row_to_dict(self, row):
        """Convert SQLite Row to dictionary with formatted timestamp."""
        record = dict(row)
        if 'timestamp' in record and record['timestamp']:
            try:
                dt = datetime.strptime(record['timestamp'], '%Y-%m-%d %H:%M:%S')
                record['timestamp'] = dt.strftime('%Y-%m-%dT%H:%M:%SZ')
            except ValueError:
                pass
        return record
    
    def _init_db(self):
        """Create tables and indexes if they don't exist."""
        with self._get_new_connection() as conn:
            schema = """
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                gpu_utilization INTEGER,
                gpu_clock INTEGER,
                gpu_temp REAL,
                gpu_power REAL,
                vcn_utilization INTEGER,
                vram_used INTEGER,
                memory_total INTEGER,
                memory_used INTEGER,
                memory_percent REAL,
                memory_cached INTEGER,
                cpu_load_1min REAL,
                cpu_load_5min REAL,
                cpu_load_15min REAL,
                network_upload_mbps REAL,
                network_download_mbps REAL,
                network_upload_kb REAL,
                network_download_kb REAL
            );
            
            CREATE INDEX IF NOT EXISTS idx_timestamp ON metrics(timestamp);
            """
            conn.executescript(schema)
            logger.info("Database schema initialized")
    
    def store_batch(self, metrics_list):
        """
        Store multiple metrics snapshots to the database in a single transaction.
        More efficient than individual inserts.
        
        Args:
            metrics_list: List of metrics dictionaries
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not metrics_list:
            return True
            
        try:
            with self._get_connection() as conn:
                for metrics_data in metrics_list:
                    gpus_list = metrics_data.get('gpus', [])
                    gpu = gpus_list[0] if gpus_list else {}
                    mem = metrics_data.get('memory', {})
                    cpu = metrics_data.get('cpu', {})
                    net = metrics_data.get('network', {})
                    
                    timestamp = metrics_data.get('timestamp')
                    if not timestamp:
                        timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
                    elif 'T' in timestamp:
                        try:
                            t_clean = timestamp.replace('T', ' ').replace('Z', '')
                            timestamp = t_clean.split('.')[0]
                        except Exception:
                            pass

                    conn.execute("""
                        INSERT INTO metrics (
                            timestamp,
                            gpu_utilization, gpu_clock, gpu_temp, gpu_power,
                            vcn_utilization, vram_used,
                            memory_total, memory_used, memory_percent, memory_cached,
                            cpu_load_1min, cpu_load_5min, cpu_load_15min,
                            network_upload_mbps, network_download_mbps,
                            network_upload_kb, network_download_kb
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        timestamp,
                        safe_int(gpu.get('gpu_utilization')),
                        safe_int(gpu.get('gpu_clock_mhz')),
                        safe_float(gpu.get('temp_celsius')),
                        safe_float(gpu.get('power_watts')),
                        safe_int(gpu.get('vcn_utilization')),
                        safe_int(gpu.get('vram_used_mb')),
                        safe_int(mem.get('total_mb')),
                        safe_int(mem.get('used_mb')),
                        safe_float(mem.get('used_percent')),
                        safe_int(mem.get('cached_mb')),
                        safe_float(cpu.get('load_1min')),
                        safe_float(cpu.get('load_5min')),
                        safe_float(cpu.get('load_15min')),
                        safe_float(net.get('upload_speed_mbps')),
                        safe_float(net.get('download_speed_mbps')),
                        safe_float(net.get('upload_speed_kb')),
                        safe_float(net.get('download_speed_kb'))
                    ))
            
            logger.debug(f"Stored batch of {len(metrics_list)} metrics to database")
            return True
        except Exception as e:
            logger.error(f"Error storing metrics batch: {e}")
            return False
    

    def query(self, start_time=None, end_time=None, limit=None):
        """
        Query metrics within a time range with optimized indexing.
        
        Args:
            start_time: datetime or None (defaults to 24 hours ago)
            end_time: datetime or None (defaults to now)
            limit: int or None (max records to return)
        
        Returns:
            list of dicts containing metrics
        """
        if end_time is None:
            end_time = datetime.now(timezone.utc)
        if start_time is None:
            start_time = end_time - timedelta(hours=24)
        
        # Use indexed timestamp column for faster queries
        query = """
            SELECT * FROM metrics 
            WHERE timestamp BETWEEN ? AND ?
            ORDER BY timestamp ASC
        """
        params = [
            start_time.strftime('%Y-%m-%d %H:%M:%S'),
            end_time.strftime('%Y-%m-%d %H:%M:%S')
        ]
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(query, params)
                rows = cursor.fetchall()
                results = [self._row_to_dict(row) for row in rows]
                logger.debug(f"Queried {len(results)} records from {start_time} to {end_time}")
                return results
        except Exception as e:
            logger.error(f"Error querying metrics: {e}")
            return []
    
    def query_stream(self, start_time=None, end_time=None, batch_size=1000):
        """
        Generator for streaming large datasets to reduce memory usage.
        
        Args:
            start_time: Start datetime
            end_time: End datetime
            batch_size: Number of records per batch
        
        Yields:
            Batches of results as lists of dicts
        """
        if end_time is None:
            end_time = datetime.now(timezone.utc)
        if start_time is None:
            start_time = end_time - timedelta(hours=24)
        
        offset = 0
        total_records = 0
        
        while True:
            query = """
                SELECT * FROM metrics 
                WHERE timestamp BETWEEN ? AND ?
                ORDER BY timestamp ASC
                LIMIT ? OFFSET ?
            """
            params = [
                start_time.strftime('%Y-%m-%d %H:%M:%S'),
                end_time.strftime('%Y-%m-%d %H:%M:%S'),
                batch_size,
                offset
            ]
            
            try:
                with self._get_connection() as conn:
                    cursor = conn.execute(query, params)
                    batch = cursor.fetchall()
                    
                    if not batch:
                        break
                    
                    results = [self._row_to_dict(row) for row in batch]
                    total_records += len(results)
                    yield results
                    offset += batch_size
                    
            except Exception as e:
                logger.error(f"Error querying batch: {e}")
                break
        
        logger.debug(f"Streamed total of {total_records} records")
    
    def get_timeframe_data(self, hours=1):
        """
        Get metrics for the last N hours.
        
        Args:
            hours: Number of hours of history to retrieve
        
        Returns:
            list of dicts containing metrics
        """
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=hours)
        return self.query(start_time, end_time)
    
    def export_csv(self, output_path, start_time=None, end_time=None):
        """
        Export metrics to CSV file with memory optimization.
        
        Args:
            output_path: Path to output CSV file
            start_time: datetime or None (defaults to 24 hours ago)
            end_time: datetime or None (defaults to now)
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if start_time is None:
                start_time = datetime.now(timezone.utc) - timedelta(hours=24)
            if end_time is None:
                end_time = datetime.now(timezone.utc)
            
            with open(output_path, 'w', newline='') as csvfile:
                writer = None
                batch_count = 0
                total_records = 0
                
                for batch in self.query_stream(start_time, end_time):
                    if writer is None:
                        # Initialize writer with headers from first batch
                        writer = csv.DictWriter(csvfile, fieldnames=batch[0].keys())
                        writer.writeheader()
                    
                    writer.writerows(batch)
                    batch_count += 1
                    total_records += len(batch)
                    
                    if batch_count % 10 == 0:
                        logger.info(f"Exported {total_records} records...")
            
            logger.info(f"CSV export complete: {total_records} records to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error exporting CSV: {e}")
            return False
    
    def cleanup_old_data(self):
        """
        Remove metrics older than retention_days.
        
        Returns:
            int: Number of rows deleted
        """
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
            cutoff_str = cutoff.strftime('%Y-%m-%d %H:%M:%S')
            
            deleted = 0
            with self._get_new_connection() as conn:
                cursor = conn.execute(
                    "DELETE FROM metrics WHERE timestamp < ?",
                    [cutoff_str]
                )
                deleted = cursor.rowcount
            
            # Vacuum to reclaim space periodically (outside transaction block)
            if deleted > 1000:
                logger.info(f"Running VACUUM after deleting {deleted} records")
                conn_vacuum = self._get_new_connection()
                conn_vacuum.isolation_level = None  # Autocommit mode required for VACUUM
                try:
                    conn_vacuum.execute("VACUUM")
                finally:
                    conn_vacuum.close()
                
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old records (older than {self.retention_days} days)")
            
            return deleted
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
            return 0

    def cleanup_corrupted_data(self):
        """
        Clean up corrupted data where key metrics are NULL or invalid.
        This includes relics from the serialization bug where GPU/CPU metrics 
        were written as NULL.
        
        Returns:
            int: Number of deleted corrupted rows
        """
        try:
            with self._get_connection() as conn:
                # Check if there are any records with valid GPU utilization
                cursor = conn.execute("SELECT COUNT(*) FROM metrics WHERE gpu_utilization IS NOT NULL")
                valid_count = cursor.fetchone()[0]
                
                if valid_count > 0:
                    # We have valid GPU records, so NULL records are corrupted/placeholders from the serialization bug
                    cursor = conn.execute("DELETE FROM metrics WHERE gpu_utilization IS NULL")
                    deleted_rows = cursor.rowcount
                    if deleted_rows > 0:
                        logger.info(f"Cleaned up {deleted_rows} corrupted records (NULL GPU metrics) from database")
                    return deleted_rows
            return 0
        except Exception as e:
            logger.error(f"Error cleaning up corrupted database records: {e}")
            return 0
    
    ALLOWED_METRICS = frozenset({
        'gpu_utilization', 'gpu_clock', 'gpu_temp', 'gpu_power',
        'vcn_utilization', 'vram_used', 'memory_total', 'memory_used',
        'memory_percent', 'memory_cached', 'cpu_load_1min', 'cpu_load_5min',
        'cpu_load_15min', 'network_upload_mbps', 'network_download_mbps',
        'network_upload_kb', 'network_download_kb'
    })

    def get_stats(self, metric_name, hours=24):
        """
        Get statistics for a specific metric over time using indexed query.
        
        Args:
            metric_name: Name of metric column (e.g., 'gpu_utilization')
            hours: Number of hours to analyze
        
        Returns:
            dict with min, max, avg, current values
        """
        if metric_name not in self.ALLOWED_METRICS:
            logger.error(f"Invalid metric name requested: {metric_name}")
            return {'min': None, 'max': None, 'avg': None, 'current': None}
            
        try:
            hours = int(hours)
        except ValueError:
            logger.error(f"Invalid hours value: {hours}")
            return {'min': None, 'max': None, 'avg': None, 'current': None}
            
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(f"""
                    SELECT 
                        MIN({metric_name}) as min,
                        MAX({metric_name}) as max,
                        AVG({metric_name}) as avg,
                        (SELECT {metric_name} FROM metrics 
                         WHERE timestamp >= datetime('now', '-{hours} hours')
                         ORDER BY timestamp DESC LIMIT 1) as current
                    FROM metrics
                    WHERE timestamp >= datetime('now', '-{hours} hours')
                    AND {metric_name} IS NOT NULL
                """)
                
                row = cursor.fetchone()
                if row:
                    return dict(row)
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
        
        return {'min': None, 'max': None, 'avg': None, 'current': None}
    
    def get_record_count(self):
        """Get total number of records in database."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM metrics")
                count = cursor.fetchone()[0]
                return count
        except Exception as e:
            logger.error(f"Error getting record count: {e}")
            return 0
    
    def get_db_size(self):
        """Get database file size in MB."""
        try:
            size_mb = self.db_path.stat().st_size / (1024 * 1024)
            return size_mb
        except Exception as e:
            logger.error(f"Error getting database size: {e}")
            return 0
    
    def close(self):
        """Close all database connections."""
        with self._connection_lock:
            for thread_id, conn in self._connections.items():
                try:
                    conn.close()
                    logger.debug(f"Closed DB connection for thread {thread_id}")
                except Exception as e:
                    logger.error(f"Error closing connection for thread {thread_id}: {e}")
            
            self._connections.clear()
            logger.info("All database connections closed")
