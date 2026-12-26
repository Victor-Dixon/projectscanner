"""History query resource lifetime and output compatibility."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectscanner import history
from projectscanner.ingest import init_db


class HistoryConnectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "history.db"
        conn = init_db(self.db)
        try:
            conn.executemany(
                "INSERT INTO snapshots (repo, commit_sha, branch, scanned_at, total_files,"
                " scan_mode, duration_seconds) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [("demo", "old", "main", "2026-01-01", 5, "full", 1),
                 ("demo", "new", "main", "2026-01-02", 8, "full", 2)],
            )
            conn.commit()
        finally:
            conn.close()

    def test_missing_database_is_not_created(self):
        missing = self.db.with_name("missing.db")
        self.assertEqual(history.fetch_recent_snapshots(missing), [])
        self.assertFalse(missing.exists())

    def test_result_order_limit_and_delta_preserved(self):
        self.assertEqual(history.fetch_recent_snapshots(self.db, 1), [
            {"repo": "demo", "commit_sha": "new", "branch": "main",
             "scanned_at": "2026-01-02", "total_files": 8,
             "scan_mode": "full", "duration_seconds": 2},
        ])
        self.assertEqual(history.file_count_delta(self.db), 3)
        self.assertIn("new", history.format_history_table(
            history.fetch_recent_snapshots(self.db)))

    def test_connection_closed_after_success(self):
        conn = sqlite3.connect(self.db)
        self.addCleanup(conn.close)
        with patch.object(history, "init_db", return_value=conn):
            self.assertEqual(len(history.fetch_recent_snapshots(self.db)), 2)
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")

    def test_connection_closed_after_query_error(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        # No snapshots table: actual SQLite query failure, not a mocked exception.
        with (
            patch.object(history, "init_db", return_value=conn),
            self.assertRaises(sqlite3.OperationalError),
        ):
            history.fetch_recent_snapshots(self.db)
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


if __name__ == "__main__":
    unittest.main()
