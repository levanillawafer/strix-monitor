# system_stats.py
"""
Strix Halo Monitor - System Statistics Collection
Handles all system monitoring: GPU, memory, CPU, processes, network.
"""

import os
import re
import glob
import warnings
import logging
import psutil

logger = logging.getLogger(__name__)

try:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning)
        import pynvml
    pynvml.nvmlInit()
    NVIDIA_SUPPORT = True
    logger.info("NVIDIA GPU support initialized (NVML)")
except ImportError:
    NVIDIA_SUPPORT = False
    logger.info("NVIDIA GPU support unavailable: pynvml module not installed")
except Exception as e:
    NVIDIA_SUPPORT = False
    # Distinguish NVMLError (expected: no NVIDIA GPU, driver mismatch, etc.)
    # from anything genuinely unexpected.
    err_type = type(e).__name__
    if err_type.startswith('NVMLError'):
        logger.info(f"NVIDIA GPU detection unavailable: {e}")
    else:
        logger.warning(f"Unexpected error initializing NVIDIA support: {err_type}: {e}")

_cached_amd_cards = None
_cached_cpu_name = None

def find_all_amdgpu_cards():
    """
    Find all AMD GPU card paths.
    """
    global _cached_amd_cards
    # Only trust a non-empty cache: at boot the service can start before
    # amdgpu has created /sys/class/drm/card*, and caching [] would hide
    # the GPU until the service is restarted.
    if _cached_amd_cards:
        return _cached_amd_cards
        
    cards = []
    for card in glob.glob('/sys/class/drm/card*/device/vendor'):
        try:
            with open(card, 'r') as f:
                if '0x1002' in f.read():
                    card_dir = os.path.dirname(card)
                    if card_dir not in cards:
                        cards.append(card_dir)
        except Exception:
            continue
    _cached_amd_cards = cards
    return cards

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


def read_sysfs(path):
    """
    Safely read from sysfs.
    
    Args:
        path: Path to sysfs file
    
    Returns:
        str or None: Contents of file, stripped
    """
    try:
        with open(path, 'r') as f:
            return f.read().strip()
    except Exception:
        return None

def get_amdgpu_metrics(card_path):
    """Get metrics for a specific AMD GPU."""
    metrics = {}
    
    gpu_busy = read_sysfs(f"{card_path}/gpu_busy_percent")
    if gpu_busy is not None:
        metrics['gpu_utilization'] = safe_int(gpu_busy, 0)
    
    vcn_busy = read_sysfs(f"{card_path}/vcn_busy_percent")
    if vcn_busy is not None:
        metrics['vcn_utilization'] = safe_int(vcn_busy, 0)
    
    vram_total = read_sysfs(f"{card_path}/mem_info_vram_total")
    vram_used = read_sysfs(f"{card_path}/mem_info_vram_used")
    if vram_total and vram_used:
        metrics['vram_total_mb'] = safe_int(vram_total, 0) // (1024**2)
        metrics['vram_used_mb'] = safe_int(vram_used, 0) // (1024**2)
    
    gpu_clock = read_sysfs(f"{card_path}/pp_dpm_sclk")
    if gpu_clock:
        for line in gpu_clock.split('\n'):
            if '*' in line:
                clock_str = line.split(':')[1].strip().replace('Mhz', '').replace('*', '').strip()
                metrics['gpu_clock_mhz'] = safe_int(clock_str)
                break
    
    hwmon_dirs = glob.glob(f"{card_path}/hwmon/hwmon*")
    if hwmon_dirs:
        hwmon_path = hwmon_dirs[0]
        power = read_sysfs(f"{hwmon_path}/power1_average")
        if not power:
            power = read_sysfs(f"{hwmon_path}/power1_input")
        if power:
            val = safe_float(power)
            if val is not None:
                metrics['power_watts'] = val / 1000000
        
        temp = read_sysfs(f"{hwmon_path}/temp1_input")
        if temp:
            val = safe_float(temp)
            if val is not None:
                metrics['temp_celsius'] = val / 1000
    
    metrics['gpu_name'] = 'AMD Radeon GPU'
        
    return metrics

def get_nvidia_metrics():
    """Get metrics for all NVIDIA GPUs using pynvml."""
    if not NVIDIA_SUPPORT:
        return []
    
    gpus = []
    try:
        count = pynvml.nvmlDeviceGetCount()
        for i in range(count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = pynvml.nvmlDeviceGetName(handle)
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            
            try:
                temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            except pynvml.NVMLError:
                temp = None
            
            try:
                power = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0
            except pynvml.NVMLError:
                power = None
                
            try:
                clock = pynvml.nvmlDeviceGetClockInfo(handle, pynvml.NVML_CLOCK_GRAPHICS)
            except pynvml.NVMLError:
                clock = None
                
            metrics = {
                'gpu_name': name,
                'gpu_utilization': util.gpu,
                'vram_total_mb': mem.total // (1024**2),
                'vram_used_mb': mem.used // (1024**2),
                'temp_celsius': temp,
                'power_watts': power,
                'gpu_clock_mhz': clock,
                'vcn_utilization': util.memory
            }
            
            # vGPU detection
            try:
                vgpu_mode = pynvml.nvmlDeviceGetVirtualizationMode(handle)
                if vgpu_mode == pynvml.NVML_GPU_VIRTUALIZATION_MODE_VGPU:
                    metrics['gpu_name'] += ' (vGPU)'
                elif vgpu_mode == pynvml.NVML_GPU_VIRTUALIZATION_MODE_PASSTHROUGH:
                    metrics['gpu_name'] += ' (Passthrough)'
            except pynvml.NVMLError:
                pass
                
            gpus.append(metrics)
    except Exception as e:
        logger.debug(f"Error querying NVIDIA GPU metrics: {type(e).__name__}: {e}")
    return gpus

def get_all_gpu_metrics():
    """Get comprehensive GPU metrics for all AMD and NVIDIA GPUs."""
    gpus = []
    
    # AMD GPUs
    for card in find_all_amdgpu_cards():
        m = get_amdgpu_metrics(card)
        if m:
            gpus.append(m)
            
    # NVIDIA GPUs
    gpus.extend(get_nvidia_metrics())
    
    if not gpus:
        return [{'gpu_name': 'No GPU Detected', 'gpu_utilization': 0}]
        
    return gpus

def get_unified_memory():
    """
    Get unified memory statistics.
    
    Returns:
        dict: Memory stats including total, used, available, buffers, cached
    """
    with open('/proc/meminfo', 'r') as f:
        meminfo = f.read()
    
    total = int(re.search(r'MemTotal:\s+(\d+)', meminfo).group(1)) // 1024
    available = int(re.search(r'MemAvailable:\s+(\d+)', meminfo).group(1)) // 1024
    buffers = int(re.search(r'Buffers:\s+(\d+)', meminfo).group(1)) // 1024
    cached = int(re.search(r'Cached:\s+(\d+)', meminfo).group(1)) // 1024
    
    used = total - available
    
    return {
        'total_mb': total,
        'used_mb': used,
        'available_mb': available,
        'buffers_mb': buffers,
        'cached_mb': cached,
        'used_percent': round(used / total * 100, 1)
    }

def get_cpu_stats():
    """
    Get CPU load average statistics and per-core utilization.
    
    Returns:
        dict: CPU load for 1, 5, and 15 minutes, plus per-core percentages
    """
    with open('/proc/loadavg', 'r') as f:
        load = f.read().split()[:3]
    
    # Get per-core utilization (non-blocking)
    core_loads = psutil.cpu_percent(interval=None, percpu=True)
    
    global _cached_cpu_name
    if _cached_cpu_name is None:
        _cached_cpu_name = "Unknown CPU"
        try:
            with open('/proc/cpuinfo', 'r') as f:
                for line in f:
                    if 'model name' in line:
                        _cached_cpu_name = line.split(':')[1].strip()
                        break
        except Exception:
            pass
    
    cpu_name = _cached_cpu_name
    
    return {
        'cpu_name': cpu_name,
        'load_1min': float(load[0]),
        'load_5min': float(load[1]),
        'load_15min': float(load[2]),
        'cores': core_loads
    }

def get_top_processes():
    """
    Get top 5 processes by memory usage.
    
    Returns:
        list: Top 5 processes with pid, name, memory_percent, cpu_percent
    """
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'memory_percent', 'cpu_percent']):
        try:
            info = proc.info
            processes.append({
                'pid': info['pid'],
                'name': info['name'][:25],
                'memory_percent': round(info['memory_percent'], 1),
                'cpu_percent': round(info['cpu_percent'], 1)
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    
    processes.sort(key=lambda x: x['memory_percent'], reverse=True)
    return processes[:5]

def get_network_stats():
    """
    Get network I/O statistics.
    
    Returns:
        dict: Network stats including bytes/packets sent/received
    """
    net_io = psutil.net_io_counters()
    return {
        'bytes_sent': net_io.bytes_sent,
        'bytes_recv': net_io.bytes_recv
    }

def get_system_uptime():
    """
    Get system uptime.
    
    Returns:
        dict: Uptime in seconds and formatted string
    """
    with open('/proc/uptime', 'r') as f:
        uptime_seconds = float(f.readline().split()[0])
    
    days = int(uptime_seconds // 86400)
    hours = int((uptime_seconds % 86400) // 3600)
    minutes = int((uptime_seconds % 3600) // 60)
    
    return {
        'uptime_seconds': uptime_seconds,
        'uptime_string': f"{days}d {hours}h {minutes}m"
    }
