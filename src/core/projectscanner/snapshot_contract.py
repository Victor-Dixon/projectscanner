"""Versioned snapshot contract for CI ingest and history analysis."""

from __future__ import annotations

from typing import Any

ANALYSIS_SCHEMA_VERSION = "1.0"
METADATA_SCHEMA_VERSION = "1.0"


class SnapshotValidationError(ValueError):
    """Raised when snapshot metadata or analysis fails contract validation."""


def build_snapshot_analysis(analysis: dict[str, Any]) -> dict[str, Any]:
    """Convert scanner analysis into ingest-compatible ``analysis.json``."""
    files: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for path, data in analysis.items():
        if path.startswith("__") and path.endswith("__"):
            continue
        if not isinstance(data, dict):
            continue

        functions = data.get("functions", [])
        classes = data.get("classes", [])
        files.append(
            {
                "path": path,
                "language": data.get("language", ""),
                "hash": data.get("hash", ""),
                "functions": len(functions) if isinstance(functions, list) else int(functions or 0),
                "classes": len(classes) if isinstance(classes, list) else int(classes or 0),
                "loc": data.get("loc", data.get("complexity", 0)),
            }
        )

        lint = data.get("lint", [])
        if isinstance(lint, list):
            for item in lint:
                if not isinstance(item, dict):
                    continue
                issues.append(
                    {
                        "rule": item.get("rule", "lint"),
                        "severity": item.get("severity", "info"),
                        "file_path": path,
                        "message": item.get("message", str(item)),
                        "line_start": item.get("line_start", item.get("line", 0)),
                    }
                )

    return {
        "schema_version": ANALYSIS_SCHEMA_VERSION,
        "total_files": len(files),
        "files": files,
        "issues": issues,
    }


def _validate_schema_version(data: dict[str, Any], expected: str, label: str) -> None:
    version = data.get("schema_version")
    if version != expected:
        raise SnapshotValidationError(
            f"{label}.schema_version must equal supported version {expected!r}"
        )


def validate_metadata_payload(data: Any) -> None:
    if not isinstance(data, dict):
        raise SnapshotValidationError("metadata must be a JSON object")
    _validate_schema_version(data, METADATA_SCHEMA_VERSION, "metadata")
    if "commit_sha" not in data:
        raise SnapshotValidationError("metadata missing required field: commit_sha")
    if not isinstance(data["commit_sha"], str) or not data["commit_sha"].strip():
        raise SnapshotValidationError("metadata.commit_sha must be a non-empty string")


def validate_analysis_payload(data: Any) -> None:
    if not isinstance(data, dict):
        raise SnapshotValidationError("analysis must be a JSON object")
    _validate_schema_version(data, ANALYSIS_SCHEMA_VERSION, "analysis")
    if "files" not in data:
        raise SnapshotValidationError("analysis missing required field: files")
    if not isinstance(data["files"], list):
        raise SnapshotValidationError("analysis.files must be an array")
    seen_paths: set[str] = set()
    for index, entry in enumerate(data["files"]):
        if not isinstance(entry, dict):
            raise SnapshotValidationError(f"analysis.files[{index}] must be an object")
        if "path" not in entry:
            raise SnapshotValidationError(f"analysis.files[{index}] missing required field: path")
        path = entry["path"]
        if not isinstance(path, str) or not path.strip():
            raise SnapshotValidationError(f"analysis.files[{index}].path must be a non-empty string")
        if path in seen_paths:
            raise SnapshotValidationError(f"analysis.files[{index}].path must be unique")
        seen_paths.add(path)
    if "total_files" in data:
        total_files = data["total_files"]
        if not isinstance(total_files, int) or isinstance(total_files, bool):
            raise SnapshotValidationError("analysis.total_files must be an integer")
        if total_files != len(data["files"]):
            raise SnapshotValidationError(
                "analysis.total_files must equal the number of analysis.files entries"
            )
    issues = data.get("issues", [])
    if not isinstance(issues, list):
        raise SnapshotValidationError("analysis.issues must be an array when present")
    for index, issue in enumerate(issues):
        if not isinstance(issue, dict):
            raise SnapshotValidationError(f"analysis.issues[{index}] must be an object")
        rule = issue.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            raise SnapshotValidationError(f"analysis.issues[{index}].rule must be a non-empty string")
