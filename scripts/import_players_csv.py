import argparse
import csv
import datetime as dt
import sqlite3
import os
import sys

from datetime import timezone
from pathlib import Path
from typing import Dict, Any

# Ensure project root is on sys.path when running as a script (e.g., "python scripts\\import_players_csv.py")
CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.db import connect, upsert_player


COLUMNS = {
    "url",
    "name",
    "full_name",
    "date_of_birth",
    "age",
    "place_of_birth",
    "country_of_birth",
    "positions",
    "current_club",
    "national_team",
    "club_appearances",
    "club_goals",
}


def coerce(row: Dict[str, str]) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    for k, v in row.items():
        if k not in COLUMNS:
            continue
        vv = (v or "").strip()
        if vv == "":
            data[k] = None
            continue
        if k in {"age", "club_appearances", "club_goals"}:
            try:
                data[k] = int(vv)
            except ValueError:
                data[k] = None
        elif k == "date_of_birth":
            # accept YYYY-MM-DD only
            try:
                dt.date.fromisoformat(vv)
                data[k] = vv
            except Exception:
                data[k] = None
        else:
            data[k] = vv
    return data


def import_players_csv(csv_path: str, db_path: str) -> int:
    con: sqlite3.Connection = connect(db_path)
    try:
        # Resolve CSV path: accept both "playersData.csv" and "data\\playersData.csv"
        p = Path(csv_path)
        if not p.exists():
            candidate = Path("data") / csv_path
            if candidate.exists():
                p = candidate
        # Open with BOM-tolerant encoding and sniff delimiter
        with open(p, "r", encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            except csv.Error:
                class _Simple(csv.Dialect):
                    delimiter = ","
                    quotechar = '"'
                    escapechar = None
                    doublequote = True
                    skipinitialspace = True
                    lineterminator = "\n"
                    quoting = csv.QUOTE_MINIMAL
                dialect = _Simple()
            reader = csv.DictReader(f, dialect=dialect)
            count = 0
            for row in reader:
                # Normalize keys to the expected lowercase snake_case where possible
                norm_row: Dict[str, str] = {}
                for k, v in row.items():
                    key = (k or "").strip()
                    key_std = key.lower().replace(" ", "_")
                    norm_row[key_std] = v
                # Map common header variants
                if "positions" not in norm_row and "position" in norm_row:
                    norm_row["positions"] = norm_row.get("position")
                if "place_of_birth" not in norm_row and "city_of_birth" in norm_row:
                    norm_row["place_of_birth"] = norm_row.get("city_of_birth")
                # Require URL
                if "url" not in norm_row or not (norm_row["url"] or "").strip():
                    continue
                data = coerce(norm_row)
                data["url"] = (norm_row["url"] or "").strip()
                data["scraped_at"] = dt.datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
                upsert_player(con, data)
                con.commit()
                count += 1
        return count
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description="Import initial players CSV into SQLite with upserts")
    parser.add_argument("csv_path", nargs="?", help="Path to playersData.csv")
    parser.add_argument("--csv", dest="csv_opt", help="Path to playersData.csv (alternative to positional arg)")
    parser.add_argument("--db", default="players.db", help="Path to SQLite database (default: players.db)")
    args = parser.parse_args()

    csv_path = args.csv_opt or args.csv_path
    if not csv_path:
        parser.error("Please provide the CSV path either as a positional argument or with --csv <path>.")

    count = import_players_csv(csv_path, args.db)
    print(f"Imported/updated {count} rows into {args.db}.")


if __name__ == "__main__":
    main()
