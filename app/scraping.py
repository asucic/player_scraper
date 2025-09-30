import csv
import datetime as dt
import re
import requests
import time

from bs4 import BeautifulSoup
from typing import Optional, Dict, Any, List

from app.models import Player


# Just so we don't get blocked by Wikipedia :)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 "
    "(players-scraper/1.0; +https://example.com)"
)


def read_urls(csv_path: str, max_n: Optional[int] = None) -> List[str]:
    from pathlib import Path

    p = Path(csv_path)
    if not p.exists():
        raise FileNotFoundError(f"Input CSV not found: '{csv_path}'. Please provide a valid path!")

    urls: List[str] = []
    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue
            candidate = (row[0] or "").strip()
            if candidate.lower().startswith("http"):
                urls.append(candidate)
    if max_n is not None:
        urls = urls[: max_n]
    return urls


def get_soup(url: str, timeout: float, retries: int, backoff: float, session: requests.Session) -> Optional[BeautifulSoup]:
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=timeout)
            if resp.status_code == 200:
                return BeautifulSoup(resp.text, "html.parser")
            elif 400 <= resp.status_code < 500:
                if resp.status_code == 429 and attempt < retries:
                    time.sleep(backoff * (attempt + 1))
                    continue
                return None
            else:
                if attempt < retries:
                    time.sleep(backoff * (attempt + 1))
                else:
                    return None
        except requests.RequestException:
            if attempt < retries:
                time.sleep(backoff * (attempt + 1))
            else:
                return None
    return None


def clean_text(text: str) -> str:
    text = re.sub(r"\[[^]]*]", "", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def extract_place_and_country(raw_text: str) -> Dict[str, Optional[str]]:
    # Remove parenthetical parts like (age 31) or (born 1990)
    s = re.sub(r"\([^)]*\)", "", raw_text)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    place: Optional[str] = None
    country: Optional[str] = None

    if parts:
        if len(parts) == 1:
            place = parts[0]
        else:
            country = parts[-1]
            place = ", ".join(parts[:-1]) or None

    return {"place_of_birth": place, "country_of_birth": country}


# Orchestrator: parse_infobox
def parse_infobox(soup: BeautifulSoup) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    infobox = _find_infobox(soup)
    if not infobox:
        return data

    title_txt = _extract_title(soup)
    if title_txt:
        data["name"] = title_txt

    rows = infobox.select("tr")
    for i, row in enumerate(rows):
        header = row.find("th")
        if not header:
            continue
        label = clean_text(header.get_text(" ")).lower()
        header_classes = header.get("class", [])

        # Section header: International career -> parse subsequent rows
        if ("infobox-header" in header_classes) and label.startswith("international career"):
            team = _parse_international_career(rows, i)
            if team:
                data["national_team"] = team
            continue

        # Non-header rows
        value_cell = row.find("td")
        if not value_cell:
            continue
        value_text = clean_text(value_cell.get_text(" "))

        if "full name" in label:
            data["full_name"] = value_text
        elif label.startswith("born") or "date of birth" in label or label == "born":
            data.update(_parse_born_row(value_cell, value_text))
        elif "place of birth" in label:
            data.update(_parse_place_of_birth_row(value_text))
        elif "position" in label:
            data.update(_parse_positions_row(value_text))
        elif "current team" in label or "current club" in label:
            data.update(_parse_current_club_row(value_text))

    # Fallback parsing for a caps/goals pattern anywhere in infobox text
    fallback = _parse_caps_goals_fallback(infobox)
    for k, v in fallback.items():
        data.setdefault(k, v)

    return data


def derive_age(dob_iso: Optional[str]) -> Optional[int]:
    if not dob_iso:
        return None
    try:
        dob = dt.date.fromisoformat(dob_iso)
    except Exception:
        return None
    today = dt.date.today()
    years = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    return max(years, 0)


def scrape_url(url: str, session: requests.Session, timeout: float, retries: int, backoff: float) -> Optional[Player]:
    soup = get_soup(url, timeout=timeout, retries=retries, backoff=backoff, session=session)
    if not soup:
        return None

    lead = soup.select_one("#mw-content-text .mw-parser-output > p")
    lead_text = clean_text(lead.get_text(" ")) if lead else ""
    if not re.search(r"\b(footballer|soccer player)\b", lead_text, re.I):
        pass

    data = parse_infobox(soup)
    if not data:
        data = {}

    data["age"] = derive_age(data.get("date_of_birth"))
    data["url"] = url
    data["scraped_at"] = dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"

    return Player(**data)


def _find_infobox(soup: BeautifulSoup):
    return soup.select_one("table.infobox.vcard, table.infobox.biography.vcard, table.infobox")


def _extract_title(soup: BeautifulSoup) -> Optional[str]:
    title = soup.select_one("h1#firstHeading")
    return clean_text(title.get_text(" ")) if title else None


def _parse_international_career(rows: List, start_index: int) -> Optional[str]:
    teams: List[str] = []
    j = start_index + 1
    while j < len(rows):
        r = rows[j]
        h2 = r.find("th")
        if not h2:
            j += 1
            continue
        cls2 = h2.get("class", [])
        if "infobox-header" in cls2:
            break
        if "infobox-label" in cls2:
            td = r.find("td")
            if td:
                anchors = td.select("a[href]")
                if anchors:
                    txts = [clean_text(a.get_text(" ")) for a in anchors if clean_text(a.get_text(" "))]
                    if txts:
                        teams.append(txts[-1])
                else:
                    ttxt = clean_text(td.get_text(" "))
                    if ttxt:
                        teams.append(ttxt)
        j += 1
    return teams[-1] if teams else None


def _parse_born_row(value_cell, value_text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    bday = value_cell.select_one("span.bday") if value_cell else None
    dob_iso: Optional[str] = None
    if bday and bday.get_text(strip=True):
        dob_iso = bday.get_text(strip=True)
    else:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", value_text)
        if m:
            dob_iso = m.group(1)
        else:
            m2 = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", value_text)
            if m2:
                day, mon, year = m2.groups()
                try:
                    dt_obj = dt.datetime.strptime(f"{day} {mon} {year}", "%d %B %Y")
                    dob_iso = dt_obj.date().isoformat()
                except Exception:
                    pass
    if dob_iso:
        out["date_of_birth"] = dob_iso
    pc = extract_place_and_country(value_text)
    if pc.get("place_of_birth"):
        out.setdefault("place_of_birth", pc["place_of_birth"])
    if pc.get("country_of_birth"):
        out.setdefault("country_of_birth", pc["country_of_birth"])
    return out


def _parse_place_of_birth_row(value_text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    pc = extract_place_and_country(value_text)
    if pc.get("place_of_birth"):
        out["place_of_birth"] = pc["place_of_birth"]
    if pc.get("country_of_birth"):
        out["country_of_birth"] = pc["country_of_birth"]
    return out


def _parse_positions_row(value_text: str) -> Dict[str, Any]:
    positions = [p.strip() for p in value_text.replace("/", ",").split(",") if p.strip()]
    return {"positions": ", ".join(sorted(set(positions), key=str.lower)) if positions else None}


def _parse_current_club_row(value_text: str) -> Dict[str, Any]:
    return {"current_club": value_text}


def _parse_caps_goals_fallback(infobox) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    text_block = infobox.get_text(" ") if infobox else ""
    m_caps_goals = re.search(r"(\b\d{1,4}\b)\s*\(\s*(\d{1,4})\s*\)", text_block)
    if m_caps_goals:
        try:
            caps = int(m_caps_goals.group(1))
            goals = int(m_caps_goals.group(2))
            out.setdefault("club_appearances", caps)
            out.setdefault("club_goals", goals)
        except Exception:
            pass

    return out
