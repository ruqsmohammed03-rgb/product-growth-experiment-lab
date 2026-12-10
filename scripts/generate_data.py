"""Generate a reproducible SQLite dataset for growth analysis."""

from __future__ import annotations

import argparse
import csv
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
EXPERIMENT = "checkout_redesign"


def iso_at(day: datetime, offset_seconds: int = 0) -> str:
    value = day + timedelta(seconds=offset_seconds)
    return value.isoformat(timespec="seconds")


def generate(users: int, days: int, seed: int) -> Path:
    random.seed(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    database = DATA_DIR / "growth.db"
    if database.exists():
        database.unlink()

    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    start = now - timedelta(days=days)
    countries = ("US", "US", "US", "GB", "CA", "DE", "FR", "AU")
    channels = ("organic", "organic", "paid_search", "paid_social", "referral", "email")

    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE users (
            id TEXT PRIMARY KEY,
            signup_date DATE NOT NULL,
            country TEXT NOT NULL,
            channel TEXT NOT NULL
        );
        CREATE TABLE events (
            event_id INTEGER PRIMARY KEY,
            user_id TEXT NOT NULL,
            event_name TEXT NOT NULL,
            event_timestamp TEXT NOT NULL,
            session_id TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE experiments (
            user_id TEXT PRIMARY KEY,
            experiment_name TEXT NOT NULL,
            variant TEXT NOT NULL,
            assigned_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE INDEX idx_events_user ON events(user_id);
        CREATE INDEX idx_events_name ON events(event_name);
        CREATE INDEX idx_events_timestamp ON events(event_timestamp);
        """
    )

    user_rows: list[tuple[str, str, str, str]] = []
    experiment_rows: list[tuple[str, str, str, str]] = []
    event_rows: list[tuple[str, str, str, str]] = []
    event_id = 1

    for index in range(users):
        user_id = f"user_{index + 1:06d}"
        signup_offset = random.randint(0, days - 1)
        signup_time = start + timedelta(
            days=signup_offset,
            hours=random.randint(8, 20),
            minutes=random.randint(0, 59),
        )
        signup_date = signup_time.date().isoformat()
        country = random.choice(countries)
        channel = random.choice(channels)
        variant = "control" if random.random() < 0.5 else "treatment"
        session_id = f"session_{index + 1:06d}_1"

        user_rows.append((user_id, signup_date, country, channel))
        experiment_rows.append(
            (user_id, EXPERIMENT, variant, iso_at(signup_time))
        )
        event_rows.append(
            (user_id, "signup", iso_at(signup_time), session_id)
        )
        event_id += 1

        activation_probability = 0.48 + (0.025 if variant == "treatment" else 0)
        if random.random() < activation_probability:
            activated_time = signup_time + timedelta(minutes=random.randint(2, 180))
            event_rows.append(
                (user_id, "activated", iso_at(activated_time), session_id)
            )
            event_id += 1

            engagement_probability = 0.52 + (0.035 if variant == "treatment" else 0)
            if random.random() < engagement_probability:
                engaged_time = signup_time + timedelta(
                    hours=random.randint(3, 72),
                )
                event_rows.append(
                    (user_id, "engaged", iso_at(engaged_time), session_id)
                )
                event_id += 1

                for retained_week in (1, 2, 4, 8):
                    retained_time = signup_time + timedelta(
                        weeks=retained_week,
                        hours=random.randint(0, 24),
                    )
                    retained_probability = (
                        {1: 0.32, 2: 0.24, 4: 0.16, 8: 0.09}[retained_week]
                    )
                    if retained_time <= now and random.random() < retained_probability:
                        event_rows.append(
                            (
                                user_id,
                                "engaged",
                                iso_at(retained_time),
                                session_id,
                            )
                        )
                        event_id += 1

                purchase_probability = 0.18 + (0.035 if variant == "treatment" else 0)
                if random.random() < purchase_probability:
                    purchased_time = engaged_time + timedelta(
                        minutes=random.randint(5, 180),
                    )
                    event_rows.append(
                        (user_id, "purchased", iso_at(purchased_time), session_id)
                    )
                    event_id += 1

    connection.executemany(
        "INSERT INTO users VALUES (?, ?, ?, ?)",
        user_rows,
    )
    connection.executemany(
        "INSERT INTO experiments VALUES (?, ?, ?, ?)",
        experiment_rows,
    )
    connection.executemany(
        "INSERT INTO events (user_id, event_name, event_timestamp, session_id) "
        "VALUES (?, ?, ?, ?)",
        event_rows,
    )
    connection.commit()
    connection.close()

    write_csv(database)
    print(
        f"Generated {users:,} users across {days} days at "
        f"{database.relative_to(ROOT)}"
    )
    return database


def write_csv(database: Path) -> None:
    connection = sqlite3.connect(database)
    for table in ("users", "events", "experiments"):
        cursor = connection.execute(f"SELECT * FROM {table}")
        columns = [description[0] for description in cursor.description]
        with (DATA_DIR / f"{table}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(cursor.fetchall())
    connection.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=5000)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.users < 100:
        parser.error("--users must be at least 100")
    if args.days < 14:
        parser.error("--days must be at least 14")
    generate(args.users, args.days, args.seed)


if __name__ == "__main__":
    main()
