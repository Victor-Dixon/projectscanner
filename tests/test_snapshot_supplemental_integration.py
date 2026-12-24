"""Additional local-only ProjectScanner integration checks."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.projectscanner.snapshot_contract import build_snapshot_analysis
from projectscanner.ingest import ingest_snapshot


class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "test.db"
        self.i = 0

    def ingest(self, sha, analysis, **metadata):
        self.i += 1
        d = self.root / str(self.i)
        d.mkdir()
        (d / "metadata.json").write_text(json.dumps(dict(schema_version="1.0", commit_sha=sha, **metadata)), encoding="utf-8")
        (d / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False), encoding="utf-8")
        return ingest_snapshot(d, repo_name="fixture", db_path=self.db)

    def rows(self, sql):
        with sqlite3.connect(self.db) as con:
            return con.execute(sql).fetchall()

    def test_unicode_and_metadata_round_trip(self):
        a = build_snapshot_analysis({"réports/例.py":{"language":".py","hash":"fixture","functions":["f","g"],"classes":["C"],"loc":12,"lint":[{"rule":"fixture","message":"café","line":4}]}})
        self.ingest("x", a, branch="review", scanner_version="1.2", scan_mode="local", duration_seconds=7, workflow_run_id="fixture-run")
        self.assertEqual(self.rows("SELECT branch,scanner_version,scan_mode,duration_seconds,workflow_run_id FROM snapshots"), [("review","1.2","local",7,"fixture-run")])
        self.assertEqual(self.rows("SELECT path,functions_count,classes_count,loc_estimate FROM files"), [("réports/例.py",2,1,12)])
        self.assertEqual(self.rows("SELECT file_path,message,line_start FROM issues"), [("réports/例.py","café",4)])

    def test_empty_replacement_does_not_remove_other_commit(self):
        a = build_snapshot_analysis({"a.py":{"functions":1,"lint":[{"rule":"fixture"}]}})
        self.ingest("one", a)
        self.ingest("two", a)
        result = self.ingest("one", build_snapshot_analysis({}))
        self.assertEqual((result["files_written"],result["issues_written"]), (0,0))
        self.assertEqual(self.rows("SELECT commit_sha,total_files FROM snapshots ORDER BY commit_sha"), [("one",0),("two",1)])
        self.assertEqual(self.rows("SELECT s.commit_sha FROM files f JOIN snapshots s ON f.snapshot_id=s.id"), [("two",)])
        self.assertEqual(self.rows("SELECT s.commit_sha FROM issues i JOIN snapshots s ON i.snapshot_id=s.id"), [("two",)])

    def test_sqlite_write_failure_rolls_back_replacement(self):
        a = build_snapshot_analysis({"old.py":{"functions":1,"lint":[{"rule":"old"}]}})
        self.ingest("one", a, branch="old")
        with sqlite3.connect(self.db) as con:
            con.execute("CREATE TRIGGER simulated_write_failure BEFORE INSERT ON issues BEGIN SELECT RAISE(ABORT, 'test injection'); END")
        before = [self.rows("SELECT * FROM "+t+" ORDER BY id") for t in ("snapshots","files","issues")]
        b = build_snapshot_analysis({"new.py":{"functions":2,"lint":[{"rule":"new"}]}})
        with self.assertRaises(sqlite3.IntegrityError):
            self.ingest("one", b, branch="new")
        self.assertEqual(before, [self.rows("SELECT * FROM "+t+" ORDER BY id") for t in ("snapshots","files","issues")])

if __name__ == "__main__":
    unittest.main()
