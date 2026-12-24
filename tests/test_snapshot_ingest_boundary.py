"""Verify that malformed local report snapshots cannot initialize history storage."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.projectscanner.snapshot_contract import (
    SnapshotValidationError,
    build_snapshot_analysis,
)
from projectscanner.ingest import ingest_snapshot


class SnapshotIngestBoundaryTests(unittest.TestCase):
    def _write_snapshot(self, directory: Path, analysis: dict) -> Path:
        snapshot = directory / "snapshot"
        snapshot.mkdir()
        (snapshot / "metadata.json").write_text(
            json.dumps({"schema_version": "1.0", "commit_sha": "fixture-1"}),
            encoding="utf-8",
        )
        (snapshot / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
        return snapshot

    def _assert_rejected(self, changes: dict) -> None:
        analysis = {
            "schema_version": "1.0",
            "total_files": 1,
            "files": [{"path": "sample.py"}],
            "issues": [],
        }
        analysis.update(changes)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = self._write_snapshot(root, analysis)
            history = root / "history.db"
            with self.assertRaises(SnapshotValidationError):
                ingest_snapshot(snapshot, repo_name="synthetic", db_path=history)
            self.assertFalse(history.exists())

    def test_rejects_null_issues(self):
        self._assert_rejected({"issues": None})

    def test_rejects_non_object_issue(self):
        self._assert_rejected({"issues": ["not an object"]})

    def test_rejects_missing_issue_rule(self):
        self._assert_rejected({"issues": [{"message": "fixture"}]})

    def test_rejects_null_path(self):
        self._assert_rejected({"files": [{"path": None}]})

    def test_rejects_blank_path(self):
        self._assert_rejected({"files": [{"path": "   "}]})

    def test_rejects_duplicate_path(self):
        self._assert_rejected({
            "total_files": 2,
            "files": [{"path": "sample.py"}, {"path": "sample.py"}],
        })

    def test_existing_producer_to_history_integration(self):
        analysis = build_snapshot_analysis({
            "sample.py": {
                "language": ".py",
                "functions": ["example"],
                "classes": [],
                "loc": 2,
                "lint": [{"rule": "fixture", "severity": "info", "message": "ok"}],
            },
        })
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = self._write_snapshot(root, analysis)
            history = root / "history.db"
            result = ingest_snapshot(snapshot, repo_name="synthetic", db_path=history)
            self.assertEqual(result["files_written"], 1)
            self.assertEqual(result["issues_written"], 1)
            with sqlite3.connect(history) as conn:
                self.assertEqual(
                    conn.execute("SELECT path, functions_count FROM files").fetchall(),
                    [("sample.py", 1)],
                )
                self.assertEqual(
                    conn.execute("SELECT rule FROM issues").fetchall(),
                    [("fixture",)],
                )

    def test_accepts_omitted_issues_and_reingests_idempotently(self):
        analysis = {
            "schema_version": "1.0",
            "total_files": 1,
            "files": [{"path": "sample.py"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = self._write_snapshot(root, analysis)
            history = root / "history.db"
            for _ in range(2):
                result = ingest_snapshot(snapshot, repo_name="synthetic", db_path=history)
                self.assertEqual(result["files_written"], 1)
                self.assertEqual(result["issues_written"], 0)
            with sqlite3.connect(history) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 1)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM files").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
