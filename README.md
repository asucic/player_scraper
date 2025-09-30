# Wikipedia Football Players Scraper

## About
- A small Python project that scrapes Wikipedia football player pages, stores player data into a local SQLite database, and provides utilities to import an initial CSV and run example analytics queries.

## Key features
- Scrape player profile fields from Wikipedia (name, full name, DOB/age, birthplace, positions, club, national team, appearances/goals, scraped_at).
- Store and update players via upsert (unique by URL) in SQLite.
- Import an initial CSV (data/playersData.csv) that may have missing or extra columns.
- Provide example SQL queries (kept in sql/queries.sql) for enrichment and basic analytics.

## Quick start
1) Prerequisites
   - Python 3.10+

2) Install dependencies
   - pip install -r requirements.txt

3) Import initial CSV dataset
   - python scripts\import_players_csv.py --csv playersData.csv

4) Scrape players from a list of URLs
   - python playersScraper.py playersURLs.csv
   - Optional arguments: --db <database_name.db> --rate-limit <seconds>  --max <n>

### Note: You can also run scraper with initial import and scrape in one command:
- python playersScraper.py playersURLs.csv --import-csv playersData.csv

## Project layout
- **playersScraper.py**                CLI entry point for scraping from a CSV of Wikipedia URLs
- **app\scraping.py**                  Page fetching/parsing helpers and utilities
- **app\db.py**                        SQLite helpers (table creation and upsert)
- **app\models.py**                    Data model (Player dataclass)
- **scripts\import_players_csv.py**    CSV import utility (maps available columns and upserts by URL)
- **sql\queries.sql**                  Example enrichment/analytics queries (see file)
- **data\playersURLs.csv**             Sample URLs list (input to scraper)
- **data\playersData.csv**             Sample initial dataset for import

## Behavior and assumptions
- The scraper identifies and parses key fields from Wikipedia infobox/biography content. Missing fields remain NULL; ambiguous numbers are skipped.
- URLs that are not football player profiles are skipped gracefully.
- Upserts are performed on the player table using URL as a natural key.
- A realistic User-Agent and basic retry/backoff are used to reduce transient blocks.

## Where to find details
- Scraping logic and field extraction: app\scraping.py
- Database table creation/upsert: app\db.py
- Data shape: app\models.py
- Example SQL for enrichment/analytics: sql\queries.sql
