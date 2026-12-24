"""Additional independent, offline qualification of populated SQLite history."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.projectscanner.snapshot_contract import SnapshotValidationError
from projectscanner.ingest import ingest_snapshot


class AdditionalQualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "history.db"
        self.counter = 0
        self.valid = {
            "schema_version": "1.0",
            "total_files": 1,
            "files": [{"path": "a.py"}],
            "issues": [{"rule": "fixture", "message": "preserved"}],
        }
        self.ingest("account-a", "same-commit", self.valid)
        self.ingest("account-b", "same-commit", self.valid)

    def ingest(self, repo, commit, analysis, metadata=None):
        self.counter += 1
        snapshot = self.root / f"snapshot-{self.counter}"
        snapshot.mkdir()
        (snapshot / "metadata.json").write_text(json.dumps(
            metadata if metadata is not None else {
                "schema_version": "1.0", "commit_sha": commit
            }), encoding="utf-8")
        (snapshot / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
        return ingest_snapshot(snapshot, repo_name=repo, db_path=self.db)

    def fingerprint(self):
        return hashlib.sha256(self.db.read_bytes()).hexdigest()

    def reject(self, changes, metadata=None):
        before = self.fingerprint()
        with self.assertRaises(SnapshotValidationError):
            self.ingest("account-a", "same-commit", {**self.valid, **changes}, metadata)
        self.assertEqual(self.fingerprint(), before)

    def test_numeric_path_not_coerced_to_sqlite_text(self):
        self.reject({"files": [{"path": 123}]})

    def test_numeric_rule_not_coerced_to_sqlite_text(self):
        self.reject({"issues": [{"rule": 42}]})

    def test_whitespace_only_rule_preserves_both_repositories(self):
        self.reject({"issues": [{"rule": "  \t"}]})

    def test_bad_second_issue_preserves_preexisting_child_rows(self):
        self.reject({"issues": [{"rule": "valid"}, {"rule": None}]})

    def test_invalid_metadata_preserves_populated_history(self):
        self.reject({}, {"schema_version": "1.0", "commit_sha": "   "})

    def test_boolean_total_files_preserves_populated_history(self):
        self.reject({"total_files": True})

    def test_same_commit_in_distinct_repositories_remains_isolated(self):
        replacement = {**self.valid, "files": [{"path": "changed.py"}], "issues": []}
        self.ingest("account-a", "same-commit", replacement)
        self.ingest("account-a", "same-commit", replacement)
        with sqlite3.connect(self.db) as conn:
            files = conn.execute(
                "SELECT s.repo, f.path FROM snapshots s JOIN files f ON s.id=f.snapshot_id ORDER BY s.repo"
            ).fetchall()
            issues = conn.execute(
                "SELECT s.repo, i.rule FROM snapshots s JOIN issues i ON s.id=i.snapshot_id ORDER BY s.repo"
            ).fetchall()
            count = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        self.assertEqual(files, [("account-a", "changed.py"), ("account-b", "a.py")])
        self.assertEqual(issues, [("account-b", "fixture")])
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
