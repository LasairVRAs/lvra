"""
Claude wrote this for LVRA v2 (2026-10-21)
H: that seems excessive but whatever
"""

import re
import sqlite3
from pathlib import Path
from test.helpers import FEATURES_SCHEMA_PATH, initialise_features_db

import pytest

from test.helpers import initialise_log_db

REPO_ROOT = Path(__file__).resolve().parent.parent
MIGRATION = REPO_ROOT / "data" / "migrations" / "2026-10-20_add_lvra_columns.sql"
TABLES = ("feature_making", "predict", "annotating")
OLD_SCHEMA = "\n".join(
    f"CREATE TABLE {t} (stem TEXT PRIMARY KEY, timestamp TEXT NOT NULL DEFAULT current_timestamp, r0b INTEGER);"
    for t in TABLES
)


@pytest.fixture
def old_db(tmp_path):
    con = sqlite3.connect(tmp_path / "old_log.db")
    con.executescript(OLD_SCHEMA)
    for t in TABLES:
        con.execute(f"INSERT INTO {t} (stem, r0b) VALUES ('20260101_000000', 1)")
    con.commit()
    return con


def migrate(con):
    con.executescript(MIGRATION.read_text())


def columns(con, table):
    return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def test_migration_old_stems_null_new_stems_zero(old_db):
    migrate(old_db)
    for t in TABLES:
        old_db.execute(f"INSERT INTO {t} (stem, r0b) VALUES ('20261101_000000', 0)")
    for t in TABLES:
        rows = dict(old_db.execute(f"SELECT stem, lvra FROM {t}").fetchall())
        assert rows == {"20260101_000000": None, "20261101_000000": 0}


def test_migration_keeps_r0b_values(old_db):
    migrate(old_db)
    for t in TABLES:
        assert old_db.execute(f"SELECT r0b FROM {t}").fetchall() == [(1,)]


def test_migrated_schema_matches_fresh_schema_columns(old_db, tmp_path):
    migrate(old_db)
    fresh = sqlite3.connect(initialise_log_db(tmp_path / "fresh_log.db"))
    for t in TABLES:
        assert columns(old_db, t) == columns(fresh, t)


def test_second_run_fails_and_keeps_progress(old_db):
    migrate(old_db)
    old_db.execute("UPDATE feature_making SET lvra = 1")
    old_db.commit()
    with pytest.raises(sqlite3.OperationalError):
        migrate(old_db)
    old_db.rollback()
    assert old_db.execute("SELECT lvra FROM feature_making").fetchall() == [(1,)]



MJD_MIGRATION = REPO_ROOT / "data" / "migrations" / "2026-12-03_add_features_mjd.sql"
# Claude wrote this for issue #104 (2026-12-03)
TEMPLATE_MIGRATION = REPO_ROOT / "data" / "migrations" / "2026-12-03_add_template_columns.sql"
TEMPLATE_COLS = ("exposuretime", "pixelflags_spike", "templateinstrument", "templateversion",
                 "mixedinstruments", "templatemjdmin", "templatemjdmean", "templatemjdmax")


def features_schema_without(*cols):
    text = FEATURES_SCHEMA_PATH.read_text()
    for c in cols:
        text = re.sub(rf",\n    {c} \w+", "", text)
    return text


def test_features_mjd_migration_matches_fresh_schema(tmp_path):
    fresh = sqlite3.connect(initialise_features_db(tmp_path / "fresh.db"))
    old = sqlite3.connect(tmp_path / "old.db")
    old.executescript(features_schema_without("midpointmjdtai", *TEMPLATE_COLS))
    old.execute("INSERT INTO features (diaSourceId, diaObjectId, stem) VALUES (1, 2, 's')")
    old.commit()
    assert "midpointmjdtai" not in columns(old, "features")
    old.executescript(MJD_MIGRATION.read_text())
    old.executescript(TEMPLATE_MIGRATION.read_text())
    assert columns(old, "features") == columns(fresh, "features")
    assert old.execute("SELECT midpointmjdtai FROM features").fetchall() == [(None,)]


# Claude wrote this for issue #104 (2026-12-03)
def test_template_migration_matches_fresh_schema(tmp_path):
    fresh = sqlite3.connect(initialise_features_db(tmp_path / "fresh.db"))
    old = sqlite3.connect(tmp_path / "old.db")
    old.executescript(features_schema_without(*TEMPLATE_COLS))
    old.execute("INSERT INTO features (diaSourceId, diaObjectId, stem) VALUES (1, 2, 's')")
    old.commit()
    assert not set(TEMPLATE_COLS) & set(columns(old, "features"))
    old.executescript(TEMPLATE_MIGRATION.read_text())
    assert columns(old, "features") == columns(fresh, "features")
    assert old.execute(f"SELECT {', '.join(TEMPLATE_COLS)} FROM features").fetchall() == [(None,) * 8]
