import argparse
import csv
import sqlite3
from datetime import datetime, timezone


SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    station TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    bikes INTEGER NOT NULL CHECK (bikes >= 0),
    PRIMARY KEY (station, observed_at)
)
"""

REPORT = """
SELECT substr(observed_at, 1, 10), station, count(*), min(bikes),
       round(100.0 * sum(bikes = 0) / count(*), 1)
FROM readings
GROUP BY substr(observed_at, 1, 10), station
ORDER BY 1, 2
"""


def load(db, path):
    with open(path, newline="", encoding="utf-8-sig") as stream, db:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["station", "observed_at", "bikes"]:
            raise ValueError("Expected columns: station,observed_at,bikes")
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("wrong number of fields")
                station = row["station"].strip()
                stamp = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
                bikes = int(row["bikes"])
                if not station or stamp.tzinfo is None or bikes < 0:
                    raise ValueError("expected station, timezone and nonnegative bike count")
                utc = stamp.astimezone(timezone.utc).isoformat()
            except ValueError as exc:
                raise ValueError(f"{path}, line {reader.line_num}: {exc}") from exc
            db.execute("""
                INSERT INTO readings VALUES (?, ?, ?)
                ON CONFLICT(station, observed_at) DO UPDATE SET bikes = excluded.bikes
            """, (station, utc, bikes))


def main():
    parser = argparse.ArgumentParser(description="Daily bike station availability")
    parser.add_argument("--db", default="docklog.sqlite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("load").add_argument("csv")
    commands.add_parser("report")
    args = parser.parse_args()
    db = sqlite3.connect(args.db)
    try:
        db.execute(SCHEMA)
        if args.command == "load":
            load(db, args.csv)
        else:
            print("utc_day", "station", "samples", "min_bikes", "empty_pct", sep="\t")
            for row in db.execute(REPORT):
                print(*row, sep="\t")
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()
