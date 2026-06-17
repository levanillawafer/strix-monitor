function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = String(str);
    return div.innerHTML;
}

const socket = io({
    reconnectionDelay: 500,
    reconnectionDelayMax: 2000,
    timeout: 10000,
});
let maxDataPoints = window.CONFIG.chart_timeframe;

socket.on('connect', () => {
    const dot = document.getElementById('statusDot');
    const text = document.getElementById('statusText');
    dot.className = 'status-dot connected';
    text.textContent = 'Connected';
});

socket.on('disconnect', () => {
    const dot = document.getElementById('statusDot');
    const text = document.getElementById('statusText');
    dot.className = 'status-dot disconnected';
    text.textContent = 'Disconnected';
});

const gpuData = [];
const memData = [];
const timeLabels = [];

function hexToRgba(hex, alpha) {
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function rgbaToHex(rgba) {
    if (!rgba) return '#00ff00';
    if (rgba.startsWith('#')) return rgba;
    // Extract RGB values from rgba string
    const match = rgba.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    if (!match) return '#00ff00'; // fallback
    const r = parseInt(match[1]).toString(16).padStart(2, '0');
    const g = parseInt(match[2]).toString(16).padStart(2, '0');
    const b = parseInt(match[3]).toString(16).padStart(2, '0');
    return `#${r}${g}${b}`;
}

// Live Clock
function updateClock() {
    const now = new Date();
    const clockEl = document.getElementById('header-clock');
    if (clockEl) {
        clockEl.textContent = now.toLocaleTimeString('en-US', {hour12: false});
    }
}
setInterval(updateClock, 1000);
updateClock();

// Palette Selection
window.addEventListener('DOMContentLoaded', () => {
    const currentPalette = document.body.dataset.palette || 'green';
    const paletteBtn = document.getElementById('palette-btn-' + currentPalette);
    if (paletteBtn) {
        paletteBtn.classList.add('active');
    }
    const customColors = document.getElementById('customColors');
    if (customColors) {
        customColors.hidden = (currentPalette !== 'custom');
    }
});

function rgbToHex(rgbStr) {
    const parts = rgbStr.split(',').map(x => parseInt(x.trim()));
    if (parts.length < 3 || parts.some(isNaN)) return '#00ff66';
    return '#' + parts.map(x => x.toString(16).padStart(2, '0')).join('');
}

window.selectPalette = function(name) {
    // Determine the active theme before switching
    const prevPalette = document.body.dataset.palette || 'green';
    
    document.body.dataset.palette = name;
    document.querySelectorAll('.palette-btn').forEach(b => b.classList.remove('active'));
    const activeBtn = document.getElementById('palette-btn-' + name);
    if (activeBtn) activeBtn.classList.add('active');
    
    const customColors = document.getElementById('customColors');
    if (customColors) customColors.hidden = (name !== 'custom');
    
    if (name === 'custom') {
        // If switching to custom, populate the custom picker values with the previously active palette (or current config if custom was already active)
        if (prevPalette !== 'custom' && window.PALETTES && window.PALETTES[prevPalette]) {
            const p = window.PALETTES[prevPalette];
            document.getElementById('primaryColor').value = p.primary_color;
            document.getElementById('secondaryColor').value = p.secondary_color;
            document.getElementById('backgroundColor').value = p.background_color;
            document.getElementById('panelBackground').value = p.panel_background;
            document.getElementById('chartFillColor').value = rgbaToHex(p.chart_fill_color);
            window.CONFIG.primary_color = p.primary_color;
            window.CONFIG.secondary_color = p.secondary_color;
            window.CONFIG.background_color = p.background_color;
            window.CONFIG.panel_background = p.panel_background;
            window.CONFIG.chart_fill_color = p.chart_fill_color;
            window.CONFIG.glow_color = p.glow_color;
        }

        let customStyle = document.getElementById('custom-palette-style');
        if (!customStyle) {
            customStyle = document.createElement('style');
            customStyle.id = 'custom-palette-style';
            document.head.appendChild(customStyle);
        }
        customStyle.innerHTML = `
            [data-palette="custom"] {
                --bg: ${window.CONFIG.background_color || '#000000'};
                --bg-1: ${window.CONFIG.panel_background || '#151515'};
                --bg-2: ${window.CONFIG.background_color || '#000000'};
                --grid: ${window.CONFIG.secondary_color || '#00ff66'}40;
                --chrome: ${window.CONFIG.secondary_color || '#00ff66'}b0;
                --dim: ${window.CONFIG.primary_color || '#00ff66'}80;
                --fg: ${window.CONFIG.primary_color || '#00ff66'};
                --hot: ${window.CONFIG.secondary_color || '#00ff66'};
            }
        `;
    }
    
    updateCrtCssVariables();
    
    if (typeof gpuChart !== 'undefined' && typeof memChart !== 'undefined') {
        setTimeout(updateChartColorsFromTheme, 50);
    }
}

function updateChartColorsFromTheme() {
    const currentPalette = document.body.dataset.palette || 'green';
    const style = getComputedStyle(document.body);
    const fg = style.getPropertyValue('--fg').trim() || window.CONFIG.primary_color;
    const hot = style.getPropertyValue('--hot').trim() || window.CONFIG.secondary_color;
    const grid = style.getPropertyValue('--grid').trim() || 'rgba(255, 255, 255, 0.1)';
    
    let chartFill = 'rgba(0, 255, 102, 0.1)';
    if (currentPalette === 'custom') {
        chartFill = window.CONFIG.chart_fill_color || 'rgba(0, 255, 102, 0.1)';
    } else if (window.PALETTES && window.PALETTES[currentPalette]) {
        chartFill = window.PALETTES[currentPalette].chart_fill_color;
    } else {
        chartFill = getThemeColorWithAlpha('--fg', 0.1);
    }
    
    if (gpuChart) {
        gpuChart.data.datasets[0].borderColor = fg;
        gpuChart.data.datasets[0].backgroundColor = chartFill;
        gpuChart.options.scales.y.ticks.color = fg;
        gpuChart.options.scales.x.ticks.color = fg;
        gpuChart.options.scales.y.grid.color = grid;
        gpuChart.options.scales.x.grid.color = grid;
        gpuChart.update();
    }
    
    if (memChart) {
        memChart.data.datasets[0].borderColor = hot;
        memChart.data.datasets[0].backgroundColor = chartFill;
        memChart.options.scales.y.ticks.color = fg;
        memChart.options.scales.x.ticks.color = fg;
        memChart.options.scales.y.grid.color = grid;
        memChart.options.scales.x.grid.color = grid;
        memChart.update();
    }
    applyChartGlow();
}

// Initialize chart fill color picker from config
window.addEventListener('DOMContentLoaded', () => {
    const chartFillInput = document.getElementById('chartFillColor');
    if (chartFillInput) {
        chartFillInput.value = rgbaToHex(window.CONFIG.chart_fill_color);
    }
});

// Color utilities
function cssColorToHex(cssVar) {
    const style = getComputedStyle(document.body);
    const val = style.getPropertyValue(cssVar).trim();
    if (!val) return '#ffffff';
    const temp = document.createElement('div');
    temp.style.color = val;
    document.body.appendChild(temp);
    const rgb = getComputedStyle(temp).color;
    document.body.removeChild(temp);
    const match = rgb.match(/^rgb(?:a)?\((\d+),\s*(\d+),\s*(\d+)/);
    if (!match) return val;
    return '#' + [match[1], match[2], match[3]].map(x => parseInt(x).toString(16).padStart(2, '0')).join('');
}

function getThemeColor(cssVar, fallback) {
    return cssColorToHex(cssVar) || fallback;
}

function getThemeColorWithAlpha(cssVar, alpha) {
    const style = getComputedStyle(document.body);
    const val = style.getPropertyValue(cssVar).trim();
    if (!val) return `rgba(255, 255, 255, ${alpha})`;
    if (val.startsWith('oklch(')) {
        return val.replace(/\)$/, ` / ${alpha})`);
    }
    const hex = cssColorToHex(cssVar);
    if (!hex || hex === '#ffffff') return `rgba(255, 255, 255, ${alpha})`;
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

const pinnedReadoutPlugin = {
    id: 'pinnedReadout',
    afterDatasetsDraw(chart) {
        const { ctx, data, chartArea: { top, right, bottom }, scales: { y } } = chart;
        chart.data.datasets.forEach((ds, i) => {
            const meta = chart.getDatasetMeta(i);
            if (!meta.visible || ds.data.length === 0) return;
            const lastVal = ds.data[ds.data.length - 1];
            if (lastVal == null) return;
            const yPx = y.getPixelForValue(lastVal);
            const label = lastVal.toFixed(1) + '%';
            // Dashed line
            ctx.save();
            ctx.setLineDash([3, 4]);
            ctx.strokeStyle = ds.borderColor;
            ctx.lineWidth = 1;
            ctx.beginPath(); ctx.moveTo(meta.data[meta.data.length-1].x, yPx); ctx.lineTo(right, yPx);
            ctx.stroke();
            // Glowing dot
            ctx.setLineDash([]);
            ctx.fillStyle = ds.borderColor;
            ctx.shadowColor = ds.borderColor;
            ctx.shadowBlur = 8;
            ctx.beginPath(); ctx.arc(meta.data[meta.data.length-1].x, yPx, 4, 0, Math.PI*2); ctx.fill();
            // Label box
            ctx.shadowBlur = 0;
            ctx.font = "600 11px 'JetBrains Mono', monospace";
            const w = ctx.measureText(label).width + 10;
            ctx.fillStyle = '#000';
            ctx.fillRect(right - w - 2, yPx - 9, w + 2, 18);
            ctx.strokeStyle = ds.borderColor;
            ctx.lineWidth = 1;
            ctx.strokeRect(right - w - 2, yPx - 9, w + 2, 18);
            ctx.fillStyle = ds.borderColor;
            ctx.fillText(label, right - w + 3, yPx + 4);
            ctx.restore();
        });
    }
};

const crosshairPlugin = {
    id: 'crosshair',
    afterDatasetsDraw(chart) {
        if (!chart._crosshairX) return;
        const { ctx, chartArea: { top, bottom } } = chart;
        ctx.save();
        ctx.strokeStyle = 'rgba(255,255,255,0.2)';
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(chart._crosshairX, top); ctx.lineTo(chart._crosshairX, bottom); ctx.stroke();
        ctx.restore();
    }
};

// Apply glow to charts via CSS filter (immune to canvas state/redraw cycles)
function applyChartGlow() {
    const glowEnabled = window.CONFIG && window.CONFIG.glow_enabled && document.body.dataset.glow !== 'off';
    const canvases = [
        document.getElementById('gpuChart'),
        document.getElementById('memChart')
    ];
    canvases.forEach(canvas => {
        if (!canvas) return;
        if (glowEnabled) {
            const glowRgb = getComputedStyle(document.body).getPropertyValue('--glow-rgb').trim() || '0, 255, 102';
            const glowOpacity = window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35;
            const glowSize = window.CONFIG.glow_size !== undefined ? window.CONFIG.glow_size : 8;
            canvas.style.filter = `drop-shadow(0 0 ${glowSize}px rgba(${glowRgb}, ${glowOpacity}))`;
        } else {
            canvas.style.filter = 'none';
        }
    });
}

Chart.register(pinnedReadoutPlugin, crosshairPlugin);

const chartConfig = {
    type: 'line',
    options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: {
            mode: 'index',
            intersect: false,
        },
        scales: {
            y: {
                beginAtZero: true,
                max: 100,
                ticks: { color: getThemeColor('--fg', window.CONFIG.primary_color) },
                grid: { color: getThemeColor('--grid', 'rgba(255, 255, 255, 0.1)') }
            },
            x: {
                ticks: { color: getThemeColor('--fg', window.CONFIG.primary_color), maxTicksLimit: 10 },
                grid: { color: getThemeColor('--grid', 'rgba(255, 255, 255, 0.1)') }
            }
        },
        plugins: {
            legend: { display: false },
            tooltip: {
                mode: 'index',
                intersect: false,
            }
        }
    }
};

const gpuChart = new Chart(document.getElementById('gpuChart'), {
    ...chartConfig,
    data: {
        labels: timeLabels,
        datasets: [{
            label: 'GPU %',
            data: gpuData,
            borderColor: getThemeColor('--fg', window.CONFIG.primary_color),
            backgroundColor: getThemeColorWithAlpha('--fg', 0.1),
            fill: true,
            tension: 0.4,
        }]
    }
});
gpuChart.canvas.addEventListener('mousemove', e => { gpuChart._crosshairX = e.offsetX; gpuChart.draw(); });
gpuChart.canvas.addEventListener('mouseleave', () => { gpuChart._crosshairX = null; gpuChart.draw(); });
applyChartGlow();

const memChart = new Chart(document.getElementById('memChart'), {
    ...chartConfig,
    data: {
        labels: timeLabels,
        datasets: [{
            label: 'Memory %',
            data: memData,
            borderColor: getThemeColor('--hot', window.CONFIG.secondary_color),
            backgroundColor: getThemeColorWithAlpha('--hot', 0.1),
            fill: true,
            tension: 0.4,
        }]
    }
});
memChart.canvas.addEventListener('mousemove', e => { memChart._crosshairX = e.offsetX; memChart.draw(); });
memChart.canvas.addEventListener('mouseleave', () => { memChart._crosshairX = null; memChart.draw(); });

function updateCharts(gpuUtil, memUtil) {
    const now = new Date().toLocaleTimeString();
    
    timeLabels.push(now);
    gpuData.push(gpuUtil);
    memData.push(memUtil);
    
    if (timeLabels.length > maxDataPoints) {
        timeLabels.shift();
        gpuData.shift();
        memData.shift();
    }
    
    // Only update charts if page is visible to prevent canvas memory leaks in background tabs
    if (!document.hidden) {
        gpuChart.update();
        memChart.update();
    }
}

// When returning to a long-hidden/frozen tab, the socket may be dead (server
// dropped us on heartbeat timeout) and the chart canvases may have been collapsed
// or discarded by the browser. .update() can't recover a lost canvas — .resize()
// re-measures the container and rebuilds the backing store. So: reconnect + resize.
function handleResume() {
    if (document.hidden) return;
    if (!socket.connected) socket.connect();
    if (typeof gpuChart !== 'undefined') { gpuChart.resize(); gpuChart.update(); }
    if (typeof memChart !== 'undefined') { memChart.resize(); memChart.update(); }
}
document.addEventListener('visibilitychange', handleResume);
// Chrome can fully freeze a long-idle tab; 'resume' fires when it thaws.
document.addEventListener('resume', handleResume);

function updateProgressBar(barId, textId, percent) {
    const bar = document.getElementById(barId);
    const text = document.getElementById(textId);
    
    bar.style.width = percent + '%';
    if (text) {
        text.textContent = percent + '%';
    }
    
    if (percent > 90) {
        bar.setAttribute('data-state', 'crit');
    } else if (percent > 75) {
        bar.setAttribute('data-state', 'warn');
    } else {
        bar.removeAttribute('data-state');
    }
}

function renderMetrics(data) {
    if (data.gpus && Array.isArray(data.gpus)) {
        const gpusContainer = document.getElementById('gpus-container');
        
        // Rebuild panels if number of GPUs changed
        const needsRebuild = (gpusContainer.getAttribute('data-gpu-count') !== String(data.gpus.length)) || !document.getElementById(`gpu-0-name`);
        if (needsRebuild) {
            gpusContainer.setAttribute('data-gpu-count', data.gpus.length);
            gpusContainer.innerHTML = '';
            
            if (data.gpus.length === 1) {
                // Keep panel styling on the container itself
                gpusContainer.classList.add('panel');
                gpusContainer.innerHTML = `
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
                `;
            } else {
                // Remove panel styling from container to avoid nesting
                gpusContainer.classList.remove('panel');
                
                data.gpus.forEach((gpu, i) => {
                    const panel = document.createElement('div');
                    panel.className = 'panel';
                    panel.style.marginBottom = i < data.gpus.length - 1 ? '15px' : '0px';
                    panel.innerHTML = `
                        <span class="corner-bl"></span><span class="corner-br"></span>
                        <div class="panel-header">
                            <div class="panel-title">GPU ${i+1} Metrics</div>
                            <div class="panel-meta"><span class="fg" id="gpu-${i}-name">Loading...</span></div>
                        </div>
                        <div class="stat-row"><span class="label">Utilization</span><span class="value" id="gpu-${i}-util">-</span></div>
                        <div class="bar" style="margin-top: 4px; margin-bottom: 8px;">
                            <div class="bar-fill" id="gpu-${i}-util-bar" style="width: 0%"></div>
                        </div>
                        <div class="stat-row"><span class="label">GPU Clock</span><span class="value" id="gpu-${i}-clock">-</span></div>
                        <div class="stat-row"><span class="label">Temperature</span><span class="value" id="gpu-${i}-temp">-</span></div>
                        <div class="stat-row"><span class="label">Power</span><span class="value" id="gpu-${i}-power">-</span></div>
                        <div class="divider"></div>
                        <div class="stat-row"><span class="label">VRAM Allocated</span><span class="value" id="gpu-${i}-vram">-</span></div>
                        <div class="stat-row" id="gpu-${i}-vcn-row" style="display:none;"><span class="label">Video Codec (VCN)</span><span class="value" id="gpu-${i}-vcn">-</span></div>
                    `;
                    gpusContainer.appendChild(panel);
                });
            }
        }
        
        // Update panels
        data.gpus.forEach((gpu, i) => {
            const nameEl = document.getElementById(`gpu-${i}-name`);
            if (nameEl) nameEl.textContent = gpu.gpu_name || 'Unknown GPU';
            
            if (gpu.gpu_utilization !== undefined) {
                const util = gpu.gpu_utilization;
                updateProgressBar(`gpu-${i}-util-bar`, `gpu-${i}-util`, util);
            }
            
            document.getElementById(`gpu-${i}-clock`).textContent = gpu.gpu_clock_mhz ? gpu.gpu_clock_mhz + ' MHz' : '-';
            document.getElementById(`gpu-${i}-temp`).textContent = gpu.temp_celsius ? gpu.temp_celsius.toFixed(1) + '°C' : '-';
            document.getElementById(`gpu-${i}-power`).textContent = gpu.power_watts ? gpu.power_watts.toFixed(1) + 'W' : '-';
            
            if (gpu.vram_used_mb !== undefined && gpu.vram_total_mb !== undefined) {
                document.getElementById(`gpu-${i}-vram`).textContent = gpu.vram_used_mb + ' / ' + gpu.vram_total_mb + ' MB';
            }
            
            const vcnElement = document.getElementById(`gpu-${i}-vcn`);
            if (gpu.vcn_utilization !== undefined) {
                vcnElement.textContent = gpu.vcn_utilization + '%';
                vcnElement.parentElement.style.display = 'flex';
            } else {
                vcnElement.parentElement.style.display = 'none';
            }
        });
    }
    
    const memUsedEl = document.getElementById('mem-used');
    memUsedEl.textContent = data.memory.used_mb + ' / ' + data.memory.total_mb + ' MB';
    const totalGbEl = document.getElementById('mem-total-gb');
    if (totalGbEl) totalGbEl.textContent = Math.round(data.memory.total_mb / 1024) + ' GB';
    const memPercentEl = document.getElementById('mem-percent');
    memPercentEl.textContent = data.memory.used_percent + '%';
    updateProgressBar('mem-bar', 'mem-text', data.memory.used_percent);
    document.getElementById('mem-cached').textContent = data.memory.cached_mb + ' MB';

    // Dynamic color coding based on memory utilization
    const percent = data.memory.used_percent;
    memPercentEl.className = 'value hot';
    memUsedEl.className = 'value';
    if (percent > 90) {
        memPercentEl.className = 'value crit';
        memUsedEl.className = 'value crit';
    } else if (percent > 75) {
        memPercentEl.className = 'value warn';
        memUsedEl.className = 'value warn';
    }
    
    // CPU Heatmap logic
    if (data.cpu.cores) {
        const heatmapContainer = document.getElementById('cpu-heatmap');
        const cores = data.cpu.cores;
        
        // Set grid columns based on number of cores (e.g. 2 columns for <= 4 cores, 4 cols for more)
        const cols = cores.length <= 4 ? 2 : (cores.length <= 16 ? 4 : 8);
        heatmapContainer.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
        
        // Initialize boxes if not already done
        if (heatmapContainer.children.length !== cores.length || heatmapContainer.children[0].className !== 'core') {
            heatmapContainer.innerHTML = '';
            cores.forEach((_, i) => {
                const box = document.createElement('div');
                box.className = 'core';
                box.innerHTML = `<div class="core-fill"></div><span class="core-label">Core ${i}</span><span class="core-value">0%</span>`;
                heatmapContainer.appendChild(box);
            });
        }
        
        // Update boxes
        cores.forEach((load, i) => {
            const box = heatmapContainer.children[i];
            box.querySelector('.core-value').textContent = Math.round(load) + '%';
            
            // Set display mode logic
            const fill = box.querySelector('.core-fill');
            const mode = window.CONFIG.core_display_mode || 'cascade';
            box.setAttribute('data-mode', mode);
            
            if (mode === 'cascade') {
                fill.style.height = '100%'; // let CSS handle fill override, but set inline just in case
            } else {
                fill.style.height = load + '%';
            }
            
            // Find matching tier
            let activeColor = 'theme';
            const tiers = window.CONFIG.cpu_tiers || [];
            for (let t = tiers.length - 1; t >= 0; t--) {
                if (load >= tiers[t].threshold) {
                    activeColor = tiers[t].color;
                    break;
                }
            }

            let colorVal;
            if (activeColor === 'theme') {
                if (load < 1) {
                    colorVal = mode === 'cascade' ? 'var(--bg-1)' : 'var(--bg-2)';
                } else {
                    colorVal = 'var(--fg)';
                }
            } else {
                colorVal = activeColor;
            }
            
            fill.style.backgroundColor = colorVal;
            
            if (load < 1) {
                fill.style.opacity = '1';
                fill.style.boxShadow = 'none';
                fill.removeAttribute('data-state');
            } else {
                fill.style.opacity = 0.3 + (load / 100) * 0.7;
                
                if (window.CONFIG.glow_enabled && (document.body.dataset.glow !== 'off')) {
                    const glowOpacity = window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35;
                    const glowSize = window.CONFIG.glow_size !== undefined ? window.CONFIG.glow_size : 8;
                    const glowColor = activeColor === 'theme' ? 'var(--glow)' : `${activeColor}${Math.round(glowOpacity * 255).toString(16).padStart(2, '0')}`;
                    fill.style.boxShadow = `0 0 ${glowSize}px ${glowColor}`;
                } else {
                    fill.style.boxShadow = 'none';
                }
                
                // Keep data-state attribute for compatibility
                if (load >= 85) {
                    fill.setAttribute('data-state', 'crit');
                } else if (load >= 35) {
                    fill.setAttribute('data-state', 'warn');
                } else {
                    fill.removeAttribute('data-state');
                }
            }
        });
    }
    
    if (data.cpu.cpu_name) {
        document.getElementById('cpu-name').textContent = data.cpu.cpu_name;
    }
    
    document.getElementById('cpu-load-1').textContent = data.cpu.load_1min;
    document.getElementById('cpu-load-5').textContent = data.cpu.load_5min;
    document.getElementById('cpu-load-15').textContent = data.cpu.load_15min;
    
    const processList = document.getElementById('process-list');
    processList.innerHTML = '';
    data.processes.forEach(proc => {
        const row = processList.insertRow();
        row.innerHTML = `
            <td class="proc-pid">${escapeHtml(proc.pid)}</td>
            <td class="proc-name" title="${escapeHtml(proc.name)}">${escapeHtml(proc.name)}</td>
            <td class="proc-num">${escapeHtml(proc.cpu_percent)}%</td>
            <td class="proc-num">${escapeHtml(proc.memory_percent)}%</td>
        `;
    });
    
    document.getElementById('upload-speed').textContent = data.network.upload_speed_mbps;
    document.getElementById('download-speed').textContent = data.network.download_speed_mbps;
    document.getElementById('upload-speed-kb').textContent = data.network.upload_speed_kb + ' KB/s';
    document.getElementById('download-speed-kb').textContent = data.network.download_speed_kb + ' KB/s';
    
    document.getElementById('uptime').textContent = data.uptime.uptime_string;
    
    // Update DB stats if present
    if (data.db_stats) {
        const dbRecordCount = document.getElementById('db-record-count');
        const dbSize = document.getElementById('db-size');
        if (dbRecordCount) {
            dbRecordCount.textContent = data.db_stats.record_count;
        }
        if (dbSize) {
            dbSize.textContent = data.db_stats.db_size_mb + ' MB';
        }
    }
    
    // Update charts with first GPU utilization as representative for history
    const primaryGpuUtil = data.gpus && data.gpus.length > 0 ? (data.gpus[0].gpu_utilization || 0) : 0;
    updateCharts(primaryGpuUtil, data.memory.used_percent);
    
    document.getElementById('last-update').textContent = new Date().toLocaleTimeString();
}

// Coalesce incoming frames: a thaw-burst collapses to a single render of the
// newest frame, so the heavy DOM/innerHTML work never jams the main thread.
let latestMetrics = null, renderScheduled = false;
socket.on('metrics_update', (data) => {
    latestMetrics = data;
    if (renderScheduled) return;
    renderScheduled = true;
    requestAnimationFrame(() => {
        renderScheduled = false;
        const d = latestMetrics; latestMetrics = null;
        if (d) { try { renderMetrics(d); } catch (e) { console.error('renderMetrics failed:', e); } }
    });
});

// Database toggle handling
const dbCheckbox = document.getElementById('enableDatabase');
if (dbCheckbox) {
    dbCheckbox.addEventListener('change', function() {
        const dbSettings = document.querySelectorAll('#dbSettings, [id^="db"]');
        if (this.checked) {
            document.getElementById('dbSettings').classList.remove('db-disabled');
        } else {
            document.getElementById('dbSettings').classList.add('db-disabled');
        }
    });
}

function openSettings() {
    document.getElementById('settingsModal').style.display = 'block';
}

function closeSettings() {
    document.getElementById('settingsModal').style.display = 'none';
    
    // Revert settings to saved config if not saved
    document.body.dataset.palette = window.CONFIG.palette;
    document.querySelectorAll('.palette-btn').forEach(b => b.classList.remove('active'));
    const activeBtn = document.getElementById('palette-btn-' + window.CONFIG.palette);
    if (activeBtn) activeBtn.classList.add('active');
    
    document.body.dataset.scanlines = window.CONFIG.scanlines_enabled ? 'on' : 'off';
    const scanlinesToggle = document.getElementById('scanlines');
    if (scanlinesToggle) scanlinesToggle.checked = window.CONFIG.scanlines_enabled;
    
    document.body.dataset.glow = window.CONFIG.glow_enabled ? 'on' : 'off';
    const glowToggle = document.getElementById('glowEffect');
    if (glowToggle) glowToggle.checked = window.CONFIG.glow_enabled;
    
    document.documentElement.style.setProperty('--font-scale', window.CONFIG.font_scale / 100);
    const fontScaleSlider = document.getElementById('fontScale');
    if (fontScaleSlider) {
        fontScaleSlider.value = window.CONFIG.font_scale;
        const label = document.getElementById('fontScaleLabel');
        if (label) label.textContent = window.CONFIG.font_scale + '%';
    }
    
    const coreModeSelect = document.getElementById('coreDisplayMode');
    if (coreModeSelect) {
        coreModeSelect.value = window.CONFIG.core_display_mode;
    }
    
    if (typeof updateChartColorsFromTheme !== 'undefined') updateChartColorsFromTheme();
}

function saveSettings() {
    const primaryColor = document.getElementById('primaryColor').value;
    const chartFillHex = document.getElementById('chartFillColor').value;
    
    // Get current values to check if DB settings changed
    const currentDbEnabled = window.CONFIG.enable_database;
    const currentDbRetention = window.CONFIG.db_retention_days;
    const currentDbInterval = window.CONFIG.db_sample_interval;
    
    // Get new values
    const newDbEnabled = document.getElementById('enableDatabase').checked;
    const newDbRetention = parseInt(document.getElementById('dbRetentionDays').value);
    const newDbInterval = parseInt(document.getElementById('dbSampleInterval').value);
    
    // Check if database settings changed
    const dbSettingsChanged = (
        currentDbEnabled !== newDbEnabled ||
        currentDbRetention !== newDbRetention ||
        currentDbInterval !== newDbInterval
    );
    
    const config = {
        primary_color: primaryColor,
        secondary_color: document.getElementById('secondaryColor').value,
        background_color: document.getElementById('backgroundColor').value,
        panel_background: document.getElementById('panelBackground').value,
        glow_color: window.CONFIG.glow_color || hexToRgba(primaryColor, window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35),
        chart_fill_color: hexToRgba(chartFillHex, 0.1),
        chart_timeframe: parseInt(document.getElementById('chartTimeframe').value),
        palette: document.body.dataset.palette,
        scanlines_enabled: document.getElementById('scanlines') ? document.getElementById('scanlines').checked : false,
        glow_enabled: document.getElementById('glowEffect') ? document.getElementById('glowEffect').checked : window.CONFIG.glow_enabled,
        font_scale: document.getElementById('fontScale') ? parseInt(document.getElementById('fontScale').value) : window.CONFIG.font_scale,
        core_display_mode: document.getElementById('coreDisplayMode') ? document.getElementById('coreDisplayMode').value : window.CONFIG.core_display_mode,
        cpu_tiers: window.CONFIG.cpu_tiers || [],
        enable_database: newDbEnabled,
        db_retention_days: newDbRetention,
        db_sample_interval: newDbInterval,
        db_path: window.CONFIG.db_path,
        db_write_buffer_size: window.CONFIG.db_write_buffer_size,
        glow_opacity: window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35,
        glow_size: window.CONFIG.glow_size !== undefined ? window.CONFIG.glow_size : 8,
        scanline_opacity: window.CONFIG.scanline_opacity !== undefined ? window.CONFIG.scanline_opacity : 0.18,
        scanline_size: window.CONFIG.scanline_size !== undefined ? window.CONFIG.scanline_size : 2,
        scanline_thickness: window.CONFIG.scanline_thickness !== undefined ? window.CONFIG.scanline_thickness : 1,
        override_theme_glow: !!window.CONFIG.override_theme_glow
    };
    
    fetch('/save_config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config)
    })
    .then(response => {
        return response.json().then(data => ({
            ok: response.ok,
            status: response.status,
            body: data
        }));
    })
    .then(({ ok, status, body }) => {
        if (ok && body.success) {
            if (dbSettingsChanged) {
                alert('Settings saved! Please restart the server for database changes to take effect.');
            } else {
                alert('Settings saved! Reloading page...');
            }
            location.reload();
        } else {
            alert('Failed to save settings: ' + (body.error || 'Unknown validation error'));
        }
    })
    .catch(err => {
        alert('Error saving settings: ' + err.message);
    });
}

function resetToDefault() {
    if (confirm('Reset all settings to default?')) {
        fetch('/reset_config', {
            method: 'POST'
        })
        .then(response => {
            return response.json().then(data => ({
                ok: response.ok,
                body: data
            }));
        })
        .then(({ ok, body }) => {
            if (ok && body.success) {
                location.reload();
            } else {
                alert('Failed to reset settings: ' + (body.error || 'Unknown error'));
            }
        })
        .catch(err => {
            alert('Error resetting settings: ' + err.message);
        });
    }
}

window.onclick = function(event) {
    const modal = document.getElementById('settingsModal');
    if (event.target == modal) {
        closeSettings();
    }
}

// Live setting previews
document.addEventListener('DOMContentLoaded', () => {
    const glowToggle = document.getElementById('glowEffect');
    if (glowToggle) {
        glowToggle.addEventListener('change', e => {
            document.body.dataset.glow = e.target.checked ? 'on' : 'off';
            applyChartGlow();
            if (typeof updateChartColorsFromTheme !== 'undefined') updateChartColorsFromTheme();
        });
    }
    const fontScaleSlider = document.getElementById('fontScale');
    if (fontScaleSlider) {
        fontScaleSlider.addEventListener('input', e => {
            const label = document.getElementById('fontScaleLabel');
            if (label) label.textContent = e.target.value + '%';
            document.documentElement.style.setProperty('--font-scale', e.target.value / 100);
        });
    }
    const scanlinesToggle = document.getElementById('scanlines');
    if (scanlinesToggle) {
        scanlinesToggle.addEventListener('change', e => {
            document.body.dataset.scanlines = e.target.checked ? 'on' : 'off';
        });
    }
    const coreModeSelect = document.getElementById('coreDisplayMode');
    if (coreModeSelect) {
        coreModeSelect.addEventListener('change', e => {
            window.CONFIG.core_display_mode = e.target.value;
            // Live update happens automatically on next tick
        });
    }
    
    
    // Initial color update for charts
    if (typeof updateChartColorsFromTheme !== 'undefined') updateChartColorsFromTheme();
    
    // Initialize CRT and Glow CSS Variables
    updateCrtCssVariables();
});

// CPU Core Color Tiers Sub-Modal Handlers
let tempCpuTiers = [];

function openCpuTiersModal(e) {
    if (e) e.preventDefault();
    tempCpuTiers = JSON.parse(JSON.stringify(window.CONFIG.cpu_tiers || []));
    renderCpuTiersList();
    document.getElementById('cpuTiersModal').style.display = 'block';
}

function closeCpuTiersModal(e) {
    if (e) e.preventDefault();
    document.getElementById('cpuTiersModal').style.display = 'none';
}

function renderCpuTiersList() {
    const container = document.getElementById('cpuTiersContainer');
    container.innerHTML = '';
    
    tempCpuTiers.forEach((tier, index) => {
        const row = document.createElement('div');
        row.style.display = 'flex';
        row.style.alignItems = 'center';
        row.style.gap = '8px';
        row.style.padding = '4px 0';
        row.style.borderBottom = '1px dashed rgba(255,255,255,0.05)';
        
        // Threshold input (locked to 0 for index 0)
        const thresholdInput = document.createElement('input');
        thresholdInput.type = 'number';
        thresholdInput.className = 'terminal-input';
        thresholdInput.style.width = '60px';
        thresholdInput.style.padding = '2px 4px';
        thresholdInput.min = '0';
        thresholdInput.max = '100';
        thresholdInput.value = tier.threshold;
        if (index === 0) {
            thresholdInput.disabled = true;
            thresholdInput.style.opacity = '0.5';
        }
        thresholdInput.addEventListener('change', (e) => {
            let val = parseInt(e.target.value);
            if (isNaN(val)) val = 0;
            val = Math.max(0, Math.min(100, val));
            e.target.value = val;
            tempCpuTiers[index].threshold = val;
        });
        
        // Threshold label suffix
        const thresholdLabel = document.createElement('span');
        thresholdLabel.textContent = '%';
        thresholdLabel.style.color = 'var(--dim)';
        thresholdLabel.style.fontSize = 'var(--t-xs)';
        thresholdLabel.style.width = '15px';
        
        // Checkbox "Use Theme Color"
        const checkboxLabel = document.createElement('label');
        checkboxLabel.style.display = 'flex';
        checkboxLabel.style.alignItems = 'center';
        checkboxLabel.style.gap = '4px';
        checkboxLabel.style.cursor = 'pointer';
        checkboxLabel.style.fontSize = 'var(--t-micro)';
        checkboxLabel.style.color = 'var(--dim)';
        
        const themeCheckbox = document.createElement('input');
        themeCheckbox.type = 'checkbox';
        themeCheckbox.className = 'terminal-checkbox';
        themeCheckbox.checked = (tier.color === 'theme');
        
        const checkboxText = document.createElement('span');
        checkboxText.textContent = 'Theme Color';
        checkboxLabel.appendChild(themeCheckbox);
        checkboxLabel.appendChild(checkboxText);
        
        // Color picker
        const colorInput = document.createElement('input');
        colorInput.type = 'color';
        colorInput.className = 'terminal-color';
        colorInput.style.width = '40px';
        colorInput.style.height = '24px';
        colorInput.style.padding = '0';
        colorInput.style.cursor = 'pointer';
        
        // Determine color value
        if (tier.color === 'theme') {
            colorInput.value = window.CONFIG.primary_color || '#00ff00';
            colorInput.disabled = true;
            colorInput.style.opacity = '0.4';
        } else {
            colorInput.value = tier.color;
        }
        
        colorInput.addEventListener('input', (e) => {
            tempCpuTiers[index].color = e.target.value;
        });
        
        themeCheckbox.addEventListener('change', (e) => {
            if (e.target.checked) {
                tempCpuTiers[index].color = 'theme';
                colorInput.disabled = true;
                colorInput.style.opacity = '0.4';
                colorInput.value = window.CONFIG.primary_color || '#00ff00';
            } else {
                tempCpuTiers[index].color = colorInput.value;
                colorInput.disabled = false;
                colorInput.style.opacity = '1';
            }
        });
        
        // Delete button
        const deleteBtn = document.createElement('button');
        deleteBtn.className = 'modal-btn modal-btn-secondary';
        deleteBtn.style.padding = '2px 8px';
        deleteBtn.style.fontSize = 'var(--t-micro)';
        deleteBtn.style.lineHeight = '1';
        deleteBtn.style.cursor = 'pointer';
        deleteBtn.textContent = 'Delete';
        if (index === 0) {
            deleteBtn.disabled = true;
            deleteBtn.style.opacity = '0.3';
            deleteBtn.style.cursor = 'default';
        }
        deleteBtn.addEventListener('click', (e) => {
            e.preventDefault();
            if (tempCpuTiers.length <= 2) {
                alert('A minimum of 2 tiers is required.');
                return;
            }
            tempCpuTiers.splice(index, 1);
            renderCpuTiersList();
        });
        
        row.appendChild(thresholdInput);
        row.appendChild(thresholdLabel);
        row.appendChild(checkboxLabel);
        row.appendChild(colorInput);
        row.appendChild(deleteBtn);
        container.appendChild(row);
    });
}

function addCpuTier(e) {
    if (e) e.preventDefault();
    if (tempCpuTiers.length >= 10) {
        alert('A maximum of 10 tiers is allowed.');
        return;
    }
    // Set default threshold to last + 10, capped at 100
    const lastThreshold = tempCpuTiers[tempCpuTiers.length - 1].threshold;
    const newThreshold = Math.min(100, lastThreshold + 10);
    tempCpuTiers.push({
        threshold: newThreshold,
        color: '#ff9500' // Orange default for new warning tier
    });
    renderCpuTiersList();
    // Scroll container to bottom
    const container = document.getElementById('cpuTiersContainer');
    container.scrollTop = container.scrollHeight;
}

function applyCpuTiers(e) {
    if (e) e.preventDefault();
    
    // Sort tiers by threshold
    tempCpuTiers.sort((a, b) => a.threshold - b.threshold);
    
    // Validate we don't have duplicate thresholds
    for (let i = 1; i < tempCpuTiers.length; i++) {
        if (tempCpuTiers[i].threshold === tempCpuTiers[i-1].threshold) {
            alert(`Duplicate threshold percentage detected: ${tempCpuTiers[i].threshold}%. Each tier must have a unique threshold.`);
            return;
        }
    }
    
    window.CONFIG.cpu_tiers = tempCpuTiers;
    closeCpuTiersModal();
}

// CRT & Glow Tuning Modal Handlers
function openCrtModal(e) {
    if (e) e.preventDefault();
    
    const glowOpacity = window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35;
    const glowSize = window.CONFIG.glow_size !== undefined ? window.CONFIG.glow_size : 8;
    const scanlineOpacity = window.CONFIG.scanline_opacity !== undefined ? window.CONFIG.scanline_opacity : 0.18;
    const scanlineSize = window.CONFIG.scanline_size !== undefined ? window.CONFIG.scanline_size : 2;
    const scanlineThickness = window.CONFIG.scanline_thickness !== undefined ? window.CONFIG.scanline_thickness : 1;
    
    document.getElementById('glowOpacity').value = glowOpacity;
    document.getElementById('glowOpacityLabel').textContent = Math.round(glowOpacity * 100) + '%';
    
    document.getElementById('glowSize').value = glowSize;
    document.getElementById('glowSizeLabel').textContent = glowSize + 'px';
    
    document.getElementById('scanlineOpacity').value = scanlineOpacity;
    document.getElementById('scanlineOpacityLabel').textContent = Math.round(scanlineOpacity * 100) + '%';
    
    document.getElementById('scanlineSize').value = scanlineSize;
    document.getElementById('scanlineSizeLabel').textContent = scanlineSize + 'px';
    
    document.getElementById('scanlineThickness').value = scanlineThickness;
    document.getElementById('scanlineThicknessLabel').textContent = scanlineThickness + 'px';
    
    const currentPalette = document.body.dataset.palette || 'green';
    const overrideCheckbox = document.getElementById('overrideThemeGlow');
    const overrideRow = document.getElementById('overrideThemeGlowRow');
    const glowPicker = document.getElementById('glowColorPicker');
    
    if (overrideRow && overrideCheckbox) {
        if (currentPalette === 'custom') {
            overrideRow.style.display = 'none';
            if (glowPicker) glowPicker.disabled = false;
        } else {
            overrideRow.style.display = 'flex';
            overrideCheckbox.checked = !!window.CONFIG.override_theme_glow;
            if (glowPicker) glowPicker.disabled = !overrideCheckbox.checked;
        }
    }
    
    if (glowPicker) {
        glowPicker.value = rgbaToHex(window.CONFIG.glow_color || 'rgba(0, 255, 102, 0.35)');
    }
    
    updateCrtPreview();
    document.getElementById('crtModal').style.display = 'block';
}

function closeCrtModal(e) {
    if (e) e.preventDefault();
    document.getElementById('crtModal').style.display = 'none';
}

window.toggleOverrideGlowCheckbox = function() {
    const overrideCheckbox = document.getElementById('overrideThemeGlow');
    const glowPicker = document.getElementById('glowColorPicker');
    if (overrideCheckbox && glowPicker) {
        glowPicker.disabled = !overrideCheckbox.checked;
    }
    updateCrtPreview();
};

function applyCrtSettings(e) {
    if (e) e.preventDefault();
    
    window.CONFIG.glow_opacity = parseFloat(document.getElementById('glowOpacity').value);
    window.CONFIG.glow_size = parseInt(document.getElementById('glowSize').value);
    window.CONFIG.scanline_opacity = parseFloat(document.getElementById('scanlineOpacity').value);
    window.CONFIG.scanline_size = parseInt(document.getElementById('scanlineSize').value);
    window.CONFIG.scanline_thickness = parseInt(document.getElementById('scanlineThickness').value);
    
    const overrideCheckbox = document.getElementById('overrideThemeGlow');
    if (overrideCheckbox) {
        window.CONFIG.override_theme_glow = overrideCheckbox.checked;
    }
    
    const glowColorHex = document.getElementById('glowColorPicker').value;
    window.CONFIG.glow_color = hexToRgba(glowColorHex, window.CONFIG.glow_opacity);
    
    // Apply CSS variables to documentElement/body
    updateCrtCssVariables();
    
    closeCrtModal();
}

function updateCrtCssVariables() {
    const root = document.body || document.documentElement;
    
    const glowOpacity = window.CONFIG.glow_opacity !== undefined ? window.CONFIG.glow_opacity : 0.35;
    const glowSize = window.CONFIG.glow_size !== undefined ? window.CONFIG.glow_size : 8;
    const scanlineOpacity = window.CONFIG.scanline_opacity !== undefined ? window.CONFIG.scanline_opacity : 0.18;
    const scanlineSize = window.CONFIG.scanline_size !== undefined ? window.CONFIG.scanline_size : 2;
    const scanlineThickness = window.CONFIG.scanline_thickness !== undefined ? window.CONFIG.scanline_thickness : 1;
    
    root.style.setProperty('--glow-opacity', glowOpacity);
    root.style.setProperty('--glow-size', glowSize + 'px');
    root.style.setProperty('--scanline-density', scanlineSize + 'px');
    root.style.setProperty('--scanline-thickness', scanlineThickness + 'px');
    root.style.setProperty('--scanline-opacity', scanlineOpacity);
    
    const currentPalette = document.body.dataset.palette || 'green';
    let targetGlowColor = window.CONFIG.glow_color;
    
    if (currentPalette !== 'custom' && !window.CONFIG.override_theme_glow) {
        if (window.PALETTES && window.PALETTES[currentPalette]) {
            targetGlowColor = window.PALETTES[currentPalette].glow_color;
        }
    }
    
    if (targetGlowColor) {
        const match = targetGlowColor.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
        if (match) {
            root.style.setProperty('--glow-rgb', `${match[1]}, ${match[2]}, ${match[3]}`);
        }
    }
}

function updateCrtPreview() {
    const previewBox = document.getElementById('crtPreviewArea');
    const previewOverlay = document.getElementById('crtPreviewOverlay');
    const textBig = document.getElementById('crtPreviewTextBig');
    const textSmall = document.getElementById('crtPreviewTextSmall');
    if (!previewBox || !previewOverlay) return;
    
    const glowOpacity = parseFloat(document.getElementById('glowOpacity').value);
    const glowSize = parseInt(document.getElementById('glowSize').value);
    const scanlineOpacity = parseFloat(document.getElementById('scanlineOpacity').value);
    const scanlineSize = parseInt(document.getElementById('scanlineSize').value);
    const scanlineThickness = parseInt(document.getElementById('scanlineThickness').value);
    
    const currentPalette = document.body.dataset.palette || 'green';
    const overrideCheckbox = document.getElementById('overrideThemeGlow');
    let glowColorHex = document.getElementById('glowColorPicker').value;
    
    if (currentPalette !== 'custom' && overrideCheckbox && !overrideCheckbox.checked) {
        if (window.PALETTES && window.PALETTES[currentPalette]) {
            glowColorHex = rgbaToHex(window.PALETTES[currentPalette].glow_color);
        }
    }
    
    const match = glowColorHex.match(/^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i);
    let r = 0, g = 255, b = 102;
    if (match) {
        r = parseInt(match[1], 16);
        g = parseInt(match[2], 16);
        b = parseInt(match[3], 16);
    }
    const glowRgb = `${r}, ${g}, ${b}`;
    
    const glowStyle = `rgba(${glowRgb}, ${glowOpacity})`;
    textBig.style.color = `rgb(${glowRgb})`;
    textBig.style.textShadow = `0 0 ${glowSize}px ${glowStyle}`;
    textSmall.style.color = `rgb(${glowRgb})`;
    textSmall.style.textShadow = `0 0 ${glowSize}px ${glowStyle}`;
    
    previewBox.style.borderColor = `rgba(${glowRgb}, 0.4)`;
    previewBox.style.boxShadow = `inset 0 0 ${glowSize}px rgba(${glowRgb}, ${glowOpacity * 0.5})`;
    
    previewOverlay.style.background = `repeating-linear-gradient(to bottom, transparent 0 ${scanlineSize}px, rgba(0,0,0,${scanlineOpacity}) ${scanlineSize}px calc(${scanlineSize}px + ${scanlineThickness}px))`;
}

function hexToRgbRaw(hex) {
    const match = hex.match(/^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i);
    if (match) {
        return `${parseInt(match[1], 16)}, ${parseInt(match[2], 16)}, ${parseInt(match[3], 16)}`;
    }
    return '0, 255, 102';
}

// Custom Theme Modal Handlers
function openCustomThemeModal(e) {
    if (e) e.preventDefault();
    
    const currentPalette = document.body.dataset.palette || 'green';
    let basePrimary = '#00ff66';
    let baseSecondary = '#00ff66';
    let baseBg = '#000000';
    let basePanel = '#151515';
    let baseChartFill = 'rgba(0, 255, 0, 0.1)';
    
    if (currentPalette !== 'custom' && window.PALETTES && window.PALETTES[currentPalette]) {
        const p = window.PALETTES[currentPalette];
        basePrimary = p.primary_color;
        baseSecondary = p.secondary_color;
        baseBg = p.background_color;
        basePanel = p.panel_background;
        baseChartFill = p.chart_fill_color;
        window.CONFIG.glow_color = p.glow_color;
    } else {
        basePrimary = window.CONFIG.primary_color || '#00ff66';
        baseSecondary = window.CONFIG.secondary_color || '#00ff66';
        baseBg = window.CONFIG.background_color || '#000000';
        basePanel = window.CONFIG.panel_background || '#151515';
        baseChartFill = window.CONFIG.chart_fill_color || 'rgba(0, 255, 0, 0.1)';
    }
    
    document.getElementById('primaryColor').value = basePrimary;
    document.getElementById('secondaryColor').value = baseSecondary;
    document.getElementById('backgroundColor').value = baseBg;
    document.getElementById('panelBackground').value = basePanel;
    
    const chartFillInput = document.getElementById('chartFillColor');
    if (chartFillInput) {
        chartFillInput.value = rgbaToHex(baseChartFill);
    }
    
    updateThemePreview();
    document.getElementById('customThemeModal').style.display = 'block';
}

function closeCustomThemeModal(e) {
    if (e) e.preventDefault();
    document.getElementById('customThemeModal').style.display = 'none';
}

function updateThemePreview() {
    const root = document.getElementById('themePreviewArea');
    if (!root) return;
    
    const fg = document.getElementById('primaryColor').value;
    const hot = document.getElementById('secondaryColor').value;
    const bg = document.getElementById('backgroundColor').value;
    const panelBg = document.getElementById('panelBackground').value;
    const chartFill = document.getElementById('chartFillColor').value;
    
    root.style.backgroundColor = bg;
    root.style.setProperty('--fg-preview', fg);
    root.style.setProperty('--hot-preview', hot);
    root.style.setProperty('--panel-preview', panelBg);
    root.style.setProperty('--grid-preview', hot + '40');
    root.style.setProperty('--fill-preview', chartFill);
}

function applyCustomTheme(e) {
    if (e) e.preventDefault();
    
    window.CONFIG.primary_color = document.getElementById('primaryColor').value;
    window.CONFIG.secondary_color = document.getElementById('secondaryColor').value;
    window.CONFIG.background_color = document.getElementById('backgroundColor').value;
    window.CONFIG.panel_background = document.getElementById('panelBackground').value;
    
    const chartFillHex = document.getElementById('chartFillColor').value;
    window.CONFIG.chart_fill_color = hexToRgba(chartFillHex, 0.1);
    
    // Update live page styles immediately if the current palette is custom
    if (document.body.dataset.palette === 'custom') {
        let customStyle = document.getElementById('custom-palette-style');
        if (!customStyle) {
            customStyle = document.createElement('style');
            customStyle.id = 'custom-palette-style';
            document.head.appendChild(customStyle);
        }
        customStyle.innerHTML = `
            [data-palette="custom"] {
                --bg: ${window.CONFIG.background_color};
                --bg-1: ${window.CONFIG.panel_background};
                --bg-2: ${window.CONFIG.background_color};
                --grid: ${window.CONFIG.secondary_color}40;
                --chrome: ${window.CONFIG.secondary_color}b0;
                --dim: ${window.CONFIG.primary_color}80;
                --fg: ${window.CONFIG.primary_color};
                --hot: ${window.CONFIG.secondary_color};
            }
        `;
        
        // Update body's inline --glow-rgb dynamically to match the primary custom color
        const prim = window.CONFIG.primary_color;
        const match = prim.match(/^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i);
        if (match) {
            const r = parseInt(match[1], 16);
            const g = parseInt(match[2], 16);
            const b = parseInt(match[3], 16);
            document.body.style.setProperty('--glow-rgb', `${r}, ${g}, ${b}`);
        }
        
        if (typeof updateChartColorsFromTheme !== 'undefined') {
            updateChartColorsFromTheme();
        }
    }
    
    closeCustomThemeModal();
}
