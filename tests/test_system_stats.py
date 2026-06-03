from system_stats import get_unified_memory, get_cpu_stats

def test_get_unified_memory(mocker):
    """Test unified memory parsing from /proc/meminfo."""
    mock_meminfo = (
        "MemTotal:        16384000 kB\n"
        "MemFree:         8000000 kB\n"
        "MemAvailable:    10000000 kB\n"
        "Buffers:          500000 kB\n"
        "Cached:          2000000 kB\n"
    )
    
    mock_open = mocker.mock_open(read_data=mock_meminfo)
    mocker.patch("builtins.open", mock_open)
    
    stats = get_unified_memory()
    
    assert stats['total_mb'] == 16000
    assert stats['available_mb'] == 9765
    assert stats['buffers_mb'] == 488
    assert stats['cached_mb'] == 1953
    
    used = 16000 - 9765
    assert stats['used_mb'] == used
    assert stats['used_percent'] == round(used / 16000 * 100, 1)

def test_get_cpu_stats(mocker):
    """Test CPU load average parsing from /proc/loadavg."""
    mock_loadavg = "1.50 1.20 0.90 1/1000 12345\n"
    mock_open = mocker.mock_open(read_data=mock_loadavg)
    mocker.patch("builtins.open", mock_open)
    
    mocker.patch('psutil.cpu_percent', return_value=[10.5, 20.0, 50.0, 99.9])
    
    stats = get_cpu_stats()
    
    assert stats['load_1min'] == 1.50
    assert stats['load_5min'] == 1.20
    assert stats['load_15min'] == 0.90
    assert stats['cores'] == [10.5, 20.0, 50.0, 99.9]
