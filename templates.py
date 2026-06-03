# templates.py
"""
Strix Halo Monitor - HTML Templates
Contains the main dashboard template and UI components.
"""

from flask import render_template_string

def get_main_dashboard_html(config, version, db_enabled, db_stats, database_available, hostname="unknown-host"):
    """
    Generate the main dashboard HTML page.
    
    Args:
        config: Configuration dictionary
        version: Application version string
        db_enabled: Boolean indicating if database is enabled
        db_stats: Dictionary with database statistics
        database_available: Boolean indicating if database module is available
        hostname: System hostname string
    
    Returns:
        str: Rendered HTML template
    """
    html = '''
<!DOCTYPE html>
<html style="--font-scale: {{ config.font_scale / 100 }};">
<head>
    <title>Strix.Monitor</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{{ config.primary_color | replace('#', '%23') }}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z'/><path d='m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z'/><path d='M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0'/><path d='M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5'/></svg>">
    <script src="{{ url_for('static', filename='vendor/socket.io.min.js') }}"></script>
    <script src="{{ url_for('static', filename='vendor/chart.umd.min.js') }}"></script>

    <link rel="stylesheet" href="{{ url_for('static', filename='terminal.css') }}">
    {% if config.palette == 'custom' %}
    <style>
        [data-palette="custom"] {
            --bg: {{ config.background_color }};
            --bg-1: {{ config.panel_background }};
            --bg-2: {{ config.background_color }};
            --grid: {{ config.secondary_color }}40;
            --chrome: {{ config.secondary_color }}b0;
            --dim: {{ config.primary_color }}80;
            --fg: {{ config.primary_color }};
            --hot: {{ config.secondary_color }};
            --glow-rgb: {{ glow_rgb_components }};
        }
    </style>
    {% endif %}
</head>
<body data-palette="{{ config.palette }}" style="--glow-rgb: {{ glow_rgb_components }};" data-scanlines="{{ 'on' if config.scanlines_enabled else 'off' }}" data-glow="{{ 'on' if config.glow_enabled else 'off' }}">
    <div class="app">
        <header class="app-header">
            <div class="brand">
                <span class="brand-mark">STRIX.MONITOR</span>
                <span class="brand-version">v{{ version }}</span>
                <span class="brand-host">{{ hostname }}</span>
            </div>
            <nav class="header-center">
                <button class="tab" data-active="true">LIVE</button>
                {% if db_enabled %}
                <a href="/history" class="tab" style="text-decoration:none; color:inherit;">HISTORY</a>
                {% endif %}
            </nav>
            <div class="header-right">
                <span class="status-pill"><span class="status-dot disconnected" id="statusDot"></span><span id="statusText">CONNECTING</span></span>
                <span style="font-size: var(--t-xs); color: var(--dim);">
                    <span id="header-clock">00:00:00</span>
                    <span class="cursor"></span>
                </span>
                <button class="icon-btn" onclick="openSettings()">⚙ SETTINGS</button>
            </div>
        </header>

        <main>
            <div class="live-grid">
                
                <!-- ROW 1 -->
                
                <section class="panel span-3" id="gpus-container">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">GPU Metrics</div>
                        <div class="panel-meta"><span class="fg" id="gpu-0-name">Loading...</span></div>
                    </div>
                    <div class="stat-row"><span class="label">Utilization</span><span class="value" id="gpu-0-util">-</span></div>
                    <div class="bar" style="margin-top: 4px; margin-bottom: 8px;">
                        <div class="bar-fill" id="gpu-0-util-bar" style="width: 0%"></div>
                    </div>
                    <div class="stat-row"><span class="label">GPU Clock</span><span class="value" id="gpu-0-clock">-</span></div>
                    <div class="stat-row"><span class="label">Temperature</span><span class="value" id="gpu-0-temp">-</span></div>
                    <div class="stat-row"><span class="label">Power</span><span class="value" id="gpu-0-power">-</span></div>
                    <div class="divider"></div>
                    <div class="stat-row"><span class="label">VRAM Allocated</span><span class="value" id="gpu-0-vram">-</span></div>
                    <div class="stat-row" id="gpu-0-vcn-row" style="display:none;"><span class="label">Video Codec (VCN)</span><span class="value" id="gpu-0-vcn">-</span></div>
                </section>
                
                <section class="panel span-3">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">Unified Memory</div>
                        <div class="panel-meta"><span class="chrome" id="mem-total-gb">-- GB</span></div>
                    </div>
                    <div class="stat-row"><span class="label">Used</span><span class="value" id="mem-used">-</span></div>
                    <div class="stat-row"><span class="label">Utilization</span><span class="value hot" id="mem-percent">-</span></div>
                    <div class="bar-jumbo" style="margin-top: 8px;">
                        <div class="bar-jumbo-fill" id="mem-bar" style="width: 0%"></div>
                    </div>
                    <div class="stat-row" style="margin-top: 8px;"><span class="label">Cached / mmap</span><span class="value" id="mem-cached">-</span></div>
                    <div class="panel-foot"><span class="chrome">// </span>Shared between CPU, iGPU, NPU.</div>
                </section>
                
                <section class="panel span-3">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">CPU Cores</div>
                        <div class="panel-meta"><span class="fg" id="cpu-name">Loading...</span></div>
                    </div>
                    <div class="core-grid" id="cpu-heatmap" style="grid-template-columns: repeat(4, 1fr);">
                        <!-- Cores injected by JS -->
                        <div style="color: #888; font-style: italic; grid-column: span 4;">Loading cores...</div>
                    </div>
                    <div class="divider"></div>
                    <div class="stat-row"><span class="label">Load avg</span><span class="value"><span id="cpu-load-1">-</span> / <span id="cpu-load-5">-</span> / <span id="cpu-load-15">-</span></span></div>
                </section>
                
                <section class="panel span-3">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">Top Processes</div>
                        <div class="panel-meta"><span class="chrome">BY MEM</span></div>
                    </div>
                    <table class="proc-table">
                        <thead>
                            <tr><th>PID</th><th>Name</th><th>CPU</th><th>Mem</th></tr>
                        </thead>
                        <tbody id="process-list">
                            <tr><td colspan="4">Loading...</td></tr>
                        </tbody>
                    </table>
                </section>
                
                <!-- ROW 2 -->
                
                <section class="panel span-6">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">GPU Utilization History</div>
                        <div class="panel-meta"><span class="chrome">LIVE</span></div>
                    </div>
                    <div class="chart-wrap">
                        <canvas id="gpuChart"></canvas>
                    </div>
                </section>
                
                <section class="panel span-6">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">Memory Utilization History</div>
                        <div class="panel-meta"><span class="chrome">LIVE</span></div>
                    </div>
                    <div class="chart-wrap">
                        <canvas id="memChart"></canvas>
                    </div>
                </section>
                
                <!-- ROW 3 -->
                
                <section class="panel span-6">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">Network I/O</div>
                        <div class="panel-meta"><span class="chrome">INTERFACE</span></div>
                    </div>
                    <div class="net-row">
                        <div class="net-cell">
                            <div class="net-head"><span>▲ Upload</span><span class="arrow">tx</span></div>
                            <div class="net-value">
                                <span class="v" id="upload-speed">0</span>
                                <span class="u">Mbps</span>
                            </div>
                            <div class="net-sub" id="upload-speed-kb">0 KB/s</div>
                        </div>
                        <div class="net-cell">
                            <div class="net-head"><span>▼ Download</span><span class="arrow">rx</span></div>
                            <div class="net-value">
                                <span class="v" id="download-speed">0</span>
                                <span class="u">Mbps</span>
                            </div>
                            <div class="net-sub" id="download-speed-kb">0 KB/s</div>
                        </div>
                    </div>
                </section>
                
                <section class="panel span-6">
                    <span class="corner-bl"></span><span class="corner-br"></span>
                    <div class="panel-header">
                        <div class="panel-title">System Info</div>
                        <div class="panel-meta"><span class="fg">●</span> <span class="chrome">LIVE</span></div>
                    </div>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--s-5);">
                        <div>
                            <div class="stat-row"><span class="label">Uptime</span><span class="value" id="uptime">-</span></div>
                            <div class="stat-row"><span class="label">Last Updated</span><span class="value" id="last-update">-</span></div>
                        </div>
                        <div>
                            {% if db_enabled %}
                            <div class="stat-row"><span class="label">DB Records</span><span class="value" id="db-record-count">{{ db_stats.record_count }}</span></div>
                            <div class="stat-row"><span class="label">DB Size</span><span class="value" id="db-size">{{ db_stats.db_size_mb }} MB</span></div>
                            {% endif %}
                            <div class="stat-row"><span class="label">Build</span><span class="value">v{{ version }}</span></div>
                        </div>
                    </div>
                </section>
                
            </div>
        </main>
    </div>

    <!-- Settings Modal -->
    <div id="settingsModal" class="modal">
        <div class="modal-content">
            <span class="modal-close" onclick="closeSettings()">&times;</span>
            <div class="modal-title">⚙ SETTINGS</div>
            
            <div class="modal-section">
                <div style="color: var(--dim); margin-bottom: 8px;">PALETTE</div>
                <div class="palette-btns">
                    <button class="palette-btn" id="palette-btn-green" onclick="selectPalette('green')">Green</button>
                    <button class="palette-btn" id="palette-btn-amber" onclick="selectPalette('amber')">Amber</button>
                    <button class="palette-btn" id="palette-btn-ice" onclick="selectPalette('ice')">Ice</button>
                    <button class="palette-btn" id="palette-btn-galaxy" onclick="selectPalette('galaxy')">Galaxy</button>
                    <button class="palette-btn" id="palette-btn-custom" onclick="selectPalette('custom')">Custom</button>
                </div>
            </div>
            
            <div class="modal-section custom-colors" id="customColors" hidden>
                <div style="color: var(--dim); margin-bottom: 8px;">CUSTOM COLORS</div>
                <div class="setting-row">
                    <label>Theme Colors</label>
                    <button class="modal-btn modal-btn-secondary" style="padding: 4px 10px; font-size: var(--t-xs); cursor: pointer;" onclick="openCustomThemeModal(event)">Configure Palette...</button>
                </div>
            </div>
            
            <div class="modal-section">
                <div style="color: var(--dim); margin-bottom: 8px;">DISPLAY</div>
                <label class="terminal-checkbox">
                    <input type="checkbox" id="scanlines" {% if config.scanlines_enabled %}checked{% endif %}>
                    <span>CRT Scanlines</span>
                </label>
                <label class="terminal-checkbox" style="margin-left: 10px;">
                    <input type="checkbox" id="glowEffect" {% if config.glow_enabled %}checked{% endif %}>
                    <span>Glow Effects</span>
                </label>
                
                <div class="setting-row" style="margin-top: 10px;">
                    <label>Font Size</label>
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <input type="range" id="fontScale" min="75" max="200" step="5" value="{{ config.font_scale }}"
                               list="fontScaleTicks" style="width: 120px; accent-color: var(--fg);">
                        <datalist id="fontScaleTicks">
                            <option value="75"><option value="100"><option value="130"><option value="150"><option value="200">
                        </datalist>
                        <span id="fontScaleLabel" style="font-size: var(--t-xs); color: var(--dim);">{{ config.font_scale }}%</span>
                    </div>
                </div>

                <div class="setting-row" style="margin-top: 10px;">
                    <label>CPU Core Display</label>
                    <select id="coreDisplayMode" name="coreDisplayMode" class="terminal-input" style="width: 138px;">
                        <option value="cascade" {% if config.core_display_mode == 'cascade' %}selected{% endif %}>Cascade</option>
                        <option value="bar" {% if config.core_display_mode == 'bar' %}selected{% endif %}>Bar</option>
                    </select>
                </div>

                <div class="setting-row" style="margin-top: 10px;">
                    <label>CPU Core Colors</label>
                    <button class="modal-btn modal-btn-secondary" style="padding: 4px 10px; font-size: var(--t-xs); cursor: pointer;" onclick="openCpuTiersModal(event)">Configure Tiers...</button>
                </div>

                <div class="setting-row" style="margin-top: 10px;">
                    <label>CRT/Glow Tuning</label>
                    <button class="modal-btn modal-btn-secondary" style="padding: 4px 10px; font-size: var(--t-xs); cursor: pointer;" onclick="openCrtModal(event)">Configure Effects...</button>
                </div>

                <div class="setting-row" style="margin-top: 10px;">
                    <label>Chart Timeframe (sec)</label>
                    <input type="number" class="terminal-input" id="chartTimeframe" min="30" max="600" step="30" value="{{ config.chart_timeframe }}">
                </div>
            </div>
            
            <div class="modal-section">
                <div style="color: var(--dim); margin-bottom: 8px;">DATABASE</div>
                {% if not database_available %}
                <div style="color: var(--warn); font-size: var(--t-sm);">⚠️ Database module not available. Place database.py in the same directory.</div>
                {% endif %}
                
                <label class="terminal-checkbox" {% if not database_available %}style="opacity:0.5;"{% endif %}>
                    <input type="checkbox" id="enableDatabase" {% if config.enable_database %}checked{% endif %} {% if not database_available %}disabled{% endif %}>
                    <span>Enable Historical Database</span>
                </label>
                
                <div id="dbSettings" {% if not config.enable_database or not database_available %}style="opacity:0.5; pointer-events:none;"{% endif %}>
                    <div class="setting-row" style="margin-top: 10px;">
                        <label>Retention (days)</label>
                        <input type="number" class="terminal-input" id="dbRetentionDays" min="1" max="365" value="{{ config.db_retention_days }}">
                    </div>
                    <div class="setting-row">
                        <label>Sample Int. (sec)</label>
                        <input type="number" class="terminal-input" id="dbSampleInterval" min="1" max="300" value="{{ config.db_sample_interval }}">
                    </div>
                </div>
            </div>
            
            <div style="display: flex; gap: 10px; margin-top: 20px;">
                <button class="modal-btn modal-btn-primary" onclick="saveSettings()">Save & Apply</button>
                <button class="modal-btn modal-btn-secondary" onclick="resetToDefault()">Reset</button>
            </div>
        </div>
    </div>

    <!-- CPU Core Color Tiers Modal -->
    <div id="cpuTiersModal" class="modal" style="display: none;">
        <div class="modal-content" style="max-width: 440px; margin-top: 5%;">
            <button class="modal-close" onclick="closeCpuTiersModal(event)">×</button>
            <div class="modal-title">CPU Core Colors</div>
            
            <div style="font-size: var(--t-xs); color: var(--dim); margin-bottom: 12px; line-height: 1.4;">
                Configure utilization thresholds (0-100%) and colors for the CPU core grids. Minimum of 2 and maximum of 10 tiers.
            </div>
            
            <div id="cpuTiersContainer" style="display: flex; flex-direction: column; gap: 8px; max-height: 250px; overflow-y: auto; padding-right: 4px; border-bottom: 1px dashed var(--grid); padding-bottom: 10px; margin-bottom: 12px;">
                <!-- Tiers populated dynamically via JS -->
            </div>
            
            <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 15px;">
                <button class="modal-btn modal-btn-secondary" style="font-size: var(--t-xs); padding: 4px var(--s-3); border-color: var(--chrome);" onclick="addCpuTier(event)">+ Add Tier</button>
                <div style="display: flex; gap: 8px;">
                    <button class="modal-btn modal-btn-primary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="applyCpuTiers(event)">Apply</button>
                    <button class="modal-btn modal-btn-secondary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="closeCpuTiersModal(event)">Cancel</button>
                </div>
            </div>
        </div>
    </div>

    <!-- Glow & Scanline Tuning Modal -->
    <div id="crtModal" class="modal" style="display: none;">
        <div class="modal-content" style="max-width: 600px; margin-top: 3%;">
            <button class="modal-close" onclick="closeCrtModal(event)">×</button>
            <div class="modal-title">CRT & Glow Effects</div>
            
            <div style="font-size: var(--t-xs); color: var(--dim); margin-bottom: 12px; line-height: 1.4;">
                Fine-tune the CRT display simulation, scanning lines, and phosphorus glow intensity.
            </div>
            
            <div style="display: flex; gap: 20px;">
                <!-- Controls Column -->
                <div style="flex: 1; display: flex; flex-direction: column; gap: 10px;">
                    <div class="setting-row" id="overrideThemeGlowRow">
                        <label for="overrideThemeGlow">Override Theme Glow</label>
                        <input type="checkbox" id="overrideThemeGlow" {{ 'checked' if config.override_theme_glow else '' }} onchange="toggleOverrideGlowCheckbox()" style="accent-color: var(--fg); cursor: pointer;">
                    </div>
                    <div class="setting-row" id="glowColorRow">
                        <label>Glow Color</label>
                        <input type="color" id="glowColorPicker" oninput="updateCrtPreview()">
                    </div>
                    <div class="setting-row">
                        <label>Glow Opacity</label>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <input type="range" id="glowOpacity" min="0.0" max="1.0" step="0.05" value="{{ config.glow_opacity }}"
                                   style="width: 100px; accent-color: var(--fg);" oninput="document.getElementById('glowOpacityLabel').textContent = Math.round(this.value * 100) + '%'; updateCrtPreview();">
                            <span id="glowOpacityLabel" style="font-size: var(--t-xs); color: var(--dim); width: 40px; display: inline-block;">{{ (config.glow_opacity * 100) | round | int }}%</span>
                        </div>
                    </div>
                    
                    <div class="setting-row">
                        <label>Glow Blur Radius</label>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <input type="range" id="glowSize" min="1" max="20" step="1" value="{{ config.glow_size }}"
                                   style="width: 100px; accent-color: var(--fg);" oninput="document.getElementById('glowSizeLabel').textContent = this.value + 'px'; updateCrtPreview();">
                            <span id="glowSizeLabel" style="font-size: var(--t-xs); color: var(--dim); width: 40px; display: inline-block;">{{ config.glow_size }}px</span>
                        </div>
                    </div>

                    <div class="setting-row">
                        <label>Scanline Opacity</label>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <input type="range" id="scanlineOpacity" min="0.0" max="1.0" step="0.05" value="{{ config.scanline_opacity }}"
                                   style="width: 100px; accent-color: var(--fg);" oninput="document.getElementById('scanlineOpacityLabel').textContent = Math.round(this.value * 100) + '%'; updateCrtPreview();">
                            <span id="scanlineOpacityLabel" style="font-size: var(--t-xs); color: var(--dim); width: 40px; display: inline-block;">{{ (config.scanline_opacity * 100) | round | int }}%</span>
                        </div>
                    </div>

                    <div class="setting-row">
                        <label>Scanline Spacing</label>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <input type="range" id="scanlineSize" min="1" max="10" step="1" value="{{ config.scanline_size }}"
                                   style="width: 100px; accent-color: var(--fg);" oninput="document.getElementById('scanlineSizeLabel').textContent = this.value + 'px'; updateCrtPreview();">
                            <span id="scanlineSizeLabel" style="font-size: var(--t-xs); color: var(--dim); width: 40px; display: inline-block;">{{ config.scanline_size }}px</span>
                        </div>
                    </div>

                    <div class="setting-row">
                        <label>Scanline Thickness</label>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <input type="range" id="scanlineThickness" min="1" max="5" step="1" value="{{ config.scanline_thickness }}"
                                   style="width: 100px; accent-color: var(--fg);" oninput="document.getElementById('scanlineThicknessLabel').textContent = this.value + 'px'; updateCrtPreview();">
                            <span id="scanlineThicknessLabel" style="font-size: var(--t-xs); color: var(--dim); width: 40px; display: inline-block;">{{ config.scanline_thickness }}px</span>
                        </div>
                    </div>
                </div>
                
                <!-- Preview Column -->
                <div style="flex: 1; display: flex; flex-direction: column; justify-content: center; align-items: center;">
                    <div style="font-size: var(--t-micro); color: var(--dim); margin-bottom: 5px; text-transform: uppercase;">Real-time Preview</div>
                    <div id="crtPreviewArea" style="width: 250px; height: 180px; padding: 15px; border: 1px solid var(--grid); border-radius: 4px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: center; align-items: center; font-family: 'JetBrains Mono', monospace; overflow: hidden; position: relative; background: #000;">
                        <!-- CRT Scanline overlay specifically for preview -->
                        <div id="crtPreviewOverlay" style="position: absolute; inset: 0; pointer-events: none; z-index: 10;"></div>
                        <!-- Mini Preview Text/Widget -->
                        <div style="text-align: center; z-index: 5;">
                            <div id="crtPreviewTextBig" style="font-size: 24px; font-weight: bold; margin-bottom: 5px;">80.5%</div>
                            <div id="crtPreviewTextSmall" style="font-size: 8px; letter-spacing: 0.1em;">STRIX MONITOR ACTIVE</div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 15px;">
                <button class="modal-btn modal-btn-primary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="applyCrtSettings(event)">Apply</button>
                <button class="modal-btn modal-btn-secondary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="closeCrtModal(event)">Cancel</button>
            </div>
        </div>
    </div>

    <!-- Custom Theme Modal -->
    <div id="customThemeModal" class="modal" style="display: none;">
        <div class="modal-content" style="max-width: 600px; margin-top: 3%;">
            <button class="modal-close" onclick="closeCustomThemeModal(event)">×</button>
            <div class="modal-title">🎨 CUSTOM PALETTE CREATOR</div>
            
            <div style="font-size: var(--t-xs); color: var(--dim); margin-bottom: 12px; line-height: 1.4;">
                Select custom color values for your terminal interface. Real-time preview is shown on the right.
            </div>
            
            <div style="display: flex; gap: 20px;">
                <!-- Inputs Column -->
                <div style="flex: 1; display: flex; flex-direction: column; gap: 10px;">
                    <div class="setting-row">
                        <label>Primary (Text)</label>
                        <input type="color" id="primaryColor" value="{{ config.primary_color }}" oninput="updateThemePreview()">
                    </div>
                    <div class="setting-row">
                        <label>Secondary (Accent)</label>
                        <input type="color" id="secondaryColor" value="{{ config.secondary_color }}" oninput="updateThemePreview()">
                    </div>
                    <div class="setting-row">
                        <label>Background</label>
                        <input type="color" id="backgroundColor" value="{{ config.background_color }}" oninput="updateThemePreview()">
                    </div>
                    <div class="setting-row">
                        <label>Panel Bg</label>
                        <input type="color" id="panelBackground" value="{{ config.panel_background }}" oninput="updateThemePreview()">
                    </div>
                    <div class="setting-row">
                        <label>Chart Fill</label>
                        <input type="color" id="chartFillColor" value="{{ config.chart_fill_color }}" oninput="updateThemePreview()">
                    </div>
                </div>
                
                <!-- Preview Column -->
                <div style="flex: 1; display: flex; flex-direction: column; justify-content: center; align-items: center;">
                    <div style="font-size: var(--t-micro); color: var(--dim); margin-bottom: 5px; text-transform: uppercase;">Real-time Preview</div>
                    <div id="themePreviewArea" style="width: 250px; height: 180px; padding: 15px; border: 1px solid var(--grid); border-radius: 4px; box-sizing: border-box; display: flex; flex-direction: column; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 8px; overflow: hidden; position: relative;">
                        <!-- Mini Preview Panel -->
                        <div class="preview-panel" style="border: 1px solid var(--grid-preview); padding: 8px; flex: 1; display: flex; flex-direction: column; justify-content: space-between; position: relative; background: var(--panel-preview);">
                            <div style="display: flex; justify-content: space-between; border-bottom: 1px dashed var(--grid-preview); padding-bottom: 3px; font-weight: bold; color: var(--fg-preview);">
                                <span>┌ MOCK PANEL</span>
                                <span style="color: var(--hot-preview);">LIVE</span>
                            </div>
                            <div style="color: var(--fg-preview); margin-top: 4px;">
                                CPU LOAD: <span style="color: var(--hot-preview); font-weight: bold;">42%</span>
                            </div>
                            <!-- Mini Progress Bar -->
                            <div style="height: 6px; background: rgba(0,0,0,0.3); border: 1px solid var(--grid-preview); position: relative; overflow: hidden; margin: 4px 0;">
                                <div style="height: 100%; width: 42%; background: var(--fg-preview);"></div>
                            </div>
                            <!-- Mini Mock Chart SVG -->
                            <svg viewBox="0 0 100 20" style="height: 25px; width: 100%; stroke: var(--hot-preview); stroke-width: 1.5; fill: var(--fill-preview); border: 1px dashed var(--grid-preview);">
                                <path d="M 0 20 L 0 15 Q 25 5 50 12 T 100 3 L 100 20 Z" />
                            </svg>
                        </div>
                    </div>
                </div>
            </div>
            
            <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 15px;">
                <button class="modal-btn modal-btn-primary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="applyCustomTheme(event)">Apply</button>
                <button class="modal-btn modal-btn-secondary" style="font-size: var(--t-xs); padding: 4px var(--s-3);" onclick="closeCustomThemeModal(event)">Cancel</button>
            </div>
        </div>
    </div>

    <script>
        window.PALETTES = {{ palettes | tojson | safe }};
        window.CONFIG = {
            chart_timeframe: {{ config.chart_timeframe }},
            chart_fill_color: '{{ config.chart_fill_color }}',
            primary_color: '{{ config.primary_color }}',
            glow_color: '{{ config.glow_color }}',
            secondary_color: '{{ config.secondary_color }}',
            background_color: '{{ config.background_color }}',
            panel_background: '{{ config.panel_background }}',
            font_scale: {{ config.font_scale }},
            palette: '{{ config.palette }}',
            scanlines_enabled: {{ 'true' if config.scanlines_enabled else 'false' }},
            glow_enabled: {{ 'true' if config.glow_enabled else 'false' }},
            core_display_mode: '{{ config.core_display_mode }}',
            cpu_tiers: {{ config.cpu_tiers | tojson }},
            enable_database: {{ 'true' if config.enable_database else 'false' }},
            db_retention_days: {{ config.db_retention_days }},
            db_sample_interval: {{ config.db_sample_interval }},
            db_path: '{{ config.db_path }}',
            db_write_buffer_size: 50,
            glow_opacity: {{ config.glow_opacity }},
            glow_size: {{ config.glow_size }},
            scanline_opacity: {{ config.scanline_opacity }},
            scanline_size: {{ config.scanline_size }},
            scanline_thickness: {{ config.scanline_thickness }},
            override_theme_glow: {{ 'true' if config.override_theme_glow else 'false' }}
        };
    </script>
    <script src="{{ url_for('static', filename='terminal.js') }}"></script>
</body>
</html>
    '''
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

    return render_template_string(
        html,
        config=config,
        version=version,
        db_enabled=db_enabled,
        db_stats=db_stats,
        database_available=database_available,
        hostname=hostname,
        glow_rgb_components=glow_rgb_components,
        palettes=palettes
    )
