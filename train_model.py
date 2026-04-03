import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from sklearn.linear_model import Ridge
import joblib
import os

# --------------------
# Paths
# --------------------
TRAIN_PATH = "data/cycle1_raw_train_v2.csv"
MODEL_DIR = "model"

os.makedirs(MODEL_DIR, exist_ok=True)

# --------------------
# Load training data
# --------------------
df = pd.read_csv(TRAIN_PATH)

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

X = df[features]
y = df[target]

# --------------------
# Normalize inputs
# --------------------
scaler = MinMaxScaler()
X_scaled = scaler.fit_transform(X)

# --------------------
# Train Ridge model
# --------------------
model = Ridge(alpha=1.0)
model.fit(X_scaled, y)

# --------------------
# Save model and scaler
# --------------------
joblib.dump(model, f"{MODEL_DIR}/ridge_model.pkl")
joblib.dump(scaler, f"{MODEL_DIR}/scaler.pkl")

print("✅ Model training complete")
print("📦 Model saved to model/ridge_model.pkl")
print("📦 Scaler saved to model/scaler.pkl")
