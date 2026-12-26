"""Behavior characterization for the isolated report generator refactor."""
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

default_module = Path(__file__).resolve().parents[1] / "src/core/projectscanner/report_generator.py"
if not default_module.is_file():
    default_module = Path(__file__).resolve().parents[1] / "candidate/report_generator.py"
module_path = Path(os.environ.get("REPORT_MODULE", str(default_module)))
spec = importlib.util.spec_from_file_location("report_under_test", module_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ReportGeneratorCharacterization(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.project = root / "my project"
        self.output = root / "output"
        self.project.mkdir()
        self.output.mkdir()
        self.analysis = {
            "src/a.py": {"language": ".py", "loc": 2},
            "root.txt": {"language": ".txt", "loc": 1},
            "src/b.PY": {"language": ".py", "loc": 4},
        }
        self.report = mod.ReportGenerator(self.project, self.analysis, self.output)

    def test_filenames_and_default_output(self):
        self.assertEqual(self.report.analysis_file, "project_analysis_my_project.json")
        self.assertEqual(self.report.context_file, "chatgpt_project_context_my_project.json")
        default = mod.ReportGenerator(self.project, {})
        self.assertEqual(default.output_dir, self.project.resolve())

    def test_loaders_missing(self):
        for loader in (self.report.load_existing_report, self.report.load_existing_chatgpt_context):
            self.assertEqual(loader(self.output / "missing.json"), {})

    def test_loaders_invalid_json(self):
        path = self.output / "bad.json"
        path.write_text("{", encoding="utf-8")
        for loader in (self.report.load_existing_report, self.report.load_existing_chatgpt_context):
            self.assertEqual(loader(path), {})

    def test_loaders_valid_json_preserve_value(self):
        path = self.output / "data.json"
        for value in ({"x": 1}, [1, 2], None):
            path.write_text(json.dumps(value), encoding="utf-8")
            for loader in (self.report.load_existing_report, self.report.load_existing_chatgpt_context):
                self.assertEqual(loader(path), value)

    def test_loaders_unreadable_directory(self):
        for loader in (self.report.load_existing_report, self.report.load_existing_chatgpt_context):
            self.assertEqual(loader(self.output), {})

    def test_save_report_merge_and_exact_format(self):
        path = self.output / self.report.analysis_file
        path.write_text(json.dumps({"old.py": {"loc": 7}, "src/a.py": {"loc": 99}}))
        expected = {"old.py": {"loc": 7}, **self.analysis}
        self.assertEqual(self.report.save_report(), expected)
        self.assertEqual(path.read_text(), json.dumps(expected, indent=4))

    def test_save_unwritable_output_returns_merge(self):
        report = mod.ReportGenerator(self.project, self.analysis, self.output / "missing")
        with self.assertLogs(mod.logger, level="ERROR"):
            self.assertEqual(report.save_report(), self.analysis)

    def test_context_merge_and_directory_chunks(self):
        path = self.output / self.report.context_file
        path.write_text(json.dumps({"custom": "keep", "num_files_analyzed": 0}))
        self.report.export_chatgpt_context()
        expected = {"custom": "keep", "num_files_analyzed": 3, "project_root": str(self.project), "analysis_details": self.analysis}
        self.assertEqual(json.loads(path.read_text()), expected)
        reports = self.output / "runtime/reports"
        self.assertEqual(json.loads((reports / "project_context_src.json").read_text()), {k: v for k, v in self.analysis.items() if k.startswith("src/")})
        self.assertEqual(json.loads((reports / "project_context__root_.json").read_text()), {"root.txt": self.analysis["root.txt"]})
        index = json.loads((reports / "project_context_index.json").read_text())
        self.assertEqual(index["total_files"], 3)
        self.assertEqual(index["chunks"], [{"path": "project_context_src.json", "file_count": 2}, {"path": "project_context__root_.json", "file_count": 1}])

    def test_language_chunks_lowercase_suffix(self):
        self.report.export_chatgpt_context(split_by="language")
        reports = self.output / "runtime/reports"
        self.assertEqual(set(json.loads((reports / "project_context_py.json").read_text())), {"src/a.py", "src/b.PY"})

    def test_none_chunk_order(self):
        self.report.export_chatgpt_context(split_by="none", max_files_per_chunk=2)
        reports = self.output / "runtime/reports"
        self.assertEqual(list(json.loads((reports / "project_context_chunk_1.json").read_text())), ["src/a.py", "root.txt"])
        self.assertEqual(list(json.loads((reports / "project_context_chunk_2.json").read_text())), ["src/b.PY"])

    def test_init_files_preserve_contents(self):
        directory = self.project / "src"
        directory.mkdir()
        self.report.generate_init_files()
        target = directory / "__init__.py"
        self.assertTrue(target.is_file())
        target.write_text("value = 1")
        self.report.generate_init_files(overwrite=False)
        self.report.generate_init_files(overwrite=True)
        self.assertEqual(target.read_text(), "value = 1")

    def test_bare_repo_metadata_success(self):
        outputs = iter([(0,"3"),(0,"2026-01-01"),(0,"master\nfeature\n\n")])
        self.report.export_bare_repo_metadata(lambda *_: next(outputs))
        payload = json.loads((self.output / "bare_repo_metadata.json").read_text())
        self.assertEqual((payload["commit_count"], payload["last_commit"], payload["branches"]), (3,"2026-01-01",["master","feature"]))

    def test_bare_repo_metadata_failure_fallback(self):
        self.report.export_bare_repo_metadata(lambda *_: (1,"untrusted"))
        payload = json.loads((self.output / "bare_repo_metadata.json").read_text())
        self.assertEqual((payload["commit_count"], payload["last_commit"], payload["branches"]), (0,"",[]))

    def test_invalid_encoding_falls_back(self):
        path = self.output / "bad-encoding.json"
        path.write_bytes(bytes([255]))
        self.assertEqual(self.report.load_existing_report(path), {})
        self.assertEqual(self.report.load_existing_chatgpt_context(path), {})

    def test_template_render_error_is_logged(self):
        class TemplateError(RuntimeError):
            pass

        class Template:
            def __init__(self, source):
                raise TemplateError("bad template")

        template = self.output / "bad-template.txt"
        template.write_text("bad")
        with (
            patch.dict(sys.modules, {"jinja2": types.SimpleNamespace(Template=Template, TemplateError=TemplateError)}),
            self.assertLogs(mod.logger, level="ERROR"),
        ):
            self.report.export_chatgpt_context(str(template), "render.txt")
        self.assertFalse((self.output / "render.txt").exists())

    def test_template_explicit_output(self):
        template = self.output / "template.txt"
        template.write_text("original")
        class Template:
            def __init__(self, source):
                self.source = source
            def render(self, *, context):
                return f"{self.source}:{context['num_files_analyzed']}"
        with patch.dict(sys.modules, {"jinja2": types.SimpleNamespace(Template=Template, TemplateError=ValueError)}):
            self.report.export_chatgpt_context(str(template), "render.txt")
        self.assertEqual((self.output / "render.txt").read_text(), "original:3")
        self.assertFalse((self.output / "runtime/reports").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
