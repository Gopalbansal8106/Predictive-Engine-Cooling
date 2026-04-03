"""
System configuration constants for the cooling control system.
All control parameters are centralized here for easy tuning.
"""

# Control Loop Settings
CONTROL_INTERVAL = 4.0  # seconds between control updates

# Temperature Control Parameters
DEFAULT_TARGET_TEMP = 45.0  # °C
TEMP_DEADBAND = 0.5  # °C - hysteresis to prevent oscillation

# Flow Control Parameters
Q_BASE = 1.0   # L/min - baseline flow rate
Q_MIN = 0    # L/min - minimum allowable flow
Q_MAX = 6.0    # L/min - maximum allowable flow
KP = 0.4       # Proportional gain for flow control
PUMP_PWM_MIN = 50   # idle circulation PWM


# PWM Conversion Parameters
FLOW_TO_PWM_SCALE = 255.0 / Q_MAX  # Linear mapping flow -> PWM
PWM_MIN = 0
PWM_MAX = 255

# Default System State
DEFAULT_HEATER_PWM = 0
DEFAULT_PUMP_PWM = 128