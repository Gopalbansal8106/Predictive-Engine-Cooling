import pandas as pd
import joblib
import matplotlib.pyplot as plt
from sklearn.metrics import mean_absolute_error, mean_squared_error
import numpy as np

# --------------------
# Paths
# --------------------
TEST_PATH = "data/cycle2_raw_test_v2.csv"
MODEL_PATH = "model/ridge_model.pkl"
SCALER_PATH = "model/scaler.pkl"

# --------------------
# Load test data
# --------------------
df = pd.read_csv(TEST_PATH)

features = [
    "T_env_C",
    "heater_duty_pct",
    "coolant_flow_Lmin",
    "T_block_C",
    "T_out_C",
    "T_in_C",
    "T_block_prev_C",
    "T_out_prev_C",
    "Q_prev_Lmin",
    "D_prev_pct"
]

target = "T_out_future_C"

X_test = df[features]
y_true = df[target]

# --------------------
# Load model & scaler
# --------------------
model = joblib.load(MODEL_PATH)
scaler = joblib.load(SCALER_PATH)

X_test_scaled = scaler.transform(X_test)

# --------------------
# Predict
# --------------------
y_pred = model.predict(X_test_scaled)

# --------------------
# Metrics
# --------------------
mae = mean_absolute_error(y_true, y_pred)
rmse = np.sqrt(mean_squared_error(y_true, y_pred))

print(f"MAE  : {mae:.2f} °C")
print(f"RMSE : {rmse:.2f} °C")

# --------------------
# Plot
# --------------------
plt.figure(figsize=(12,5))
plt.plot(df["time_s"], y_true, label="Actual Future Temp", linewidth=2)
plt.plot(df["time_s"], y_pred, label="Predicted Future Temp", linestyle="--")
plt.xlabel("Time (s)")
plt.ylabel("Coolant Outlet Temperature (°C)")
plt.title("Predictive Model – Unseen Cycle")
plt.legend()
plt.grid()
plt.show()
