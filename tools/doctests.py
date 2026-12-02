"""Run verbose doctests on a Python file and return combined output."""

from __future__ import annotations

import subprocess
import sys

from tools._git_utils import get_repo_root, resolve_safe_rel_path
from tools.safe import is_path_safe


def doctests(path):
    """Run verbose doctests on path and return stdout/stderr, including failures."""
    if not is_path_safe(path):
        return "Unsafe path"
    repo_root = get_repo_root()
    target = resolve_safe_rel_path(repo_root, path)
    proc = subprocess.run(
        [sys.executable, "-m", "doctest", "--verbose", str(target)],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    return (proc.stdout or "") + (proc.stderr or "")