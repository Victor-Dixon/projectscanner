import hashlib
import json
import subprocess

import pytest

from scripts.export_rag_corpus import export_repo


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo),
         "-c", "user.name=RAG Test",
         "-c", "user.email=test@example.invalid",
         *args],
        text=True,
    ).strip()


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "DreamOS"
    root.mkdir()
    git(root, "init", "-q")
    (root / "README.md").write_text("committed knowledge")
    git(root, "add", "README.md")
    git(root, "commit", "-qm", "Fixture")
    return root


def records(repo, tmp_path):
    output = tmp_path / "corpus.jsonl"
    export_repo(repo, output, "canonical_source", 1024)

    return {
        row["path"]: row
        for row in map(json.loads, output.read_text().splitlines())
    }


def test_committed_source(repo, tmp_path):
    row = records(repo, tmp_path)["README.md"]

    assert row["content"] == "committed knowledge"
    assert row["provenance"]["head"] == git(repo, "rev-parse", "HEAD")
    assert row["source_sha256"] == hashlib.sha256(
        b"committed knowledge"
    ).hexdigest()


def test_untracked_excluded(repo, tmp_path):
    (repo / "untracked.md").write_text("unapproved")
    assert "untracked.md" not in records(repo, tmp_path)


def test_external_symlink_excluded(repo, tmp_path):
    external = tmp_path / "external.md"
    external.write_text("external fixture")
    (repo / "linked.md").symlink_to(external)

    assert "linked.md" not in records(repo, tmp_path)


def test_dirty_tracked_bytes_excluded(repo, tmp_path):
    (repo / "README.md").write_text("modified")

    assert records(repo, tmp_path)["README.md"]["content"] == \
        "committed knowledge"


def test_staged_bytes_excluded(repo, tmp_path):
    (repo / "README.md").write_text("staged")
    git(repo, "add", "README.md")

    assert records(repo, tmp_path)["README.md"]["content"] == \
        "committed knowledge"


def test_committed_symlink_excluded(repo, tmp_path):
    external = tmp_path / "external.md"
    external.write_text("external fixture")
    (repo / "linked.md").symlink_to(external)

    git(repo, "add", "linked.md")
    git(repo, "commit", "-qm", "Symlink fixture")

    assert "linked.md" not in records(repo, tmp_path)


def test_missing_head_rejected(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    git(root, "init", "-q")

    with pytest.raises(ValueError, match="committed HEAD"):
        records(root, tmp_path)
