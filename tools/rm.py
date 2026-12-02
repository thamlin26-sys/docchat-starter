"""Delete files matching a path or glob pattern and commit the deletion."""

from __future__ import annotations

import glob
from pathlib import Path

from tools._git_utils import get_repo_root, stage_and_commit
from tools.safe import is_path_safe


def rm(path):
    """Delete files matching path/glob and commit with '[docchat] rm <path>'; no-op on empty match."""
    if not is_path_safe(path):
        return "Unsafe path"

    repo_root = get_repo_root()
    root_resolved = repo_root.resolve()
    matches: list[Path] = []

    for match_str in sorted(glob.glob(str(root_resolved / path), recursive=True)):
        candidate = Path(match_str).resolve()
        if candidate == root_resolved or root_resolved not in candidate.parents:
            return "Unsafe path"
        if candidate.is_file():
            matches.append(candidate)

    if not matches:
        return f"No files matched {path}"

    deleted_rels = [m.relative_to(root_resolved).as_posix() for m in matches]
    for m in matches:
        m.unlink()

    stage_and_commit(repo_root, deleted_rels, f"rm {path}")
    return f"Removed {', '.join(deleted_rels)}"