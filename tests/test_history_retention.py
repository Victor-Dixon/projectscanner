"""Independent synthetic SQLite history-retention regression tests."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.projectscanner.snapshot_contract import SnapshotValidationError
from projectscanner.ingest import ingest_snapshot


class HistoryRetentionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "history.db"
        self.sequence = 0
        self.initial = {
            "schema_version": "1.0", "total_files": 1,
            "files": [{"path": "original.py", "functions": 2}],
            "issues": [{"rule": "fixture", "message": "original"}],
        }
        self.ingest("target", self.initial)
        self.ingest("unrelated", self.initial)

    def ingest(self, commit, analysis):
        self.sequence += 1
        directory = self.root / f"snapshot-{self.sequence}"
        directory.mkdir()
        (directory / "metadata.json").write_text(
            json.dumps({"schema_version": "1.0", "commit_sha": commit}),
            encoding="utf-8",
        )
        (directory / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
        return ingest_snapshot(directory, repo_name="synthetic", db_path=self.db)

    def state(self):
        with sqlite3.connect(self.db) as con:
            return {
                table: con.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
                for table in ("snapshots", "files", "issues")
            }

    def assert_rejected_without_mutation(self, changes, commit="target"):
        before_hash = hashlib.sha256(self.db.read_bytes()).hexdigest()
        before_rows = self.state()
        try:
            with self.assertRaises(SnapshotValidationError) as raised:
                self.ingest(commit, {**self.initial, **changes})
            self.assertIs(type(raised.exception), SnapshotValidationError)
        finally:
            # Check preservation even when rejection fails or raises the wrong error.
            self.assertEqual(before_rows, self.state(), "existing rows changed")
            self.assertEqual(before_hash, hashlib.sha256(self.db.read_bytes()).hexdigest(),
                             "database bytes changed")

    def test_null_path_preserves_existing_history(self):
        self.assert_rejected_without_mutation({"files": [{"path": None}]})

    def test_blank_path_preserves_existing_history(self):
        self.assert_rejected_without_mutation({"files": [{"path": "   "}]})

    def test_duplicate_path_preserves_existing_history(self):
        self.assert_rejected_without_mutation({
            "total_files": 2, "files": [{"path": "a.py"}, {"path": "a.py"}],
        })

    def test_null_issues_preserve_existing_history(self):
        self.assert_rejected_without_mutation({"issues": None})

    def test_non_object_issue_preserves_existing_history(self):
        self.assert_rejected_without_mutation({"issues": ["fixture"]})

    def test_missing_rule_preserves_existing_history(self):
        self.assert_rejected_without_mutation({"issues": [{"message": "fixture"}]})

    def test_rejected_new_snapshot_does_not_grow_history(self):
        self.assert_rejected_without_mutation({"files": [{"path": " "}]}, commit="new")

    def test_valid_replacement_preserves_unrelated_snapshot(self):
        before = self.state()
        self.ingest("target", {
            "schema_version": "1.0", "total_files": 1,
            "files": [{"path": "replacement.py", "functions": 1}], "issues": [],
        })
        with sqlite3.connect(self.db) as con:
            rows = con.execute(
                "SELECT s.commit_sha, f.path FROM snapshots s JOIN files f ON s.id=f.snapshot_id ORDER BY s.commit_sha"
            ).fetchall()
            issues = con.execute(
                "SELECT s.commit_sha, i.rule FROM snapshots s JOIN issues i ON s.id=i.snapshot_id ORDER BY s.commit_sha"
            ).fetchall()
        self.assertEqual(rows, [("target", "replacement.py"), ("unrelated", "original.py")])
        self.assertEqual(issues, [("unrelated", "fixture")])
        self.assertEqual(len(self.state()["snapshots"]), len(before["snapshots"]))


if __name__ == "__main__":
    unittest.main()
