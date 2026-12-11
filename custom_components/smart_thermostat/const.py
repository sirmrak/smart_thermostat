"""Constants for the Smart Thermostat integration."""
from __future__ import annotations

DOMAIN = "smart_thermostat"
PLATFORMS = ["climate", "sensor", "number", "switch", "binary_sensor"]

# ---------------------------------------------------------------------------
# Config Keys
# ---------------------------------------------------------------------------
CONF_ENTRY_TYPE = "entry_type"

# Thermostat keys
CONF_TEMP_SENSORS = "temp_sensors"
CONF_MIN_MAX_ENTRY_ID = "min_max_entry_id"
CONF_LOG_LEVEL = "log_level"
CONF_HVAC_MODES = "hvac_modes"
CONF_MIN_TEMP = "min_temp"
CONF_MAX_TEMP = "max_temp"
CONF_TARGET_TEMP_STEP = "target_temp_step"

# HVAC Mode Options
HVAC_MODE_OPTION_BOTH = "both"
HVAC_MODE_OPTION_HEAT_ONLY = "heat_only"
HVAC_MODE_OPTION_COOL_ONLY = "cool_only"

# Radiator keys
CONF_PHYSICAL_TRVS = "physical_trvs"
CONF_POSITION_SENSOR = "position_sensor"
CONF_MASTER_ENTITY = "master_entity"
CONF_STEP = "step"
CONF_DEADBAND = "deadband"
CONF_HOLD_OFF = "hold_off"
CONF_DEBOUNCE = "debounce"
CONF_MAX_POSITION = "max_position"

# Cooler keys
CONF_ACTUATOR_ENTITY = "actuator_entity"
CONF_MIN_SPEED = "min_speed"
CONF_MAX_SPEED = "max_speed"

# PID coefficients (Thermostat)
CONF_KP = "kp"
CONF_KI = "ki"
CONF_KD = "kd"
CONF_D_FILTER = "d_filter"
CONF_ERROR_DEADBAND = "error_deadband"

# Manual mode (Thermostat)
CONF_MANUAL_MODE = "manual_mode"
CONF_MANUAL_POSITION = "manual_position"

# Preset keys (Thermostat)
CONF_PRESET_HOME = "preset_home"
CONF_PRESET_COMFORT = "preset_comfort"
CONF_PRESET_SLEEP = "preset_sleep"
CONF_PRESET_AWAY = "preset_away"
CONF_PRESET_BOOST = "preset_boost"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_KP = 100.0
DEFAULT_KI = 0.01
DEFAULT_KD = 0.0
DEFAULT_D_FILTER = 0.8          # Low-pass filter alpha for D-term (0.0 - off, 0.99 - heavy)
DEFAULT_ERROR_DEADBAND = 0.005  # PID error deadband (C)

DEFAULT_DEADBAND = 5.0          # Nudge position deadband (%)
DEFAULT_STEP = 0.5              # Nudge temperature step (C)
DEFAULT_HOLD_OFF = 60           # Min seconds between Nudge commands
DEFAULT_DEBOUNCE = 10           # Debounce for state changes (s)
DEFAULT_MAX_POSITION = 100.0    # Max valve position (%)
DEFAULT_LOG_LEVEL = "warning"

DEFAULT_MIN_SPEED = 20.0
DEFAULT_MAX_SPEED = 100.0
DEFAULT_COOLER_HOLD_OFF = 30
DEFAULT_COOLER_DEADBAND = 2.0

DEFAULT_MIN_TEMP = 15.0
DEFAULT_MAX_TEMP = 25.0
DEFAULT_TARGET_TEMP_STEP = 0.1

DEFAULT_PRESET_HOME = 24.0
DEFAULT_PRESET_COMFORT = 24.0
DEFAULT_PRESET_SLEEP = 23.5
DEFAULT_PRESET_AWAY = 18.0
DEFAULT_PRESET_BOOST = 26.0

# ---------------------------------------------------------------------------
# Entry & Subentry Types
# ---------------------------------------------------------------------------
ENTRY_TYPE_THERMOSTAT = "thermostat"
ENTRY_TYPE_RADIATOR = "radiator"
ENTRY_TYPE_COOLER = "cooler"

SUBENTRY_RADIATOR = "radiator"
SUBENTRY_COOLER = "cooler"