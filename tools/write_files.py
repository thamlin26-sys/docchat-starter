"""Write or patch multiple UTF-8 files in one commit and report Python doctests."""

from __future__ import annotations

from pathlib import Path

from tools._git_utils import (
    apply_diff_to_existing_file,
    get_repo_root,
    resolve_safe_rel_path,
    stage_and_commit,
)
from tools.doctests import doctests
from tools.safe import is_path_safe


def write_files(files, commit_message):
    """Validate all entries first, write/patch UTF-8 files, commit once, return .py doctests."""
    if not isinstance(files, list) or not files:
        raise ValueError("files must be a non-empty list")

    repo_root = get_repo_root()
    staged: list[tuple[str, Path, str]] = []

    for entry in files:
        if not isinstance(entry, dict) or "path" not in entry:
            raise ValueError("Each file entry must include path")
        rel_path = entry["path"]
        if not is_path_safe(rel_path):
            raise ValueError("Unsafe path")
        target = resolve_safe_rel_path(repo_root, rel_path)

        has_diff = "diff" in entry and entry["diff"] is not None
        has_contents = "contents" in entry and entry["contents"] is not None

        if has_diff:
            new_text = apply_diff_to_existing_file(repo_root, rel_path, entry["diff"])
        elif has_contents:
            new_text = str(entry["contents"])
        else:
            raise ValueError(f"Missing contents or diff for {rel_path}")

        staged.append((rel_path, target, new_text))

    for _, target, new_text in staged:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new_text, encoding="utf-8")

    stage_and_commit(repo_root, [rel_path for rel_path, _, _ in staged], commit_message)

    reports = {}
    for rel_path, target, _ in staged:
        if target.suffix == ".py":
            reports[rel_path] = doctests(rel_path)
    return reports