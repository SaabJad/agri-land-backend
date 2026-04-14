# """
# Irrigation Prediction Model Training
# =====================================
# Predicts:
#   - Whether irrigation is needed  (binary classification)
#   - Recommended duration in minutes (regression)

# Features:
#   - soil_moisture_pct, days_since_irrigation, temperature_celsius,
#     humidity_pct, precipitation_3d_mm, crop_type, growth_stage, soil_type

# Usage:
#   python ml_models/training/scripts/train_irrigation.py
# """

# import sys
# import os

# # Allow running from any directory
# sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

# import pandas as pd
# import numpy as np
# from sklearn.model_selection import train_test_split
# from sklearn.preprocessing import LabelEncoder, StandardScaler
# from sklearn.metrics import classification_report, mean_absolute_error, accuracy_score
# import xgboost as xgb
# import joblib
# import json
# from datetime import datetime


# class IrrigationModelTrainer:
#     """Train irrigation prediction models (classifier + regressor)."""

#     def __init__(self):
#         self.classifier = None       # binary: needs irrigation?
#         self.regressor  = None       # continuous: duration in minutes
#         self.scaler = None
#         self.label_encoders: dict = {}
#         self.feature_names: list  = []

#     # ─────────────────────────────────────────────────────────────────
#     # Data generation
#     # ─────────────────────────────────────────────────────────────────

#     def create_synthetic_data(self, n_samples: int = 10_000) -> pd.DataFrame:
#         """
#         Generate synthetic training data based on expert farming rules.

#         TODO: Swap this out for real data pulled from:
#           - app.models.management_logs  (user actions / irrigation events)
#           - app.models.plot_states      (live sensor readings)
#           - weather_data table          (NASA POWER historic weather)
#         """
#         print(f"\n📊 Generating {n_samples:,} synthetic samples...")
#         np.random.seed(42)

#         data = {
#             # Soil
#             "soil_moisture_pct":    np.random.uniform(10, 90, n_samples),
#             "days_since_irrigation": np.random.randint(0, 15, n_samples),
#             # Weather
#             "temperature_celsius":  np.random.uniform(15, 40, n_samples),
#             "humidity_pct":         np.random.uniform(20, 95, n_samples),
#             "precipitation_3d_mm":  np.random.exponential(5, n_samples),
#             # Crop
#             "crop_type":   np.random.choice(["tomato", "wheat", "corn", "rice"], n_samples),
#             "growth_stage": np.random.choice(
#                 ["seedling", "vegetative", "flowering", "fruiting"], n_samples
#             ),
#             "soil_type": np.random.choice(["loam", "clay", "sandy", "silt"], n_samples),
#         }

#         df = pd.DataFrame(data)
#         df["needs_irrigation"]       = self._calc_irrigation_need(df)
#         df["irrigation_duration_min"] = self._calc_duration(df)

#         print(f"  ✓ Shape: {df.shape}")
#         print(
#             f"  ✓ Irrigation needed: {df['needs_irrigation'].sum():,} "
#             f"({df['needs_irrigation'].mean() * 100:.1f}%)"
#         )
#         return df

#     def _calc_irrigation_need(self, df: pd.DataFrame) -> np.ndarray:
#         """Expert rule-set → binary label."""
#         needs = np.zeros(len(df), dtype=int)

#         # Critical low moisture
#         needs[df["soil_moisture_pct"] < 20] = 1
#         # Low moisture + hot + dry
#         needs[
#             (df["soil_moisture_pct"] < 35)
#             & (df["temperature_celsius"] > 30)
#             & (df["humidity_pct"] < 40)
#         ] = 1
#         # Extended dry period
#         needs[
#             (df["soil_moisture_pct"] < 40)
#             & (df["days_since_irrigation"] > 7)
#         ] = 1
#         # Overrides: recent rain or saturated soil
#         needs[df["precipitation_3d_mm"] > 20] = 0
#         needs[df["soil_moisture_pct"] > 70]   = 0

#         return needs

#     def _calc_duration(self, df: pd.DataFrame) -> np.ndarray:
#         """Calculate irrigation duration based on moisture deficit."""
#         deficit   = np.maximum(60 - df["soil_moisture_pct"], 0)
#         duration  = deficit * 2.0   # ~2 min per 1 % deficit

#         crop_mult = {"rice": 1.3, "tomato": 1.1, "corn": 0.9, "wheat": 0.8}
#         for crop, mult in crop_mult.items():
#             duration[df["crop_type"] == crop] *= mult

#         soil_mult = {"sandy": 1.2, "clay": 0.8, "loam": 1.0, "silt": 1.1}
#         for soil, mult in soil_mult.items():
#             duration[df["soil_type"] == soil] *= mult

#         return np.clip(duration, 0, 120)

#     # ─────────────────────────────────────────────────────────────────
#     # Feature engineering
#     # ─────────────────────────────────────────────────────────────────

#     def engineer_features(self, df: pd.DataFrame, fit: bool = True) -> np.ndarray:
#         """Encode categoricals, add derived features, scale."""
#         df = df.copy()

#         cat_cols = ["crop_type", "growth_stage", "soil_type"]
#         for col in cat_cols:
#             if fit:
#                 le = LabelEncoder()
#                 df[col] = le.fit_transform(df[col])
#                 self.label_encoders[col] = le
#             else:
#                 df[col] = self.label_encoders[col].transform(df[col])

#         # Derived features
#         df["moisture_temp_interaction"] = df["soil_moisture_pct"] * df["temperature_celsius"]
#         df["moisture_deficit"]          = np.maximum(60 - df["soil_moisture_pct"], 0)
#         df["days_moisture_ratio"]       = df["days_since_irrigation"] / (df["soil_moisture_pct"] + 1)
#         df["is_hot_and_dry"]            = (
#             (df["temperature_celsius"] > 30) & (df["humidity_pct"] < 40)
#         ).astype(int)

#         self.feature_names = [
#             "soil_moisture_pct", "days_since_irrigation", "temperature_celsius",
#             "humidity_pct", "precipitation_3d_mm", "crop_type", "growth_stage",
#             "soil_type", "moisture_temp_interaction", "moisture_deficit",
#             "days_moisture_ratio", "is_hot_and_dry",
#         ]

#         X = df[self.feature_names].values

#         if fit:
#             self.scaler = StandardScaler()
#             X = self.scaler.fit_transform(X)
#         else:
#             X = self.scaler.transform(X)

#         return X

#     # ─────────────────────────────────────────────────────────────────
#     # Training
#     # ─────────────────────────────────────────────────────────────────

#     def train(self, df: pd.DataFrame) -> dict:
#         """Train XGBoost classifier + regressor."""
#         print("\n🔧 Engineering features...")
#         X       = self.engineer_features(df, fit=True)
#         y_class = df["needs_irrigation"].values
#         y_reg   = df["irrigation_duration_min"].values

#         X_train, X_test, yc_train, yc_test, yr_train, yr_test = train_test_split(
#             X, y_class, y_reg, test_size=0.2, random_state=42, stratify=y_class
#         )
#         print(f"  ✓ Train: {len(X_train):,}  |  Test: {len(X_test):,}")

#         # ── Classifier ──────────────────────────────────────────────
#         print("\n🤖 Training XGBoost classifier (needs irrigation?)...")
#         self.classifier = xgb.XGBClassifier(
#             max_depth=5,
#             learning_rate=0.1,
#             n_estimators=100,
#             objective="binary:logistic",
#             eval_metric="logloss",
#             random_state=42,
#             use_label_encoder=False,
#         )
#         self.classifier.fit(
#             X_train, yc_train,
#             eval_set=[(X_test, yc_test)],
#             verbose=False,
#         )

#         y_pred  = self.classifier.predict(X_test)
#         acc     = accuracy_score(yc_test, y_pred)
#         print(f"\n  📈 Classification Accuracy: {acc:.2%}")
#         print(classification_report(yc_test, y_pred, target_names=["No Irrigation", "Needs Irrigation"]))

#         # ── Regressor ───────────────────────────────────────────────
#         print("\n🤖 Training XGBoost regressor (duration in minutes)...")
#         mask_tr = yc_train == 1
#         mask_te = yc_test  == 1

#         self.regressor = xgb.XGBRegressor(
#             max_depth=4,
#             learning_rate=0.1,
#             n_estimators=80,
#             objective="reg:squarederror",
#             random_state=42,
#         )
#         self.regressor.fit(
#             X_train[mask_tr], yr_train[mask_tr],
#             eval_set=[(X_test[mask_te], yr_test[mask_te])],
#             verbose=False,
#         )

#         y_pred_dur = self.regressor.predict(X_test[mask_te])
#         mae        = mean_absolute_error(yr_test[mask_te], y_pred_dur)
#         print(f"  📈 Duration MAE: {mae:.1f} minutes")
#         print(f"  Avg predicted: {y_pred_dur.mean():.1f} min  |  Avg actual: {yr_test[mask_te].mean():.1f} min")

#         # ── Feature importance ───────────────────────────────────────
#         print("\n🔍 Top 5 Important Features (classifier):")
#         importance = self.classifier.feature_importances_
#         for idx in importance.argsort()[-5:][::-1]:
#             print(f"   {self.feature_names[idx]}: {importance[idx]:.3f}")

#         return {"accuracy": acc, "mae": mae, "n_train": len(X_train), "n_test": len(X_test)}

#     # ─────────────────────────────────────────────────────────────────
#     # Persistence
#     # ─────────────────────────────────────────────────────────────────

#     def save_models(self, output_dir: str = "ml_models/saved_models") -> None:
#         """Persist models, scaler, encoders, and metadata to disk."""
#         os.makedirs(output_dir, exist_ok=True)
#         base = os.path.join(output_dir, "irrigation")

#         joblib.dump(self.classifier,    f"{base}_classifier.pkl")
#         joblib.dump(self.regressor,     f"{base}_regressor.pkl")
#         joblib.dump(self.scaler,        f"{base}_scaler.pkl")
#         joblib.dump(self.label_encoders, f"{base}_encoders.pkl")

#         metadata = {
#             "timestamp":           datetime.now().strftime("%Y%m%d_%H%M%S"),
#             "model_type":          "irrigation_prediction",
#             "version":             "1.0.0",
#             "feature_names":       self.feature_names,
#             "categorical_features": list(self.label_encoders.keys()),
#             "valid_crop_types":    ["tomato", "wheat", "corn", "rice"],
#             "valid_growth_stages": ["seedling", "vegetative", "flowering", "fruiting"],
#             "valid_soil_types":    ["loam", "clay", "sandy", "silt"],
#         }

#         with open(f"{base}_metadata.json", "w") as f:
#             json.dump(metadata, f, indent=2)

#         print(f"\n💾 Models saved to '{output_dir}/':")
#         for suffix in ["_classifier.pkl", "_regressor.pkl", "_scaler.pkl",
#                        "_encoders.pkl", "_metadata.json"]:
#             print(f"   ✓ irrigation{suffix}")


# # ─────────────────────────────────────────────────────────────────────────────
# # Entry point
# # ─────────────────────────────────────────────────────────────────────────────

# def main():
#     print("=" * 70)
#     print("🌾  IRRIGATION PREDICTION MODEL — TRAINING PIPELINE")
#     print("=" * 70)

#     trainer = IrrigationModelTrainer()
#     df      = trainer.create_synthetic_data(n_samples=10_000)

#     print("\n📋 Dataset head:")
#     print(df.head(3).to_string())

#     results = trainer.train(df)
#     trainer.save_models()

#     print("\n" + "=" * 70)
#     print("✅  TRAINING COMPLETE")
#     print(f"   Classification Accuracy : {results['accuracy']:.2%}")
#     print(f"   Duration MAE            : {results['mae']:.1f} minutes")
#     print("=" * 70)


# if __name__ == "__main__":
#     main()
