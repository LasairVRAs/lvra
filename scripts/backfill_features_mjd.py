# Claude wrote this for the round-1 prod switch (2026-12-03)
# H Review DONE - this is a one off script to backfill the midpointmjd in the features.db

import argparse
import json
from pathlib import Path

from lvra.utils.feature_store import connect


def trigger_mjds(json_path: Path) -> list[tuple[float, int]]:
    with open(json_path) as f:
        entries = json.load(f)
    out = []
    for entry in entries:
        if entry.get("alert") is None:
            continue
        trigger = max(entry["alert"]["diaSourcesList"], key=lambda s: s["midpointMjdTai"])
        out.append((trigger["midpointMjdTai"], trigger["diaSourceId"]))
    return out


def backfill(con, json_paths: list[Path]) -> tuple[int, int]:
    sql = "UPDATE features SET midpointmjdtai = ? WHERE diaSourceId = ? AND midpointmjdtai IS NULL"
    before = con.total_changes
    with con:
        for path in json_paths:
            con.executemany(sql, trigger_mjds(path))
    still_null = con.execute("SELECT COUNT(*) FROM features WHERE midpointmjdtai IS NULL").fetchone()[0]
    return con.total_changes - before, still_null


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("features_db", type=Path)
    parser.add_argument("json_root", type=Path)
    parser.add_argument("from_night", help="YYYYMMDD")
    args = parser.parse_args()

    paths = sorted(p for p in args.json_root.glob("*/*/*.json") if p.parent.name >= args.from_night)
    updated, still_null = backfill(connect(args.features_db), paths)
    print(f"{len(paths)} files | rows_updated={updated} | rows_still_null={still_null}")


if __name__ == "__main__":
    main()
