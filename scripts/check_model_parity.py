# Claude wrote this for the round-1 prod switch (2026-12-03)
import argparse
import logging
import sqlite3
import sys
from pathlib import Path

import joblib
import pandas as pd

from lvra.utils.misc import check_pckg_versions, read_lvra_config
from lvra.utils.predict import predict_multiclass

logger = logging.getLogger(__name__)


def connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def check_parity(config: dict, features_db: Path, expected: pd.DataFrame) -> pd.DataFrame:
    ids = [int(i) for i in expected.diaSourceId.unique()]
    con = connect_ro(features_db)
    features = pd.read_sql_query(f"SELECT * FROM features WHERE diaSourceId IN ({', '.join('?' * len(ids))})",
                                 con, params=ids)
    con.close()

    got = []
    for role, slot in config["MODELS"].items():
        if slot is None:
            continue
        scores, _ = predict_multiclass(features, joblib.load(slot["PATH"]), logger)
        got.append(scores[["diaSourceId", "extragal"]].rename(columns={"extragal": "got"}).assign(role=role))

    out = expected.rename(columns={"extragal": "expected"}).merge(pd.concat(got), on=["diaSourceId", "role"], how="left")
    out["abs_diff"] = (out.expected - out.got).abs()
    return out


def main():
    parser = argparse.ArgumentParser(
        description="Score the sources in expected_csv with every model in lvra_config and compare the "
                    "extragal scores to the expected ones. Opens features_db read-only. "
                    "Exit 0 if every |expected - got| < 1e-12, otherwise 1.")
    parser.add_argument("lvra_config", type=Path,
                        help="lvra config YAML whose MODELS paths are checked, e.g. data/lvra_config.yaml")
    parser.add_argument("features_db", type=Path, help="features.db holding the sources' feature rows")
    parser.add_argument("expected_csv", type=Path,
                        help="CSV with columns diaSourceId, role (champion|challenger|retired), extragal")
    args = parser.parse_args()

    check_pckg_versions()
    config, status_code = read_lvra_config(args.lvra_config, logger)
    if status_code != 0:
        sys.exit(f"could not read {args.lvra_config}")

    out = check_parity(config, args.features_db, pd.read_csv(args.expected_csv))
    print(out.to_string(index=False))
    sys.exit(0 if (out.abs_diff < 1e-12).all() else 1)


if __name__ == "__main__":
    main()
