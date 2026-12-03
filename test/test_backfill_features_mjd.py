# Claude wrote this for the round-1 prod switch (2026-12-03)
import json
from pathlib import Path

import pytest

from lvra.utils.alert_rows import json_to_feature_rows
from lvra.utils.feature_store import connect
from scripts.backfill_features_mjd import backfill, trigger_mjds
from test.helpers import initialise_features_db

TRIMMED = Path(__file__).resolve().parent / "fixtures" / "parity" / "20260711_084501_trimmed.json"


def entry(object_id, sources):
    return {"diaObjectId": object_id,
            "alert": {"diaSourcesList": [{"diaSourceId": s, "midpointMjdTai": m} for s, m in sources]}}


def write_json(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries))
    return path


def add_rows(con, source_ids):
    with con:
        con.executemany("INSERT INTO features (diaSourceId, diaObjectId, stem) VALUES (?, 1, 's')",
                        [(int(s),) for s in source_ids])


def mjds(con):
    return dict(con.execute("SELECT diaSourceId, midpointmjdtai FROM features"))


@pytest.fixture
def con(tmp_path):
    return connect(initialise_features_db(tmp_path / "features.db"))


@pytest.fixture
def trimmed(tmp_path):
    path = write_json(tmp_path / "JSON" / "2026" / "20260711" / "20260711_084501.json",
                      json.loads(TRIMMED.read_text()))
    return path, json_to_feature_rows(TRIMMED)[0]


def test_trigger_is_latest_source(tmp_path):
    path = write_json(tmp_path / "a.json", [entry(1, [(11, 2.0), (12, 3.0), (10, 1.0)])])
    assert trigger_mjds(path) == [(3.0, 12)]


def test_entry_without_alert_skipped(tmp_path):
    path = write_json(tmp_path / "a.json", [{"diaObjectId": 1}, {"diaObjectId": 2, "alert": None},
                                            entry(3, [(30, 5.0)])])
    assert trigger_mjds(path) == [(5.0, 30)]


def test_backfill_fills_nulls(con, trimmed):
    path, rows = trimmed
    add_rows(con, rows.diaSourceId)
    assert backfill(con, [path]) == (len(rows), 0)
    assert mjds(con) == dict(zip(rows.diaSourceId, rows.midpointmjdtai))


def test_backfill_rerun_is_noop(con, trimmed):
    path, rows = trimmed
    add_rows(con, rows.diaSourceId)
    backfill(con, [path])
    assert backfill(con, [path]) == (0, 0)


def test_duplicate_source_first_file_wins(con, tmp_path):
    a = write_json(tmp_path / "a.json", [entry(1, [(12, 3.0)])])
    b = write_json(tmp_path / "b.json", [entry(1, [(12, 4.0)])])
    add_rows(con, [12])
    backfill(con, sorted([b, a]))
    assert mjds(con) == {12: 3.0}


def test_missing_json_counted_as_null(con, tmp_path):
    path = write_json(tmp_path / "a.json", [entry(1, [(12, 3.0)])])
    add_rows(con, [12, 999])
    assert backfill(con, [path]) == (1, 1)
