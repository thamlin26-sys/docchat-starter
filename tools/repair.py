"""Repair loop for failing doctests that ensures original doctests remain unchanged."""

from __future__ import annotations

import ast
import doctest
from pathlib import Path
import subprocess
import sys

from tools._git_utils import get_repo_root, resolve_safe_rel_path
from tools.safe import is_path_safe


def _extract_doctest_examples(source_text: str) -> list[tuple[str, str]]:
    """Extract (source, want) pairs from module, class, and function docstrings using ast."""
    tree = ast.parse(source_text)
    docstrings: list[str] = []

    mod_doc = ast.get_docstring(tree)
    if mod_doc:
        docstrings.append(mod_doc)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node)
            if doc and doc not in docstrings:
                docstrings.append(doc)

    parser = doctest.DocTestParser()
    pairs: list[tuple[str, str]] = []
    for doc in docstrings:
        for example in parser.get_examples(doc):
            pairs.append((example.source.strip(), example.want.strip()))
    return pairs


def _run_doctest(repo_root: Path, target: Path) -> subprocess.CompletedProcess[str]:
    """Run verbose doctests in repo_root."""
    return subprocess.run(
        [sys.executable, "-m", "doctest", "--verbose", str(target)],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )


def repair(chat, path, max_rounds=5):
    """Attempt to fix failing doctests in path using chat while preserving original doctests."""
    if not is_path_safe(path):
        raise ValueError("Unsafe path")

    repo_root = get_repo_root()
    target = resolve_safe_rel_path(repo_root, path)
    rel_path = target.relative_to(repo_root).as_posix()

    proc = _run_doctest(repo_root, target)
    if proc.returncode == 0:
        return True

    if max_rounds <= 0:
        return False

    original_text = target.read_text(encoding="utf-8")
    original_examples = _extract_doctest_examples(original_text)
    report = (proc.stdout or "") + (proc.stderr or "")

    for _ in range(max_rounds):
        before_attempt = target.read_text(encoding="utf-8")
        chat.send_message(
            f"Fix the failing doctests in {rel_path} without modifying or removing existing "
            f"doctest examples or their expected outputs.\n\nDoctest report:\n{report}"
        )
        after_attempt = target.read_text(encoding="utf-8")

        try:
            current_examples = _extract_doctest_examples(after_attempt)
        except SyntaxError:
            target.write_text(before_attempt, encoding="utf-8")
            return False

        for example in original_examples:
            if example not in current_examples:
                target.write_text(before_attempt, encoding="utf-8")
                return False

        proc = _run_doctest(repo_root, target)
        if proc.returncode == 0:
            return True

        report = (proc.stdout or "") + (proc.stderr or "")

    return False