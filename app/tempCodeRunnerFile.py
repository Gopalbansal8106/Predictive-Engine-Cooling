"""
Main Flask application for the predictive cooling system.
Handles HTTP routes, background control loop, and system state management.
"""

import os
import threading
import time
import json
import serial

from flask import Flask, render_template, request, jsonify

import config
import database
from control_logic import CoolantController


# ═══════════════════════════════════════════════════════
# Debug info
# ═══════════════════════════════════════════════════════
print(">>> CWD =", os.getcwd())
print(">>> FILE =", __file__)


# ═══════════════════════════════════════════════════════
# Arduino Serial Configuration
# ═══════════════════════════════════════════════════════
SERIAL_PORT = "COM14"            # 🔴 CHANGE THIS
BAUD_RATE = 9600

ser = serial.Serial(
    port=SERIAL_PORT,
    baudrate=BAUD_RATE,
    timeout=1
)

time.sleep(2)  # Allow Arduino reset
print("✓ Connected to Arduino on", SERIAL_PORT)


# ═══════════════════════════════════════════════════════
# Helper: Coolant temperature estimation
# ═══════════════════════════════════════════════════════
def estimate_coolant_temps(T_block, T_env, flow):
    """
    Physically consistent estimation of coolant inlet & outlet temperatures.
    """

    block_coupling = 0.12       # Block → coolant coupling
    radiator_factor = 0.35     # Cooling effectiveness

    # Outlet tracks block temperature
    T_out = T_env + block_coupling * (T_block - T_env)

    # Radiator temperature drop (depends on flow)
    delta_T = radiator_factor / max(flow, 0.5)

    T_in = T_out - delta_T

    return round(T_in, 2), round(T_out, 2)


# ═══════════════════════════════════════════════════════
# Read telemetry from Arduino
# ═══════════════════════════════════════════════════════
def read_arduino_telemetry(system_state):
    line = ser.readline().decode("utf-8").strip()
    if not line:
        raise RuntimeError("No data from Arduino")

    data = json.loads(line)

    T_block = float(data["T_block"])
    T_env   = float(data["T_env"])
    flow    = float(data["flow"])

    T_in, T_out = estimate_coolant_temps(T_block, T_env, flow)

    return {
        "timestamp": time.time(),
        "T_env": T_env,
        "T_block": T_block,
        "T_in": T_in,
        "T_out": T_out,
        "flow": flow,
        "heater_pwm": system_state["heater_pwm"]
    }


# ═══════════════════════════════════════════════════════
# Flask App Initialization
# ═══════════════════════════════════════════════════════
app = Flask(__name__)

state_lock = threading.Lock()
system_state = {
    "heater_pwm": config.DEFAULT_HEATER_PWM,
    "pump_pwm": config.DEFAULT_PUMP_PWM,
    "target_temp": config.DEFAULT_TARGET_TEMP,
    "running": True
}

controller = CoolantController()


# ═══════════════════════════════════════════════════════
# Background Control Loop
# ═══════════════════════════════════════════════════════
def control_loop():
    print("✓ Control loop started")

    while system_state["running"]:
        try:
            with state_lock:
                heater_pwm = system_state["heater_pwm"]
                current_pump_pwm = system_state["pump_pwm"]
            ser.write(f"PWM_HEATER:{heater_pwm}\n".encode())


            # ── Read REAL telemetry from Arduino ──
            telemetry = read_arduino_telemetry(system_state)

            # ── AI prediction & control ──
            predicted_temp, commanded_flow, new_pump_pwm = (
                controller.process_telemetry(telemetry)
            )

            # ── Update system state ──
            with state_lock:
                system_state["pump_pwm"] = new_pump_pwm

            # ── Send PWM command back to Arduino ──
            ser.write(f"PWM_PUMP:{new_pump_pwm}\n".encode())

            # ── Store telemetry ──
            telemetry["predicted_T_out"] = predicted_temp
            telemetry["pump_pwm"] = new_pump_pwm
            telemetry["flow"] = commanded_flow

            database.insert_telemetry(telemetry)

            print(
                f"[{time.strftime('%H:%M:%S')}] "
                f"T_block={telemetry['T_block']:.1f}°C | "
                f"T_out={telemetry['T_out']:.1f}°C | "
                f"Pred={predicted_temp:.1f}°C | "
                f"Flow={commanded_flow:.2f} L/min | "
                f"PWM={new_pump_pwm}"
            )

        except Exception as e:
            print("✗ Control loop error:", e)

        time.sleep(config.CONTROL_INTERVAL)

    print("✓ Control loop stopped")


# ═══════════════════════════════════════════════════════
# Flask Routes
# ═══════════════════════════════════════════════════════
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/set_heater", methods=["POST"])
def set_heater():
    data = request.get_json()
    pwm = int(data.get("pwm", 0))
    pwm = max(0, min(255, pwm))

    with state_lock:
        system_state["heater_pwm"] = pwm

    return jsonify({"success": True, "heater_pwm": pwm})


@app.route("/set_target", methods=["POST"])
def set_target():
    data = request.get_json()
    temp = float(data.get("temp", config.DEFAULT_TARGET_TEMP))

    controller.set_target_temperature(temp)

    with state_lock:
        system_state["target_temp"] = controller.target_temp

    return jsonify({"success": True, "target_temp": controller.target_temp})


@app.route("/latest")
def latest():
    latest = database.get_latest_telemetry()
    if not latest:
        return jsonify({"success": False})

    with state_lock:
        latest["heater_pwm"] = system_state["heater_pwm"]
        latest["target_temp"] = system_state["target_temp"]

    return jsonify({"success": True, "data": latest})


@app.route("/history")
def history():
    limit = int(request.args.get("limit", 100))
    data = database.get_recent_history(limit)
    return jsonify({"success": True, "data": data})


# ═══════════════════════════════════════════════════════
# Entry Point
# ═══════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 60)
    print("PREDICTIVE ENGINE COOLING SYSTEM")
    print("=" * 60)

    database.init_database()

    control_thread = threading.Thread(target=control_loop, daemon=True)
    control_thread.start()

    print("✓ Flask server running")
    print("→ http://localhost:5000")
    print("=" * 60)

    try:
        app.run(debug=True, use_reloader=False, host="0.0.0.0", port=5000)
    except KeyboardInterrupt:
        print("\n✓ Shutting down...")
        system_state["running"] = False
        control_thread.join(timeout=5)
