"""Tests for the ML regression tool (Developer 1, Workstream A).

Run with:  python -m pytest tests/test_ml_tool.py -v
"""

import os
import sys

import pytest

# Ensure the repo root is importable
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from tools.ml_tool import (  # noqa: E402
    DATA_PATH,
    FEATURES,
    GRADE_SCALE_MAX,
    GRADE_SCALE_MIN,
    MODEL_PATH,
    predict_performance,
    train_model,
)


@pytest.fixture(scope="module", autouse=True)
def trained_model():
    """Train the model once before running tests (if data exists)."""
    if os.path.exists(DATA_PATH):
        train_model()
    yield


def test_train_model_creates_artifact():
    """Training must produce the joblib artifact."""
    assert MODEL_PATH.exists(), "model.joblib was not created by train_model()"


def test_predict_performance_valid_input():
    """A valid feature set returns a numeric prediction within the grade scale."""
    sample = {
        "Hours Studied": 8,
        "Previous Scores": 85,
        "Extracurricular Activities": "Yes",
        "Sleep Hours": 7,
        "Sample Question Papers Practiced": 4,
    }
    result = predict_performance(sample)
    assert result["predicted_grade"] is not None
    assert GRADE_SCALE_MIN <= result["predicted_grade"] <= GRADE_SCALE_MAX
    assert result["model_name"] == "RandomForestRegressor"
    assert isinstance(result["warnings"], list)


def test_predict_performance_missing_feature():
    """Missing a required feature returns an error warning and no grade."""
    incomplete = {
        "Hours Studied": 8,
        "Previous Scores": 85,
        # missing the rest
    }
    result = predict_performance(incomplete)
    assert result["predicted_grade"] is None
    assert any("Missing required features" in w for w in result["warnings"])


def test_predict_performance_extra_feature_ignored():
    """Extra features should be ignored with a warning, not crash."""
    sample = {
        "Hours Studied": 8,
        "Previous Scores": 85,
        "Extracurricular Activities": "Yes",
        "Sleep Hours": 7,
        "Sample Question Papers Practiced": 4,
        "Unrelated Field": "should be ignored",
    }
    result = predict_performance(sample)
    assert result["predicted_grade"] is not None
    assert any("extra features" in w.lower() for w in result["warnings"])


def test_predict_performance_out_of_range_warns():
    """Out-of-range numeric values should warn but still predict."""
    sample = {
        "Hours Studied": 100,  # outside [0, 24]
        "Previous Scores": 85,
        "Extracurricular Activities": "Yes",
        "Sleep Hours": 7,
        "Sample Question Papers Practiced": 4,
    }
    result = predict_performance(sample)
    assert result["predicted_grade"] is not None
    assert any("outside" in w for w in result["warnings"])


def test_predict_performance_wrong_type_errors():
    """Incorrectly typed input should return an error warning and no grade."""
    sample = {
        "Hours Studied": "eight",  # should be numeric
        "Previous Scores": 85,
        "Extracurricular Activities": "Yes",
        "Sleep Hours": 7,
        "Sample Question Papers Practiced": 4,
    }
    result = predict_performance(sample)
    assert result["predicted_grade"] is None
    assert any("Validation error" in w for w in result["warnings"])


def test_model_metadata_has_expected_keys():
    """Saved metadata should describe the model, features, and metrics."""
    import json

    metadata_path = os.path.join(ROOT_DIR, "artifacts", "model_metadata.json")
    assert os.path.exists(metadata_path)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    assert metadata["target"] == "Performance Index"
    assert set(metadata["features"]) == set(FEATURES)
    assert "random_forest" in metadata["metrics"]
    assert "baseline" in metadata["metrics"]
