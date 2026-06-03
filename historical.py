"""
Strix Halo Monitor - Historical Data View
Handles historical data visualization, querying, and export.
"""

from flask import jsonify, request, send_file, render_template_string, after_this_request
from config import VERSION
from datetime import datetime
from pathlib import Path
import logging
import os
import tempfile

logger = logging.getLogger(__name__)

def decimate_data(data, max_points=2000):
    """
    Reduce data points while preserving peaks and valleys using bucket aggregation.
    Each bucket keeps the point with max GPU utilization to preserve spikes.
    
    Args:
        data: List of data points
        max_points: Maximum number of points to return
    
    Returns:
        Decimated list of data points preserving important features
    """
    if len(data) <= max_points:
        return data
    
    if len(data) < 2:
        return data
    
    # Use bucket aggregation to preserve peaks
    bucket_size = max(1, len(data) // max_points)
    decimated = []
    
    for i in range(0, len(data), bucket_size):
        bucket = data[i:i+bucket_size]
        if not bucket:
            continue
        
        # Find point with highest GPU utilization in this bucket
        # This preserves GPU spikes which are most important
        max_point = max(bucket, key=lambda x: x.get('gpu_utilization', 0) or 0)
        decimated.append(max_point)
    
    # Always include last point for accurate "current" stats
    if len(decimated) > 0 and decimated[-1] != data[-1]:
        decimated.append(data[-1])
    
    logger.info(f"Decimated data from {len(data)} to {len(decimated)} points (bucket_size={bucket_size}, preserving peaks)")
    return decimated

def get_historical_page_html(config, hostname="unknown-host", version=VERSION):
    """
    Generate the historical data view HTML page.
    
    Args:
        config: Configuration dictionary
    
    Returns:
        str: Rendered HTML template
    """
    from flask import render_template
    import json
    import os
    palettes_path = os.path.join(os.path.dirname(__file__), 'themes', 'default_palettes.json')
    try:
        with open(palettes_path, 'r') as f:
            palettes = json.load(f)
    except Exception:
        palettes = {}

    palette_name = config.get('palette', 'green')
    override_glow = config.get('override_theme_glow', False)
    
    if palette_name != 'custom' and not override_glow and palette_name in palettes:
        glow_color = palettes[palette_name].get('glow_color', 'rgba(0, 255, 102, 0.35)')
    else:
        glow_color = config.get('glow_color', 'rgba(0, 255, 102, 0.35)')

    import re
    match = re.match(r'rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)', glow_color)
    if match:
        glow_rgb_components = f"{match.group(1)}, {match.group(2)}, {match.group(3)}"
    else:
        primary_hex = config.get('primary_color', '#00ff66').lstrip('#')
        try:
            r = int(primary_hex[0:2], 16)
            g = int(primary_hex[2:4], 16)
            b = int(primary_hex[4:6], 16)
            glow_rgb_components = f"{r}, {g}, {b}"
        except Exception:
            glow_rgb_components = "0, 255, 102"

    return render_template('historical.html', config=config, hostname=hostname, version=version, glow_rgb_components=glow_rgb_components, palettes=palettes)

def handle_historical_query(db):
    """
    Handle historical data API query with streaming support and smart decimation.
    
    Args:
        db: MetricsDB instance
    
    Returns:
        Flask response with JSON data
    """
    if not db:
        logger.warning("Historical query attempted with no database")
        return jsonify({'error': 'Database not enabled'}), 404
    
    try:
        start_str = request.args.get('start')
        end_str = request.args.get('end')
        
        start_time = datetime.fromisoformat(start_str.replace('Z', '+00:00')) if start_str else None
        end_time = datetime.fromisoformat(end_str.replace('Z', '+00:00')) if end_str else None
        
        logger.info(f"Historical query: {start_time} to {end_time}")
        
        # Calculate time range in hours
        if start_time and end_time:
            time_range_hours = (end_time - start_time).total_seconds() / 3600
        else:
            time_range_hours = 24  # default
        
        # Use streaming for large datasets
        all_data = []
        
        # Stream data in batches
        for batch in db.query_stream(start_time, end_time):
            all_data.extend(batch)
            
            # Stop if we have too many records
            if len(all_data) > 100000:
                logger.warning(f"Query returned >100k records, stopping at {len(all_data)}")
                break
        
        original_count = len(all_data)
        logger.info(f"Retrieved {original_count} data points from database")
        
        # Smart decimation based on time range
        # Goal: preserve detail for short ranges, optimize for long ranges
        if time_range_hours <= 1:
            # 1 hour or less: keep all data (360 points @ 10s = fine)
            max_points = original_count
        elif time_range_hours <= 6:
            # 6 hours: keep all data (2,160 points @ 10s = fine)
            max_points = original_count
        elif time_range_hours <= 24:
            # 24 hours: decimate to ~3000 points (still very detailed)
            max_points = 3000
        elif time_range_hours <= 168:  # 7 days
            # 7 days: decimate to ~5000 points
            max_points = 5000
        else:
            # 30+ days: decimate to ~8000 points
            max_points = 8000
        
        # Apply decimation only if needed
        if len(all_data) > max_points:
            all_data = decimate_data(all_data, max_points=max_points)
            logger.info(f"Decimated {original_count} points to {len(all_data)} for {time_range_hours:.1f} hour range")
        else:
            logger.info(f"No decimation needed - returning all {len(all_data)} points")
        
        return jsonify(all_data)
        
    except Exception as e:
        logger.error(f"Error in historical query: {e}", exc_info=True)
        return jsonify({'error': 'An internal error occurred'}), 500

def handle_csv_export(db):
    """
    Handle CSV export request.
    
    Args:
        db: MetricsDB instance
    
    Returns:
        Flask response with CSV file
    """
    if not db:
        logger.warning("CSV export attempted with no database")
        return "Database not enabled", 404
    
    try:
        start_str = request.args.get('start')
        end_str = request.args.get('end')
        
        start_time = datetime.fromisoformat(start_str.replace('Z', '+00:00')) if start_str else None
        end_time = datetime.fromisoformat(end_str.replace('Z', '+00:00')) if end_str else None
        
        logger.info(f"CSV export request: {start_time} to {end_time}")
        
        # Create temporary CSV file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_filename = f'strix_halo_metrics_{timestamp}.csv'
        
        fd, temp_path = tempfile.mkstemp(suffix='.csv', prefix='strix_metrics_')
        os.close(fd)
        csv_path = Path(temp_path)
        
        @after_this_request
        def remove_file(response):
            try:
                csv_path.unlink(missing_ok=True)
            except Exception as e:
                logger.error(f"Error removing temp file {csv_path}: {e}")
            return response
            
        success = db.export_csv(csv_path, start_time, end_time)
        
        if success:
            logger.info(f"CSV export successful: {csv_filename}")
            return send_file(
                csv_path,
                mimetype='text/csv',
                as_attachment=True,
                download_name=csv_filename
            )
        else:
            logger.warning("CSV export found no data")
            return "No data available for export", 404
            
    except Exception as e:
        logger.error(f"Error in CSV export: {e}", exc_info=True)
        return "Error exporting CSV: An internal error occurred", 500
