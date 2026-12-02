"""
Student Performance Advisor — ML regression tool (Developer 1, Workstream A).

Predicts Performance Index (0–100) from features available before the final
assessment. Follows DEVELOPER_1_ML_RAG_GUI.md section 3.

Public function:
    predict_performance(student_features: dict) -> dict

Standalone training:
    python tools/ml_tool.py
"""

from pathlib import Path
import joblib
import json

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# ------------------------------------------------------------------ paths
ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT_DIR / "data" / "Student_Performance.csv"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"

# ------------------------------------------------------------------ schema
TARGET = "Performance Index"
FEATURES = [
    "Hours Studied",
    "Previous Scores",
    "Extracurricular Activities",
    "Sleep Hours",
    "Sample Question Papers Practiced",
]
NUMERIC = ["Hours Studied", "Previous Scores", "Sleep Hours", "Sample Question Papers Practiced"]
CATEGORICAL = ["Extracurricular Activities"]
SCALE_MIN, SCALE_MAX = 0.0, 100.0

RANGES = {
    "Hours Studied": (0, 24),
    "Previous Scores": (0, 100),
    "Sleep Hours": (0, 24),
    "Sample Question Papers Practiced": (0, 20),
}
TYPES = {
    "Hours Studied": (int, float),
    "Previous Scores": (int, float),
    "Extracurricular Activities": str,
    "Sleep Hours": (int, float),
    "Sample Question Papers Practiced": (int, float),
}
CATEGORIES = {"Extracurricular Activities": {"Yes", "No"}}


def build_preprocessor():
    return ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])


def train_model(data_path=DATA_PATH, model_path=MODEL_PATH):
    """Train and save the pipeline. Returns metadata with metrics."""
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_path).dropna(subset=[TARGET] + FEATURES)
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=NUMERIC)

    X = df[FEATURES]
    y = df[TARGET].astype(float)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42)

    # baseline: linear regression
    prep = build_preprocessor()
    base = Pipeline([("prep", prep), ("reg", LinearRegression())]).fit(Xtr, ytr)
    bp = base.predict(Xte)
    base_metrics = {
        "mae": float(mean_absolute_error(yte, bp)),
        "rmse": float(mean_squared_error(yte, bp) ** 0.5),
        "r2": float(r2_score(yte, bp)),
    }

    # final: random forest
    model = Pipeline([("prep", build_preprocessor()),
                      ("reg", RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1))]).fit(Xtr, ytr)
    yp = model.predict(Xte)
    metrics = {
        "mae": float(mean_absolute_error(yte, yp)),
        "rmse": float(mean_squared_error(yte, yp) ** 0.5),
        "r2": float(r2_score(yte, yp)),
    }

    joblib.dump(model, model_path)

    meta = {
        "target": TARGET,
        "features": FEATURES,
        "numeric_features": NUMERIC,
        "categorical_features": CATEGORICAL,
        "grade_scale_min": SCALE_MIN,
        "grade_scale_max": SCALE_MAX,
        "model_name": "RandomForestRegressor",
        "baseline_model": "LinearRegression",
        "metrics": {"baseline": base_metrics, "random_forest": metrics},
        "n_train": int(len(Xtr)),
        "n_test": int(len(Xte)),
    }
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return meta


def _validate(f):
    """Return warnings; raise on missing / wrong-type features."""
    warns = []
    if not isinstance(f, dict):
        raise TypeError("student_features must be a dict")

    missing = [c for c in FEATURES if c not in f]
    if missing:
        raise ValueError(f"Missing features: {missing}")

    extra = [k for k in f if k not in FEATURES]
    if extra:
        warns.append(f"Ignoring extra features: {extra}")

    for c in FEATURES:
        v = f[c]
        if not isinstance(v, TYPES[c]):
            raise TypeError(f"{c} must be {TYPES[c]}, got {type(v).__name__}")
        if c in RANGES and isinstance(v, (int, float)):
            lo, hi = RANGES[c]
            if not (lo <= v <= hi):
                warns.append(f"{c}={v} outside range [{lo}, {hi}]")
        if c in CATEGORIES and isinstance(v, str) and v not in CATEGORIES[c]:
            warns.append(f"{c}='{v}' not in {sorted(CATEGORIES[c])}")
    return warns


def predict_performance(student_features: dict) -> dict:
    """Return a numerical grade prediction plus validation metadata."""
    warns = []
    try:
        warns.extend(_validate(student_features))
    except (TypeError, ValueError) as e:
        return {
            "predicted_grade": None,
            "grade_scale_min": SCALE_MIN,
            "grade_scale_max": SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [f"Validation error: {e}"],
        }

    X = pd.DataFrame([{c: student_features[c] for c in FEATURES}])

    try:
        model = joblib.load(MODEL_PATH)
    except FileNotFoundError as e:
        return {
            "predicted_grade": None,
            "grade_scale_min": SCALE_MIN,
            "grade_scale_max": SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [f"Model not found: {e}. Run `python tools/ml_tool.py` to train."],
        }

    try:
        grade = float(model.predict(X)[0])
    except Exception as e:
        return {
            "predicted_grade": None,
            "grade_scale_min": SCALE_MIN,
            "grade_scale_max": SCALE_MAX,
            "model_name": "RandomForestRegressor",
            "warnings": [f"Prediction error: {e}"],
        }

    grade = max(SCALE_MIN, min(SCALE_MAX, grade))
    return {
        "predicted_grade": round(grade, 2),
        "grade_scale_min": SCALE_MIN,
        "grade_scale_max": SCALE_MAX,
        "model_name": "RandomForestRegressor",
        "warnings": warns,
    }


if __name__ == "__main__":
    print(json.dumps(train_model(), indent=2))
