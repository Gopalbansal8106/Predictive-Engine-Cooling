"""
Control logic and AI prediction module.
Predictive coolant temperature control using a trained ML model.
"""

import time
import os
from typing import Dict, Tuple

import numpy as np
import joblib
import config

# ──────────────────────────────────────────────
# Load trained ML model and scaler (ONCE)
# ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

model = joblib.load(os.path.join(BASE_DIR, "../model/ridge_model.pkl"))
scaler = joblib.load(os.path.join(BASE_DIR, "../model/scaler.pkl"))

# Safety check
assert scaler.n_features_in_ == 10, \
    f"Scaler expects {scaler.n_features_in_} features"

# ──────────────────────────────────────────────
# Persistent state (temporal features)
# ──────────────────────────────────────────────
_prev_T_block = None
_prev_T_out = None
_prev_flow = None
_prev_heater_duty = None


# ──────────────────────────────────────────────
# Predictive ML model
# ──────────────────────────────────────────────
class PredictiveModel:
    """
    AI model for predicting future coolant outlet temperature.
    """

    def __init__(self):
        print("✓ Trained ML model and scaler loaded")

    def predict(self, telemetry: Dict) -> float:
        global _prev_T_block, _prev_T_out, _prev_flow, _prev_heater_duty

        # ─── Extract telemetry ───
        T_env = telemetry["T_env"]
        heater_duty = telemetry["heater_pwm"] * 100.0 / 255.0
        flow = telemetry["flow"]
        T_block = telemetry["T_block"]
        T_out = telemetry["T_out"]
        T_in = telemetry["T_in"]

        # ─── Initialize history ───
        if _prev_T_block is None:
            _prev_T_block = T_block
            _prev_T_out = T_out
            _prev_flow = flow
            _prev_heater_duty = heater_duty

        # ─── Feature vector (MUST MATCH TRAINING) ───
        X = np.array([[ 
            T_env,
            heater_duty,
            flow,
            T_block,
            T_out,
            T_in,
            _prev_T_block,
            _prev_T_out,
            _prev_flow,
            _prev_heater_duty
        ]])

        # ─── Update history ───
        _prev_T_block = T_block
        _prev_T_out = T_out
        _prev_flow = flow
        _prev_heater_duty = heater_duty

        # ─── Predict ───
        X_scaled = scaler.transform(X)
        predicted = model.predict(X_scaled)[0]

        return round(float(predicted), 2)


# ──────────────────────────────────────────────
# Coolant flow controller (HYBRID AI + PHYSICS)
# ──────────────────────────────────────────────
class CoolantController:
    """
    Hybrid controller:
    - Feed-forward (engine load)
    - AI anticipation (ML)
    - Feedback safety (block temperature)
    """

    def __init__(self):
        self.target_temp = config.DEFAULT_TARGET_TEMP
        self.model = PredictiveModel()

    def set_target_temperature(self, temp: float):
        self.target_temp = max(20.0, min(80.0, temp))
        print(f"→ Target temperature set to {self.target_temp:.1f} °C")

    def compute_flow_command(self, telemetry: Dict, predicted_temp: float) -> float:
        # ─── Feed-forward (engine load / throttle) ───
        flow_ff = 0.015 * telemetry["heater_pwm"]

        # ─── AI anticipation ───
        flow_ai = 0.4 * (predicted_temp - self.target_temp)

        # ─── Feedback safety ───
        flow_fb = 0.2 * (telemetry["T_block"] - self.target_temp)

        # ─── Final flow command ───
        flow = config.Q_BASE + flow_ff + flow_ai + flow_fb
        flow = max(config.Q_MIN, min(config.Q_MAX, flow))

        return round(flow, 2)

    def flow_to_pwm(self, flow: float) -> int:
        pwm = int(
            (flow - config.Q_MIN)
            / (config.Q_MAX - config.Q_MIN)
            * 255
        )
        return max(0, min(255, pwm))

    def process_telemetry(self, telemetry: Dict) -> Tuple[float, float, int]:
        predicted_temp = self.model.predict(telemetry)

        commanded_flow = self.compute_flow_command(
            telemetry,
            predicted_temp
        )

        pump_pwm = self.flow_to_pwm(commanded_flow)

        return predicted_temp, commanded_flow, pump_pwm


# ──────────────────────────────────────────────
# Mock telemetry generator (for testing only)
# ──────────────────────────────────────────────
def generate_mock_telemetry(heater_pwm: int, pump_pwm: int) -> Dict:
    global _prev_T_block, _prev_T_out, _prev_flow

    dt = 4.0
    ambient = 25.0

    if _prev_T_block is None:
        _prev_T_block = ambient
        _prev_T_out = ambient
        _prev_flow = config.Q_BASE

    heat_input = heater_pwm / 255.0 * 2.38
    target_flow = pump_pwm / 255.0 * config.Q_MAX
    _prev_flow += 0.4 * (target_flow - _prev_flow)

    _prev_T_block += dt * (
        heat_input
        - 0.25 * _prev_flow
        - 0.02 * (_prev_T_block - ambient)
    )

    _prev_T_out += dt * (
        0.15 * (_prev_T_block - _prev_T_out)
        - 0.25 * _prev_flow
    )

    return {
        "timestamp": time.time(),
        "T_env": ambient,
        "T_block": round(_prev_T_block, 2),
        "T_in": round(_prev_T_out - 1.5, 2),
        "T_out": round(_prev_T_out, 2),
        "flow": round(_prev_flow, 2),
        "heater_pwm": heater_pwm
    }
