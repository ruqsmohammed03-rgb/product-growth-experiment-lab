import sqlite3
import tempfile
import unittest
from pathlib import Path

from growth_lab.analysis import (
    connect,
    experiment_comparison,
    funnel,
    retention,
)
from growth_lab.dashboard import render_dashboard


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.database = Path(self.tempdir.name) / "test.db"
        self.connection = sqlite3.connect(self.database)
        self.connection.executescript(
            """
            CREATE TABLE users (
                id TEXT PRIMARY KEY,
                signup_date TEXT,
                country TEXT,
                channel TEXT
            );
            CREATE TABLE events (
                event_id INTEGER PRIMARY KEY,
                user_id TEXT,
                event_name TEXT,
                event_timestamp TEXT,
                session_id TEXT
            );
            CREATE TABLE experiments (
                user_id TEXT PRIMARY KEY,
                experiment_name TEXT,
                variant TEXT,
                assigned_at TEXT
            );
            """
        )
        self.connection.executemany(
            "INSERT INTO users VALUES (?, ?, ?, ?)",
            [
                ("u1", "2025-01-06", "US", "organic"),
                ("u2", "2025-01-07", "GB", "paid"),
                ("u3", "2025-01-13", "US", "email"),
            ],
        )
        self.connection.executemany(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?)",
            [
                (1, "u1", "signup", "2025-01-06T10:00:00", "s1"),
                (2, "u1", "activated", "2025-01-06T11:00:00", "s1"),
                (3, "u1", "engaged", "2025-01-07T11:00:00", "s1"),
                (4, "u1", "purchased", "2025-01-07T12:00:00", "s1"),
                (5, "u2", "signup", "2025-01-07T10:00:00", "s2"),
                (6, "u2", "activated", "2025-01-07T11:00:00", "s2"),
                (7, "u3", "signup", "2025-01-13T10:00:00", "s3"),
                (8, "u3", "engaged", "2025-01-20T10:00:00", "s3"),
            ],
        )
        self.connection.executemany(
            "INSERT INTO experiments VALUES (?, ?, ?, ?)",
            [
                ("u1", "checkout", "control", "2025-01-06T10:00:00"),
                ("u2", "checkout", "treatment", "2025-01-07T10:00:00"),
                ("u3", "checkout", "treatment", "2025-01-13T10:00:00"),
            ],
        )
        self.connection.commit()
        self.connection.row_factory = sqlite3.Row

    def tearDown(self):
        self.connection.close()
        self.tempdir.cleanup()

    def test_funnel_requires_ordered_progression(self):
        result = funnel(
            self.connection,
            ["signup", "activated", "engaged", "purchased"],
        )
        self.assertEqual([step.users for step in result], [3, 2, 1, 1])

    def test_retention_returns_cohort_size_and_rates(self):
        result = retention(self.connection, max_weeks=2)
        self.assertGreaterEqual(len(result), 2)
        self.assertTrue(all("week_1" in row for row in result))

    def test_experiment_counts_each_user_once(self):
        result = experiment_comparison(self.connection, "checkout", "purchased")
        self.assertEqual(result.control.users, 1)
        self.assertEqual(result.control.conversions, 1)
        self.assertEqual(result.treatment.users, 2)
        self.assertEqual(result.treatment.conversions, 0)
        self.assertAlmostEqual(result.srm_observed_control + result.srm_observed_treatment, 1.0)
        self.assertGreater(result.srm_p_value, 0.0)

    def test_dashboard_renders_key_metrics_and_caveats(self):
        output = Path(self.tempdir.name) / "reports" / "dashboard.html"
        render_dashboard(self.connection, output, "checkout", "purchased")

        document = output.read_text(encoding="utf-8")
        self.assertIn("Activation funnel", document)
        self.assertIn("Weekly engaged retention", document)
        self.assertIn("sample-ratio check p-value", document)
        self.assertIn("Synthetic demonstration data", document)


if __name__ == "__main__":
    unittest.main()
