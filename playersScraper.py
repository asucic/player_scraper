import argparse
import requests
import sqlite3
import time
import app.db as db_module

from dataclasses import asdict
from pathlib import Path

from app.scraping import read_urls, scrape_url, USER_AGENT
from scripts.import_players_csv import import_players_csv as _import


def connect(db_path: str) -> sqlite3.Connection:
    return db_module.connect(db_path)


def main():
    parser = argparse.ArgumentParser(description="Wikipedia Football Players Scraper")
    parser.add_argument("urls_csv", help="CSV file with one Wikipedia URL per line (header supported)")
    parser.add_argument("--db", default="players.db", help="Path to SQLite database (default: players.db)")
    parser.add_argument("--rate-limit", type=float, default=0.5, help="Seconds to sleep between requests")
    parser.add_argument("--max", dest="max_n", type=int, default=None, help="Max number of URLs to process")
    parser.add_argument("--timeout", type=float, default=20.0, help="HTTP timeout in seconds")
    parser.add_argument("--retries", type=int, default=2, help="Number of retries for HTTP errors")
    parser.add_argument("--backoff", type=float, default=1.5, help="Backoff multiplier between retries")
    parser.add_argument("--import-csv", dest="import_csv", help="import initial players CSV before scraping")

    args = parser.parse_args()

    # Initial import
    if args.import_csv:
        try:
            csv_path = args.import_csv
            p = Path(csv_path)
            if not p.exists():
                cand = Path("data") / csv_path
                if cand.exists():
                    csv_path = str(cand)
            count = _import(csv_path, args.db)
            print(f"[import] Imported/updated {count} rows into {args.db}.")
        except Exception as e:
            print(f"[import] Failed to import CSV: {e}")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    url_path = Path(args.urls_csv)
    if not url_path.exists():
        cand = Path("data") / args.urls_csv
        if cand.exists():
            url_path = cand
    urls = read_urls(str(url_path), max_n=args.max_n)
    if not urls:
        print("No URLs found in input file")
        return

    connection = connect(args.db)
    try:
        processed = 0
        for url in urls:
            player = scrape_url(url, session=session, timeout=args.timeout, retries=args.retries, backoff=args.backoff)
            if player is None:
                print(f"Skip/failed: {url}")
            else:
                db_module.upsert_player(connection, asdict(player))
                connection.commit()
                processed += 1
                print(f"Upserted: {getattr(player, 'name', None) or 'Unknown'} ({url})")
            if args.rate_limit > 0:
                time.sleep(args.rate_limit)
        print(f"Done. Processed {processed}/{len(urls)} URLs.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
