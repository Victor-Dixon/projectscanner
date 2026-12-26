"""Regression contracts for bounded portfolio export traversal and serialization."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from projectscanner import export_intelligence as exporter


class ExportCleanupTests(unittest.TestCase):
    def test_scan_counts_with_one_recursive_walk(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo"
            for filename in ("README.md", "src/a.py", ".hidden", ".git/objects/blob"):
                entry = repo / filename
                entry.parent.mkdir(parents=True, exist_ok=True)
                entry.write_text("fixture", encoding="utf-8")
            original = Path.rglob
            walks = []

            def count_walk(path, pattern):
                walks.append((path, pattern))
                return original(path, pattern)

            with (
                patch.object(Path, "rglob", count_walk),
                patch.object(exporter, "run", return_value=""),
            ):
                result = exporter.scan_repo(repo)
            self.assertEqual(result["file_count"], 3)
            self.assertEqual(result["dir_count"], 1)
            self.assertEqual(walks, [(repo, "*")])

    def test_export_preserves_json_encoding_and_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repos"
            out = Path(tmp) / "output"
            repo = root / "café"
            repo.mkdir(parents=True)
            (repo / "README.md").write_text("café", encoding="utf-8")
            for name in (".hidden", "_ARCHIVE"):
                (root / name).mkdir()
            with patch.object(exporter, "run", return_value=""):
                result = exporter.export_portfolio(root, out)
                explicit_result = exporter.export_portfolio(
                    root, Path(tmp) / "explicit", [repo.name, repo.name, "absent"]
                )
            self.assertEqual(result["repos"], 1)
            self.assertEqual(explicit_result["repos"], 1)
            bundle = out / repo.name
            expected = {
                "repo_analysis.json", "planning_contract.json", "chatgpt_context.json",
                "cleanup_recommendations.json", "docs_gap_report.md",
            }
            self.assertEqual({path.name for path in bundle.iterdir()}, expected)
            for path in [*bundle.glob("*.json"), out / "portfolio_index.json"]:
                raw = path.read_bytes()
                self.assertEqual(
                    raw,
                    (json.dumps(json.loads(raw), indent=2, sort_keys=True) + "\n").encode(),
                )
            context = json.loads((bundle / "chatgpt_context.json").read_bytes())
            self.assertEqual(context["repo"], repo.name)
            self.assertEqual(context["current_state"]["file_count"], 1)
            self.assertEqual(context["operator_guidance"]["safe_next_action"], "planning_reconciliation")

    def test_empty_portfolio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repos"
            root.mkdir()
            out = Path(tmp) / "output"
            result = exporter.export_portfolio(root, out)
            index = json.loads((out / "portfolio_index.json").read_bytes())
            self.assertEqual(result["repos"], 0)
            self.assertEqual(index["repos"], [])
            self.assertEqual(index["status_counts"], {"PASS": 0, "WARN": 0, "FAIL": 0})


if __name__ == "__main__":
    unittest.main()
