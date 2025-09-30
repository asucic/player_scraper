import sqlite3

from typing import Dict, Any


DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    player_id INTEGER PRIMARY KEY AUTOINCREMENT
    , url TEXT UNIQUE NOT NULL
    , name TEXT
    , full_name TEXT
    , date_of_birth TEXT
    , age INTEGER
    , place_of_birth TEXT
    , country_of_birth TEXT
    , positions TEXT
    , current_club TEXT
    , national_team TEXT
    , club_appearances INTEGER
    , club_goals INTEGER
    , scraped_at TEXT NOT NULL
);
"""

UPSERT_SQL = """
INSERT INTO players (
    url
    , name
    , full_name
    , date_of_birth
    , age
    , place_of_birth
    , country_of_birth
    , positions
    , current_club
    , national_team
    , club_appearances
    , club_goals
    , scraped_at
) VALUES (
    :url
    , :name
    , :full_name
    , :date_of_birth
    , :age
    , :place_of_birth
    , :country_of_birth
    , :positions
    , :current_club
    , :national_team
    , :club_appearances
    , :club_goals
    , :scraped_at
) ON CONFLICT(url) DO UPDATE SET
    name = excluded.name
    , full_name = excluded.full_name
    , date_of_birth = excluded.date_of_birth
    , age = excluded.age
    , place_of_birth = excluded.place_of_birth
    , country_of_birth = excluded.country_of_birth
    , positions = excluded.positions
    , current_club = excluded.current_club
    , national_team = excluded.national_team
    , club_appearances = excluded.club_appearances
    , club_goals = excluded.club_goals
    , scraped_at = excluded.scraped_at
;
"""

def connect(db_path: str) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL;")
    con.execute("PRAGMA synchronous=NORMAL;")
    con.execute(DB_SCHEMA)
    return con


def upsert_player(con: sqlite3.Connection, data: Dict[str, Any]) -> None:
    # Add None for empty strings and ensure all bind params exist
    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, str):
            vv = v.strip()
            cleaned[k] = vv if vv != "" else None
        else:
            cleaned[k] = v

    # Ensure all placeholders used in UPSERT_SQL are present
    required_keys = [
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
        "scraped_at",
    ]

    for key in required_keys:
        if key not in cleaned:
            cleaned[key] = None

    con.execute(UPSERT_SQL, cleaned)
