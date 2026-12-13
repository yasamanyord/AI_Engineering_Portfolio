import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from supportlens.analytics import report, summary
from supportlens.api import create_app
from supportlens.data import COLUMNS, Ticket, demo, export_demo, load_csv

END = date(2026, 11, 29)


def ticket(i, days=0, **changes):
    return replace(
        Ticket(
            str(i),
            END - timedelta(days=days),
            "Email",
            "Login",
            True,
            4,
            10,
            30,
            False,
            "",
        ),
        **changes,
    )


class MetricTests(unittest.TestCase):
    def test_denominators(self):
        rows = [
            ticket(1, rating=5),
            ticket(2, rating=3),
            ticket(3, rating=1),
            ticket(4, rating=None),
            ticket(5, surveyed=False, rating=None),
        ]
        result = summary(rows)
        self.assertEqual(
            (result["csat"], result["response_rate"], result["invitation_rate"]),
            (33.3, 75, 80),
        )
        self.assertEqual((result["satisfied"], result["low"]), (1, 1))

    def test_zero_and_unknown_differ(self):
        self.assertIsNone(summary([])["csat"])
        self.assertEqual(summary([ticket(1, rating=2)])["csat"], 0)
        self.assertEqual(summary([ticket(1, rating=None)])["response_rate"], 0)
        self.assertIsNone(
            summary([ticket(1, rating=None, surveyed=False)])["response_rate"]
        )

    def test_adjacent_windows_and_filtered_previous(self):
        rows = [
            ticket(1),
            ticket(2, 13),
            ticket(3, 14, rating=2),
            ticket(4, 27, rating=1),
            ticket(5, 28),
            ticket(6, channel="Chat", rating=2),
        ]
        data = report(rows, 14, channel="Email")
        self.assertEqual(data["summary"]["rated"], 2)
        self.assertEqual(data["previous"]["rated"], 2)
        self.assertEqual(data["delta_pp"], 100)
        self.assertEqual([w["rated"] for w in data["trend"]], [1, 1])

    def test_insufficient_history(self):
        self.assertIsNone(report([ticket(1), ticket(2, 15)], 14)["delta_pp"])

    def test_no_responses_or_tickets(self):
        data = report([ticket(1, rating=None)], 28)
        self.assertIsNone(data["trend"][-1]["csat"])
        self.assertTrue(data["topics"][0]["small_sample"])
        self.assertEqual(data["queue"]["total"], 0)
        self.assertEqual(report([ticket(1)], 28, topic="Missing")["topics"], [])

    def test_queue_sort_and_paging(self):
        rows = [ticket(i, rating=2, resolution_min=100 + i) for i in range(8)]
        rows += [
            ticket("urgent", rating=1),
            ticket("repeat", rating=2, reopened=True),
            ticket("neutral", rating=3),
        ]
        first, second = [report(rows, 28, page=n)["queue"] for n in (1, 2)]
        ids = [r["ticket_id"] for q in (first, second) for r in q["tickets"]]
        self.assertEqual(ids[:3], ["urgent", "repeat", "7"])
        self.assertEqual(len(set(ids)), 10)
        self.assertNotIn("neutral", ids)

    def test_independent_fixture_counts(self):
        current = [r for r in demo() if r.closed_on >= date(2026, 11, 2)]
        self.assertEqual(
            (len(current), sum(r.rating is not None for r in current)), (224, 124)
        )
        self.assertEqual(sum(r.rating in (4, 5) for r in current), 88)
        self.assertEqual(
            sum(r.topic == "Payment status" and r.rating in (1, 2) for r in current), 19
        )


class CsvTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "tickets.csv"

    def test_roundtrip(self):
        export_demo(self.path)
        self.assertEqual(load_csv(self.path), demo())
        with self.assertRaises(FileExistsError):
            export_demo(self.path)
        c = TestClient(create_app(self.path))
        self.assertEqual(c.get("/api/options").json()["source"], "Local CSV")

    def test_invalid_rows(self):
        row = ["CRM-1", "2026-01-01", "Email", "Login", "1", "5", "3", "10", "0", ""]
        for col, value in [
            (0, ""),
            (1, "bad date"),
            (2, ""),
            (4, "0"),
            (5, "6"),
            (6, "-1"),
            (7, "2"),
            (8, "yes"),
        ]:
            with self.subTest(col=col):
                candidate = row.copy()
                candidate[col] = value
                with self.path.open("w", newline="") as out:
                    writer = csv.writer(out)
                    writer.writerows([COLUMNS, candidate])
                with self.assertRaisesRegex(ValueError, "CSV line 2"):
                    load_csv(self.path)

    def test_duplicate_and_empty(self):
        header = ",".join(COLUMNS) + "\n"
        row = "CRM-1,2026-01-01,Email,Login,1,,1,2,0,\n"
        for text in [header, header + row + row, "unexpected,columns\n"]:
            self.path.write_text(text)
            with self.assertRaises(ValueError):
                load_csv(self.path)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())

    def test_demo_contract(self):
        data = self.client.get("/api/report").json()
        self.assertEqual(data["summary"]["csat"], 71.0)
        self.assertEqual(data["delta_pp"], -12.4)
        self.assertEqual(data["queue"]["total"], sum(g["low"] for g in data["topics"]))
        self.assertEqual(self.client.get("/health").json(), {"status": "ready"})

    def test_filters_and_validation(self):
        data = self.client.get(
            "/api/report", params={"topic": "Payment status", "channel": "Email"}
        ).json()
        self.assertGreater(data["queue"]["total"], 0)
        self.assertTrue(
            all(
                t["channel"] == "Email" and t["topic"] == "Payment status"
                for t in data["queue"]["tickets"]
            )
        )
        for query in ("days=1", "days=999", "page=0", "page=invalid"):
            self.assertEqual(self.client.get("/api/report?" + query).status_code, 422)
        self.assertEqual(self.client.post("/api/report").status_code, 405)
