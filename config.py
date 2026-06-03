"""
Strix Halo Monitor - Configuration Management
Handles application settings, defaults, and config file I/O.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any
from pydantic import BaseModel, field_validator, Field, ValidationError
import os
from functools import lru_cache

# Setup logging
LOG_DIR = Path.home() / '.config' / 'strix_monitor'
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / 'monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Application version
VERSION = "0.7.1"

# Config file path
CONFIG_FILE = LOG_DIR / 'config.json'

# Default configuration
DEFAULT_CONFIG = {
    'primary_color': '#00ff00',
    'secondary_color': '#00cc00',
    'background_color': '#0a0a0a',
    'panel_background': '#1a1a1a',
    'glow_color': 'rgba(0, 255, 0, 0.2)',
    'chart_fill_color': 'rgba(0, 255, 0, 0.1)',
    'chart_timeframe': 60,
    'allowed_origins': ["*"],
    # UI theme settings
    'palette': 'green',
    'scanlines_enabled': False,
    'glow_enabled': True,
    'font_scale': 130,
    'core_display_mode': 'cascade',
    # Database settings
    'enable_database': False,
    'db_path': str(LOG_DIR / 'metrics.db'),
    'db_retention_days': 7,
    'db_sample_interval': 10,
    'db_write_buffer_size': 6,  # Buffer 6 samples before writing (60 seconds at 10s interval)
    'cpu_tiers': [
        {"threshold": 0, "color": "#151515"},
        {"threshold": 1, "color": "theme"},
        {"threshold": 35, "color": "#ff9500"},
        {"threshold": 70, "color": "#ff3b30"},
        {"threshold": 85, "color": "#af52de"}
    ],
    # CRT glow and scanline customization
    'glow_opacity': 0.35,
    'glow_size': 8,
    'scanline_opacity': 0.18,
    'scanline_size': 2,
    'scanline_thickness': 1,
    'override_theme_glow': False
}

class MonitorConfig(BaseModel):
    """Validated configuration model for Strix Halo Monitor."""
    
    # UI Colors
    primary_color: str = Field(
        ..., 
        description="Primary UI color in hex format"
    )
    secondary_color: str = Field(
        ...,
        description="Secondary UI color in hex format"
    )
    background_color: str = Field(
        ...,
        description="Background color in hex format"
    )
    panel_background: str = Field(
        ...,
        description="Panel background color in hex format"
    )
    glow_color: str = Field(
        ...,
        description="Glow effect color in rgba format"
    )
    chart_fill_color: str = Field(
        ...,
        description="Chart fill color in rgba format"
    )
    
    # Chart settings
    chart_timeframe: int = Field(
        60,
        ge=30,
        le=600,
        description="Chart history timeframe in seconds (30-600)"
    )

    # UI theme settings
    palette: str = Field(
        'green',
        description="Color palette: 'green', 'amber', 'ice', or 'custom'"
    )
    scanlines_enabled: bool = Field(
        False,
        description="Enable CRT scanline overlay"
    )
    glow_enabled: bool = Field(
        True,
        description="Enable subtle glow effects"
    )
    font_scale: int = Field(
        130,
        ge=75,
        le=200,
        description="Global font scale percentage (75-200)"
    )
    core_display_mode: str = Field(
        'cascade',
        description="CPU core display mode ('cascade' or 'bar')"
    )
    override_theme_glow: bool = Field(
        False,
        description="Override the theme's hardcoded glow color with a custom one"
    )
    
    # Glow and scanline tuning
    glow_opacity: float = Field(
        0.35,
        ge=0.0,
        le=1.0,
        description="Glow effect opacity (0.0-1.0)"
    )
    glow_size: int = Field(
        8,
        ge=1,
        le=20,
        description="Glow shadow size in pixels (1-20)"
    )
    scanline_opacity: float = Field(
        0.18,
        ge=0.0,
        le=1.0,
        description="Scanline line opacity (0.0-1.0)"
    )
    scanline_size: int = Field(
        2,
        ge=1,
        le=10,
        description="Scanline spacing/size in pixels (1-10)"
    )
    scanline_thickness: int = Field(
        1,
        ge=1,
        le=5,
        description="Scanline line thickness in pixels (1-5)"
    )
    
    # Security settings
    allowed_origins: list[str] = Field(default_factory=lambda: ["*"], description="List of allowed CORS origins")
    
    # Database settings
    enable_database: bool = Field(
        False,
        description="Enable historical data storage"
    )
    db_path: str = Field(
        ...,
        description="Database file path"
    )
    db_retention_days: int = Field(
        7,
        ge=1,
        le=365,
        description="Data retention period in days (1-365)"
    )
    db_sample_interval: int = Field(
        10,
        ge=1,
        le=300,
        description="Data sampling interval in seconds (1-300)"
    )
    db_write_buffer_size: int = Field(
        6,
        ge=1,
        le=60,
        description="Number of samples to buffer before writing to database"
    )
    cpu_tiers: list[dict] = Field(
        default_factory=lambda: [
            {"threshold": 0, "color": "theme"},
            {"threshold": 35, "color": "#ffaa00"},
            {"threshold": 70, "color": "#ffaa00"},
            {"threshold": 85, "color": "#ff3b30"}
        ],
        description="CPU utilization color tiers (threshold and color)"
    )

    @field_validator('cpu_tiers')
    @classmethod
    def validate_cpu_tiers(cls, v):
        """Validate CPU core display color tiers."""
        if not isinstance(v, list):
            raise ValueError("CPU tiers must be a list")
        if len(v) < 2 or len(v) > 10:
            raise ValueError("Number of CPU tiers must be between 2 and 10")
        
        cleaned_tiers = []
        for tier in v:
            if not isinstance(tier, dict):
                raise ValueError("Each tier must be a dictionary")
            if 'threshold' not in tier or 'color' not in tier:
                raise ValueError("Each tier must contain 'threshold' and 'color'")
            
            try:
                threshold = int(tier['threshold'])
            except (ValueError, TypeError):
                raise ValueError("Threshold must be an integer")
                
            if threshold < 0 or threshold > 100:
                raise ValueError("Threshold must be between 0 and 100")
                
            color = str(tier['color']).strip()
            # Must be a valid hex color or "theme"
            if color != "theme":
                if not color.startswith('#'):
                    raise ValueError(f"Color must start with '#' or be 'theme': {color}")
                if len(color) not in (4, 5, 7, 9):
                    raise ValueError(f"Invalid color format length: {color}")
                try:
                    int(color[1:], 16)
                except ValueError:
                    raise ValueError(f"Invalid hex color: {color}")
            
            cleaned_tiers.append({"threshold": threshold, "color": color})
            
        # Sort by threshold ascending
        cleaned_tiers.sort(key=lambda x: x['threshold'])
        
        # Ensure the first threshold is 0
        if cleaned_tiers[0]['threshold'] != 0:
            cleaned_tiers[0]['threshold'] = 0
            
        return cleaned_tiers

    @field_validator('allowed_origins', mode='before')
    @classmethod
    def validate_allowed_origins(cls, v):
        """Allow a single string and convert it to a list of strings."""
        if isinstance(v, str):
            return [v]
        return v

    @field_validator('palette')
    @classmethod
    def validate_palette(cls, v):
        """Validate palette choice."""
        if v not in ('green', 'amber', 'ice', 'galaxy', 'custom'):
            raise ValueError(f"Invalid palette '{v}': must be 'green', 'amber', 'ice', 'galaxy', or 'custom'")
        return v

    @field_validator('primary_color', 'secondary_color', 'background_color', 'panel_background')
    @classmethod
    def validate_hex_color(cls, v):
        """Validate hex color format."""
        if not isinstance(v, str) or not v.startswith('#') or len(v) != 7:
            raise ValueError(f"Invalid hex color format: {v}")
        try:
            int(v[1:], 16)  # Try to convert to integer
            return v
        except ValueError:
            raise ValueError(f"Invalid hex color value: {v}")
    
    @field_validator('glow_color', 'chart_fill_color')
    @classmethod
    def validate_rgba_color(cls, v):
        """Validate rgba color format."""
        if not isinstance(v, str):
            raise ValueError(f"Invalid rgba format: {v}")
        import re
        pattern = r'^rgba\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*(?:0|1|0?\.\d+)\s*\)$'
        if not re.match(pattern, v):
            raise ValueError(f"Invalid rgba format: {v}")
        return v
    
    @field_validator('db_path')
    @classmethod
    def validate_db_path(cls, v):
        """Validate database path."""
        if not v:
            raise ValueError("Database path cannot be empty")
        return v
    
    @field_validator('db_sample_interval')
    @classmethod
    def validate_sample_interval(cls, v, info):
        """Ensure sample interval is less than or equal to chart timeframe."""
        chart_timeframe = info.data.get('chart_timeframe', 60)
        if v > chart_timeframe:
            raise ValueError(
                f"Sample interval ({v}s) cannot exceed chart timeframe ({chart_timeframe}s)"
            )
        return v

class ConfigError(Exception):
    """Configuration-related errors."""
    pass

def load_config() -> Dict[str, Any]:
    """
    Load configuration from file with validation.
    
    Returns:
        dict: Validated configuration with defaults merged
        
    Raises:
        ConfigError: If configuration is invalid
    """
    try:
        # Start with defaults
        config = DEFAULT_CONFIG.copy()
        
        # Merge with user config if exists
        user_config = {}
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, 'r') as f:
                user_config = json.load(f)
                config.update(user_config)
            logger.info(f"Loaded configuration from {CONFIG_FILE}")
        else:
            logger.info("Using default configuration")
        
        # Validate the merged configuration
        validated_config = MonitorConfig(**config).model_dump()
        # Set glow/fill colors from the active palette when not explicitly set by user.
        # This prevents amber, ice, or galaxy palettes from always getting green glow/fill.
        if 'glow_color' not in user_config or 'chart_fill_color' not in user_config:
            palettes_path = Path(__file__).parent / 'themes' / 'default_palettes.json'
            try:
                with open(palettes_path, 'r') as pf:
                    palettes = json.load(pf)
                active_palette = validated_config.get('palette', 'green')
                if active_palette in palettes:
                    if 'glow_color' not in user_config:
                        validated_config['glow_color'] = palettes[active_palette].get(
                            'glow_color', "rgba(0, 255, 0, 0.2)"
                        )
                    if 'chart_fill_color' not in user_config:
                        validated_config['chart_fill_color'] = palettes[active_palette].get(
                            'chart_fill_color', "rgba(0, 255, 0, 0.1)"
                        )
            except Exception:
                # Palette file unavailable; keep whatever pydantic defaulted to
                pass

        return validated_config
        
    except ValidationError as e:
        logger.error(f"Invalid configuration: {str(e)}")
        raise ConfigError(f"Invalid configuration: {str(e)}")
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config file: {str(e)}")
        raise ConfigError(f"Invalid JSON in config file: {str(e)}")
    except Exception as e:
        logger.error(f"Error loading config: {str(e)}")
        raise ConfigError(f"Error loading config: {str(e)}")

def save_config(config: Dict[str, Any]) -> None:
    """
    Save validated configuration to file.
    
    Args:
        config: Dictionary of configuration settings
        
    Raises:
        ConfigError: If configuration is invalid or file operations fail
    """
    try:
        # Validate the configuration before saving
        validated_config = MonitorConfig(**config).model_dump()
        
        # Ensure config directory exists
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        
        # Save with secure permissions
        with open(CONFIG_FILE, 'w') as f:
            json.dump(validated_config, f, indent=2)
        
        # Set secure file permissions
        os.chmod(CONFIG_FILE, 0o600)  # Read/write only for owner
        
        logger.info(f"Configuration saved to {CONFIG_FILE}")
            
    except ValidationError as e:
        logger.error(f"Invalid configuration: {str(e)}")
        raise ConfigError(f"Invalid configuration: {str(e)}")
    except IOError as e:
        logger.error(f"Error saving config file: {str(e)}")
        raise ConfigError(f"Error saving config file: {str(e)}")
    except Exception as e:
        logger.error(f"Error saving config: {str(e)}")
        raise ConfigError(f"Error saving config: {str(e)}")

def reset_config() -> None:
    """Reset configuration to defaults."""
    try:
        save_config(DEFAULT_CONFIG.copy())
        logger.info("Configuration reset to defaults")
    except ConfigError as e:
        logger.error(f"Failed to reset config: {str(e)}")
        raise ConfigError(f"Failed to reset config: {str(e)}")

@lru_cache(maxsize=1)
def get_cached_config():
    """Get cached configuration to reduce disk I/O."""
    return load_config()
