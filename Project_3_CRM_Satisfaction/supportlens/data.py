"""One row per closed support ticket, with a single optional survey response."""

import argparse
import csv
import random
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    closed_on: date
    channel: str
    topic: str
    surveyed: bool
    rating: int | None
    first_reply_min: int
    resolution_min: int
    reopened: bool
    feedback: str


COLUMNS = [f.name for f in fields(Ticket)]
TOPICS = [
    "Platform access",
    "Payment status",
    "Identity review",
    "Account setup",
    "Trading platform",
]
COMMENTS = {
    "Platform access": "I still needed help choosing the right server.",
    "Payment status": "I had to follow up for an update on my payment.",
    "Identity review": "The document instructions could have been clearer.",
    "Account setup": "I repeated the same information after the handoff.",
    "Trading platform": "The first reply did not resolve the platform issue.",
}


def demo():
    rng = random.Random(42)
    rows = []
    for day in range(112):
        for slot in range(8):
            topic = rng.choice(TOPICS)
            channel = rng.choice(["Live chat", "Email", "Web ticket"])
            delayed = day >= 84 and topic == "Payment status"
            first = (
                rng.randint(1, 12) if channel == "Live chat" else rng.randint(8, 110)
            )
            resolution = first + rng.randint(10, 160) + 360 * delayed
            reopened = rng.random() < (0.48 if delayed else 0.10)
            surveyed = rng.random() < 0.90
            replied = surveyed and rng.random() < (0.48 if channel == "Email" else 0.70)
            weights = (20, 32, 23, 16, 9) if delayed else (2, 5, 10, 35, 48)
            score = rng.choices(range(1, 6), weights)[0] if replied else None
            comment = COMMENTS[topic] if score in (1, 2) and rng.random() < 0.8 else ""
            rows.append(
                Ticket(
                    f"CRM-{day * 8 + slot + 1001}",
                    date(2026, 8, 10) + timedelta(days=day),
                    channel,
                    topic,
                    surveyed,
                    score,
                    first,
                    resolution,
                    reopened,
                    comment,
                )
            )
    return rows


def flag(value):
    if value not in ("0", "1"):
        raise ValueError("flags must be 0 or 1")
    return value == "1"


def load_csv(path):
    rows, seen = [], set()
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != COLUMNS:
            raise ValueError("expected CSV header: " + ",".join(COLUMNS))
        for record in reader:
            try:
                if None in record or None in record.values():
                    raise ValueError("wrong number of columns")
                record = {k: v.strip() for k, v in record.items()}
                i, ch, topic = (record[k] for k in ("ticket_id", "channel", "topic"))
                if not all((i, ch, topic)) or i in seen:
                    raise ValueError("missing identifiers or duplicate ticket")
                invited = flag(record["surveyed"])
                score = int(record["rating"]) if record["rating"] else None
                if score is not None and (not invited or not 1 <= score <= 5):
                    raise ValueError("rating requires a survey and must be 1 through 5")
                first, resolution = (
                    int(record["first_reply_min"]),
                    int(record["resolution_min"]),
                )
                if not 0 <= first <= resolution:
                    raise ValueError("require 0 <= first reply <= resolution")
                rows.append(
                    Ticket(
                        i,
                        date.fromisoformat(record["closed_on"]),
                        ch,
                        topic,
                        invited,
                        score,
                        first,
                        resolution,
                        flag(record["reopened"]),
                        record["feedback"],
                    )
                )
                seen.add(i)
            except ValueError as exc:
                raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    if not rows:
        raise ValueError("CSV has no closed tickets")
    return rows


def export_demo(path):
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        for ticket in demo():
            writer.writerow(
                {
                    **asdict(ticket),
                    "surveyed": int(ticket.surveyed),
                    "reopened": int(ticket.reopened),
                }
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Write the reproducible synthetic CRM fixture to a new CSV."
    )
    parser.add_argument("destination", type=Path)
    export_demo(parser.parse_args().destination)
