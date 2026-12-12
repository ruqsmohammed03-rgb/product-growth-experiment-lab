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

    def test_funnel_does_not_combine_events_from_an_invalid_sequence(self):
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.execute(
            "CREATE TABLE events (user_id TEXT, event_name TEXT, event_timestamp TEXT)"
        )
        connection.executemany(
            "INSERT INTO events VALUES (?, ?, ?)",
            [
                ("u1", "signup", "2025-01-06T10:00:00"),
                ("u1", "activated", "2025-01-06T05:00:00"),
                ("u1", "activated", "2025-01-06T20:00:00"),
                ("u1", "engaged", "2025-01-06T15:00:00"),
                ("u1", "purchased", "2025-01-06T23:00:00"),
            ],
        )

        result = funnel(connection, ["signup", "activated", "engaged", "purchased"])

        self.assertEqual([step.users for step in result], [1, 1, 0, 0])
        connection.close()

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

    def test_experiment_ignores_conversions_before_assignment(self):
        self.connection.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?)",
            (9, "u2", "purchased", "2025-01-07T09:00:00", "s2"),
        )

        result = experiment_comparison(self.connection, "checkout", "purchased")

        self.assertEqual(result.treatment.conversions, 0)

    def test_sql_funnel_requires_each_ordered_step(self):
        connection = sqlite3.connect(":memory:")
        connection.execute(
            "CREATE TABLE events (user_id TEXT, event_name TEXT, event_timestamp TEXT)"
        )
        connection.executemany(
            "INSERT INTO events VALUES (?, ?, ?)",
            [
                ("u1", "signup", "2025-01-06T10:00:00"),
                ("u1", "activated", "2025-01-06T05:00:00"),
                ("u1", "activated", "2025-01-06T20:00:00"),
                ("u1", "engaged", "2025-01-06T15:00:00"),
                ("u1", "purchased", "2025-01-06T23:00:00"),
            ],
        )
        query = Path(__file__).resolve().parents[1] / "sql" / "funnel.sql"

        result = connection.execute(query.read_text(encoding="utf-8")).fetchone()

        self.assertEqual(tuple(result), (1, 1, 0, 0))
        connection.close()

    def test_sql_experiment_ignores_conversions_before_assignment(self):
        connection = sqlite3.connect(":memory:")
        connection.executescript(
            """
            CREATE TABLE events (user_id TEXT, event_name TEXT, event_timestamp TEXT);
            CREATE TABLE experiments (
                user_id TEXT, experiment_name TEXT, variant TEXT, assigned_at TEXT
            );
            INSERT INTO experiments VALUES
                ('control-user', 'checkout_redesign', 'control', '2025-01-02T00:00:00'),
                ('treatment-user', 'checkout_redesign', 'treatment', '2025-01-02T00:00:00');
            INSERT INTO events VALUES
                ('control-user', 'purchased', '2025-01-02T01:00:00'),
                ('treatment-user', 'purchased', '2025-01-01T23:00:00');
            """
        )
        query = Path(__file__).resolve().parents[1] / "sql" / "experiment.sql"

        result = connection.execute(query.read_text(encoding="utf-8")).fetchall()

        self.assertEqual([(row[0], row[2]) for row in result], [("control", 1), ("treatment", 0)])
        connection.close()


if __name__ == "__main__":
    unittest.main()
