import datetime as dt

from dataclasses import dataclass
from typing import Optional


@dataclass
class Player:
    url: str
    name: Optional[str] = None
    full_name: Optional[str] = None
    date_of_birth: Optional[str] = None  # ISO date YYYY-MM-DD
    age: Optional[int] = None
    place_of_birth: Optional[str] = None
    country_of_birth: Optional[str] = None
    positions: Optional[str] = None
    current_club: Optional[str] = None
    national_team: Optional[str] = None
    club_appearances: Optional[int] = None
    club_goals: Optional[int] = None
    scraped_at: str = dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"
