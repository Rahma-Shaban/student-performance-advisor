"""
Student Performance Advisor — ML regression tool
Predicts a student's expected final course grade (Performance Index, 0–100 scale)
from information available *before* the final assessment.

Public function:
    predict_performance(student_features: dict) -> dict

Run standalone training:
    python tools/ml_tool.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

try:
    # scikit-learn >= 1.6
    from sklearn.metrics import root_mean_squared_error as _rmse_func

    def _rmse(y_true, y_pred):
        return float(_rmse_func(y_true, y_pred))

except ImportError:  # pragma: no cover - older sklearn fallback
    def _rmse(y_true, y_pred):
        return float(mean_squared_error(y_true, y_pred, squared=False))
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT_DIR / "data" / "Student_Performance.csv"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"

# ---------------------------------------------------------------------------
# Schema (from data/Student_Performance.csv)
# ---------------------------------------------------------------------------
TARGET = "Performance Index"
FEATURES = [
    "Hours Studied",
    "Previous Scores",
    "Extracurricular Activities",
    "Sleep Hours",
    "Sample Question Papers Practiced",
]
NUMERIC_FEATURES = [
    "Hours Studied",
    "Previous Scores",
    "Sleep Hours",
    "Sample Question Papers Practiced",
]
CATEGORICAL_FEATURES = ["Extracurricular Activities"]

GRADE_SCALE_MIN = 0.0
GRADE_SCALE_MAX = 100.0

# Allowed ranges (reasonable domain bounds for this dataset)
FEATURE_RANGES = {
    "Hours Studied": (0, 24),            # hours per week
    "Previous Scores": (0, 100),         # score out of 100
    "Sleep Hours": (0, 24),              # hours per day
    "Sample Question Papers Practiced": (0, 20),
}

EXPECTED_TYPES = {
    "Hours Studied": (int, float),
    "Previous Scores": (int, float),
    "Extracurricular Activities": str,
    "Sleep Hours": (int, float),
    "Sample Question Papers Practiced": (int, float),
}

ALLOWED_CATEGORICAL = {
    "Extracurricular Activities": {"Yes", "No"},
}


def _build_preprocessor() -> ColumnTransformer:
    """Build the preprocessing pipeline: scale numerics, one-hot encode categoricals."""
    numeric_transformer = Pipeline(steps=[("scaler", StandardScaler())])
    categorical_transformer = Pipeline(
        steps=[("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]
    )
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ]
    )
    return preprocessor


def train_model(
    data_path: str | Path = DATA_PATH, model_path: str | Path = MODEL_PATH
) -> dict:
    """Train the regression pipeline and save it with joblib.

    Returns a metadata dictionary with training metrics.
    """
    data_path = Path(data_path)
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Load and clean data
    df = pd.read_csv(data_path)
    df = df.dropna(subset=[TARGET] + FEATURES)
    for col in NUMERIC_FEATURES:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=NUMERIC_FEATURES)

    # 2. Split BEFORE any evaluation (no leakage)
    X = df[FEATURES]
    y = df[TARGET].astype(float)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    preprocessor = _build_preprocessor()

    # 3a. Baseline: Linear Regression
    baseline = Pipeline(
        steps=[("preprocessor", preprocessor), ("regressor", LinearRegression())]
    )
    baseline.fit(X_train, y_train)
    baseline_pred = baseline.predict(X_test)
    baseline_mae = mean_absolute_error(y_test, baseline_pred)
    baseline_rmse = _rmse(y_test, baseline_pred)
    baseline_r2 = r2_score(y_test, baseline_pred)

    # 3b. Main model: Random Forest Regressor
    model = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "regressor",
                RandomForestRegressor(
                    n_estimators=200,
                    max_depth=None,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    rmse = _rmse(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)

    # 4. Save the complete preprocessing + model pipeline
    joblib.dump(model, model_path)

    metadata = {
        "target": TARGET,
        "features": FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "grade_scale_min": GRADE_SCALE_MIN,
        "grade_scale_max": GRADE_SCALE_MAX,
        "model_name": "RandomForestRegressor",
        "baseline_model": "LinearRegression",
        "metrics": {
            "baseline": {
                "mae": float(baseline_mae),
                "rmse": float(baseline_rmse),
                "r2": float(baseline_r2),
            },
            "random_forest": {"mae": float(mae), "rmse": float(rmse), "r2": float(r2)},
        },
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def _load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Trained model not found at {MODEL_PATH}. "
            f"Run `python tools/ml_tool.py` to train it first."
        )
    return joblib.load(MODEL_PATH)


def _validate_input(student_features: dict) -> list[str]:
    """Validate input features. Returns a list of warning messages."""
    warnings: list[str] = []

    if not isinstance(student_features, dict):
        raise TypeError("student_features must be a dict")

    # Missing features
    missing = [f for f in FEATURES if f not in student_features]
    if missing:
        raise ValueError(f"Missing required features: {missing}")

    # Extra features
    extra = [k for k in student_features if k not in FEATURES]
    if extra:
        warnings.append(f"Ignoring unexpected extra features: {extra}")

    # Type and range checks
    for feat in FEATURES:
        value = student_features[feat]
        expected = EXPECTED_TYPES[feat]
        if not isinstance(value, expected):
            raise TypeError(
                f"Feature '{feat}' must be {expected}, "
                f"got {type(value).__name__} ({value!r})"
            )
        if feat in FEATURE_RANGES and isinstance(value, (int, float)):
            low, high = FEATURE_RANGES[feat]
            if not (low <= value <= high):
                warnings.append(
                    f"Feature '{feat}' value {value} is outside "
                    f"expected range [{low}, {high}]"
                )
        if feat in ALLOWED_CATEGORICAL and isinstance(value, str):
            if value not in ALLOWED_CATEGORICAL[feat]:
                warnings.append(
                    f"Feature '{feat}' value '{value}' is not one of "
                    f"{sorted(ALLOWED_CATEGORICAL[feat])}"
                )

    return warnings


def predict_performance(student_features: dict) -> dict:
    """Return a numerical grade prediction and useful validation metadata.

    Response shape:
    {
        "predicted_grade": float | None,
        "grade_scale_min": float,
        "grade_scale_max": float,
        "model_name": str,
        "warnings": list[str],
    }
    """
    warnings: list[str] = []

    # 1. Validate input
    try:
        warnings.extend(_validate_input(student_features))
    except (TypeError, ValueError) as exc:
        return {
            "predicted_grade": None,
            "grade_scale_min": GRADE_SCALE_MIN,
            "grade_scale_max": GRADE_SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [f"Validation error: {exc}"],
        }

    # 2. Build feature frame using only expected features (ignore extras)
    features = {feat: student_features[feat] for feat in FEATURES}
    X = pd.DataFrame([features])

    # 3. Load saved pipeline
    try:
        model = _load_model()
    except FileNotFoundError as exc:
        return {
            "predicted_grade": None,
            "grade_scale_min": GRADE_SCALE_MIN,
            "grade_scale_max": GRADE_SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [str(exc)],
        }

    # 4. Predict
    try:
        prediction = float(model.predict(X)[0])
    except Exception as exc:  # noqa: BLE001
        return {
            "predicted_grade": None,
            "grade_scale_min": GRADE_SCALE_MIN,
            "grade_scale_max": GRADE_SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [f"Prediction error: {exc}"],
        }

    # Clamp to grade scale (estimate only — not a guaranteed grade)
    prediction = max(GRADE_SCALE_MIN, min(GRADE_SCALE_MAX, prediction))

    return {
        "predicted_grade": round(prediction, 2),
        "grade_scale_min": GRADE_SCALE_MIN,
        "grade_scale_max": GRADE_SCALE_MAX,
        "model_name": "RandomForestRegressor",
        "warnings": warnings,
    }


if __name__ == "__main__":
    metadata = train_model()
    print("ML model training complete.")
    print(json.dumps(metadata, indent=2))
