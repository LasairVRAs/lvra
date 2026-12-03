# Claude wrote this for the round-1 prod switch (2026-12-03)
import sqlite3
from pathlib import Path
from unittest.mock import Mock

import joblib
import pytest

from lvra.utils.alert_rows import FEATURE_NAMES, json_to_feature_rows
from lvra.utils.feature_store import connect, insert_features
from lvra.utils.predict import predict_multiclass
from scripts.check_model_parity import check_parity, connect_ro
from test.helpers import fit_tiny_hgb, initialise_features_db

TRIMMED = Path(__file__).resolve().parent / "fixtures" / "parity" / "20260711_084501_trimmed.json"


@pytest.fixture(scope="module")
def rows():
    return json_to_feature_rows(TRIMMED)[0]


@pytest.fixture(scope="module")
def model(rows):
    return fit_tiny_hgb(rows, FEATURE_NAMES)


@pytest.fixture
def features_db(tmp_path, rows):
    path = initialise_features_db(tmp_path / "features.db")
    con = connect(path)
    insert_features(con, rows, "s")
    con.close()
    return path


@pytest.fixture
def config(tmp_path, model):
    joblib.dump(model, tmp_path / "champion.joblib")
    return {"MODELS": {"champion": {"PATH": str(tmp_path / "champion.joblib"), "VERSION": "x"},
                       "challenger": None, "retired": None}}


def expected_from(model, rows, role="champion"):
    scores, _ = predict_multiclass(rows, model, Mock())
    return scores[["diaSourceId", "extragal"]].assign(role=role)


def test_parity_passes_with_true_scores(config, features_db, model, rows):
    out = check_parity(config, features_db, expected_from(model, rows))
    assert len(out) == len(rows)
    assert (out.abs_diff < 1e-12).all()


def test_parity_fails_with_wrong_scores(config, features_db, model, rows):
    expected = expected_from(model, rows)
    out = check_parity(config, features_db, expected.assign(extragal=expected.extragal + 1e-6))
    assert (out.abs_diff >= 1e-12).all()


def test_role_missing_from_config_fails(config, features_db, model, rows):
    out = check_parity(config, features_db, expected_from(model, rows, role="challenger"))
    assert not (out.abs_diff < 1e-12).any()


def test_db_opened_read_only(config, features_db, model, rows):
    check_parity(config, features_db, expected_from(model, rows))
    with pytest.raises(sqlite3.OperationalError):
        connect_ro(features_db).execute("INSERT INTO features (diaSourceId, diaObjectId, stem) VALUES (1, 1, 's')")


def test_null_role_in_config_skipped(config, features_db, model, rows):
    out = check_parity(config, features_db, expected_from(model, rows))
    assert set(out.role) == {"champion"}
