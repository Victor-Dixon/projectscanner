"""
MODULE: report_generator
ARCHITECTURE PATTERN: Report persistence and formatting
LEARNING OBJECTIVES: Preserve report schemas and reuse JSON loading
AGENTIC INSTRUCTIONS: Keep output names and existing report merge behavior stable
"""

import datetime as dt
import json
import logging
import re
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger(__name__)


# Concept: Reports and contexts both reuse cached JSON values.
# Trade-off: Preserve the existing empty fallback for unreadable or invalid cache files.
# Execution: Read JSON once through the shared loader, retaining its original value type.
def _load_json_or_empty(path: Path) -> dict:
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError, RecursionError):
            return {}
    return {}


class ReportGenerator:
    """SSOT report and context export helpers."""

    def __init__(self, project_root: Path, analysis: dict[str, dict], output_dir: Path | None = None):
        self.project_root = Path(project_root).resolve()
        self.output_dir = Path(output_dir).resolve() if output_dir else self.project_root
        self.analysis = analysis
        name = re.sub(r"[^A-Za-z0-9_.-]", "_", self.project_root.name)
        self.analysis_file = f"project_analysis_{name}.json"
        self.context_file = f"chatgpt_project_context_{name}.json"

    # Concept: Recover previously saved analysis.
    # Trade-off: Keep the public loader as a compatibility boundary.
    # Execution: Delegate cache loading to the shared helper.
    def load_existing_report(self, report_path: Path) -> dict:
        return _load_json_or_empty(report_path)

    # Concept: Combine prior and current analyses.
    # Trade-off: Current values take precedence; write errors are logged.
    # Execution: Merge mappings and persist the project-specific report.
    def save_report(self) -> dict[str, dict]:
        report_path = self.output_dir / self.analysis_file
        existing_report = self.load_existing_report(report_path)
        merged = {**existing_report, **self.analysis}
        try:
            with report_path.open("w", encoding="utf-8") as f:
                json.dump(merged, f, indent=4)
            logger.info("✅ Merged analysis saved to: %s", report_path)
        except (OSError, TypeError, ValueError, OverflowError, RecursionError) as exc:
            logger.error("❌ Error writing analysis report: %s", exc)
        return merged

    # Concept: Maintain Python package markers for analyzed source.
    # Trade-off: Preserve existing file contents even when overwrite is enabled.
    # Execution: Touch the parent package marker for each eligible Python file.
    def generate_init_files(self, overwrite: bool = True):
        for file, result in self.analysis.items():
            if result.get("language") != ".py":
                continue
            path = self.project_root / file
            if path.name == "__init__.py":
                continue
            init_file = path.parent / "__init__.py"
            if init_file.exists() and not overwrite:
                continue
            try:
                init_file.touch(exist_ok=True)
            except OSError as exc:
                logger.error("❌ Could not create %s: %s", init_file, exc)

    # Concept: Report metadata for repositories without a working tree.
    # Trade-off: Fall back to empty values when Git commands fail.
    # Execution: Collect commit count, last commit and branches through the caller-provided Git runner.
    def export_bare_repo_metadata(self, run_git: Callable[..., tuple[int, str]]) -> None:
        code1, commit_count = run_git(self.project_root, "rev-list", "--count", "--all")
        code2, last_commit = run_git(self.project_root, "log", "-1", "--format=%ci")
        code3, branches = run_git(self.project_root, "for-each-ref", "refs/heads", "--format=%(refname:short)")
        payload = {
            "type": "bare_repo_metadata",
            "project_root": str(self.project_root),
            "generated_at": str(dt.datetime.now()),
            "commit_count": int(commit_count) if code1 == 0 and commit_count.isdigit() else 0,
            "last_commit": last_commit if code2 == 0 else "",
            "branches": [line for line in branches.splitlines() if line.strip()] if code3 == 0 else [],
            "note": "Bare repository detected. No working tree source files were scanned.",
        }
        out = self.output_dir / "bare_repo_metadata.json"
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Concept: Recover previously saved context.
    # Trade-off: Keep the public loader as a compatibility boundary.
    # Execution: Delegate cache loading to the shared helper.
    def load_existing_chatgpt_context(self, context_path: Path) -> dict:
        return _load_json_or_empty(context_path)

    # Concept: Export context as merged JSON or an optional template.
    # Trade-off: Keep JSON chunking separate from template rendering.
    # Execution: Write the selected format using the existing context schema.
    def export_chatgpt_context(
        self,
        template_path: str | None = None,
        output_path: str | None = None,
        split_by: str = "directory",
        max_files_per_chunk: int = 100,
    ):
        context_path = self.output_dir / (output_path or self.context_file)
        if template_path is None:
            existing_context = self.load_existing_chatgpt_context(context_path)
            payload = {
                "project_root": str(self.project_root),
                "num_files_analyzed": len(self.analysis),
                "analysis_details": self.analysis,
            }
            merged = {**existing_context, **payload}
            context_path.write_text(json.dumps(merged, indent=4), encoding="utf-8")
            self._export_context_chunks(split_by=split_by, max_files_per_chunk=max_files_per_chunk)
            return

        self._render_template_context(template_path, context_path, output_path)

    # Concept: Keep optional template rendering out of the JSON export path.
    # Trade-off: Preserve the optional Jinja2 dependency and existing error logging.
    # Execution: Render the same context mapping to the already resolved output path.
    def _render_template_context(
        self, template_path: str, context_path: Path, output_path: str | None
    ) -> None:
        try:
            from jinja2 import Template, TemplateError
        except ImportError:
            logger.error("⚠️ Jinja2 not installed. Run `pip install jinja2` and re-try.")
            return
        try:
            template_content = Path(template_path).read_text(encoding="utf-8")
            t = Template(template_content)
            context_dict = {
                "project_root": str(self.project_root),
                "analysis": self.analysis,
                "num_files_analyzed": len(self.analysis),
            }
            rendered = t.render(context=context_dict)
            context_path.write_text(rendered, encoding="utf-8")
            logger.info("✅ Rendered ChatGPT context to: %s", output_path)
        except (OSError, ValueError, TypeError, TemplateError, RecursionError) as exc:
            logger.error("❌ Error rendering Jinja template: %s", exc)

    # Concept: Group analysis into bounded report files and an index.
    # Trade-off: Retain existing grouping and insertion order.
    # Execution: Write each chunk and its file count to the runtime report directory.
    def _export_context_chunks(self, split_by: str = "directory", max_files_per_chunk: int = 100) -> None:
        reports_dir = self.output_dir / "runtime" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        items = list(self.analysis.items())

        if split_by == "none":
            chunks = [(f"project_context_chunk_{i // max_files_per_chunk + 1}.json", dict(items[i:i + max_files_per_chunk]))
                      for i in range(0, len(items), max_files_per_chunk)]
        else:
            grouped: dict[str, dict] = {}
            for path, data in self.analysis.items():
                key = Path(path).suffix.lower().lstrip(".") if split_by == "language" else (Path(path).parts[0] if len(Path(path).parts) > 1 else "_root_")
                grouped.setdefault(key, {})[path] = data
            chunks = [(f"project_context_{k}.json", v) for k, v in grouped.items()]

        index: list[dict] = []
        for filename, payload in chunks:
            (reports_dir / filename).write_text(json.dumps(payload, indent=2), encoding="utf-8")
            index.append({"path": filename, "file_count": len(payload)})

        (reports_dir / "project_context_index.json").write_text(
            json.dumps({"chunks": index, "total_files": len(self.analysis), "generated_at": str(dt.datetime.now())}, indent=2),
            encoding="utf-8",
        )
