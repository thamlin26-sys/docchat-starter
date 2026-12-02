from __future__ import annotations

import doctest
import importlib
from pathlib import Path, PurePosixPath
import subprocess
from typing import Any


def _repo_root() -> Path:
    """Return the Git repository root if inside one, otherwise the current working directory."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if out:
            return Path(out).resolve()
    except Exception:
        pass
    return Path.cwd().resolve()


def _is_path_safe(path: str, root: Path) -> bool:
    """Reject empty, absolute, traversal, or out-of-repo paths."""
    if not path or not isinstance(path, str):
        return False
    if "\x00" in path:
        return False
    if path.startswith(("/", "\\")):
        return False
    # Reject Windows-style drive prefixes like "C:" or "C:/"
    if len(path) >= 2 and path[1] == ":" and path[0].isalpha():
        return False

    posix_parts = PurePosixPath(path.replace("\\", "/")).parts
    if ".." in posix_parts:
        return False

    target = (root / path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return False
    return True


def _apply_unified_diff(original: str, diff_text: str) -> str:
    """Apply a basic unified diff to original text."""
    orig_lines = original.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    result: list[str] = []
    orig_idx = 0
    i = 0

    while i < len(diff_lines):
        line = diff_lines[i]
        if line.startswith(("---", "+++")):
            i += 1
            continue
        if line.startswith("@@"):
            # Parse @@ -old_start,old_count +new_start,new_count @@
            header_parts = line.split("@@")[1].strip().split()
            old_range = header_parts[0][1:]
            old_start = int(old_range.split(",")[0])
            target_idx = max(old_start - 1, 0)
            while orig_idx < target_idx and orig_idx < len(orig_lines):
                result.append(orig_lines[orig_idx])
                orig_idx += 1
            i += 1
            while i < len(diff_lines) and not diff_lines[i].startswith(("@@", "---", "+++")):
                hunk_line = diff_lines[i]
                if hunk_line.startswith(" "):
                    if orig_idx < len(orig_lines):
                        result.append(orig_lines[orig_idx])
                        orig_idx += 1
                elif hunk_line.startswith("-"):
                    if orig_idx < len(orig_lines):
                        orig_idx += 1
                elif hunk_line.startswith("+"):
                    result.append(hunk_line[1:])
                i += 1
            continue
        i += 1

    while orig_idx < len(orig_lines):
        result.append(orig_lines[orig_idx])
        orig_idx += 1

    return "".join(result)


def _run_py_doctests(target_file: Path) -> str:
    """Run doctests on a Python file and return a readable summary."""
    try:
        runner = doctest.DocTestRunner(verbose=False)
        parser = doctest.DocTestParser()
        source = target_file.read_text(encoding="utf-8")
        test = parser.get_doctest(
            source,
            globs={"__name__": "__main__"},
            name=target_file.stem,
            filename=str(target_file),
            lineno=0,
        )
        failures, attempted = runner.run(test)
        return f"{target_file.name}: {attempted - failures}/{attempted} doctests passed"
    except Exception as exc:
        return f"{target_file.name}: doctest error: {exc}"


def _commit_with_prefix(root: Path, rel_path: str, commit_message: str) -> str:
    """Stage rel_path and commit with [docchat] prefix."""
    msg = commit_message.strip() or f"update {rel_path}"
    if not msg.startswith("[docchat]"):
        msg = f"[docchat] {msg}"

    subprocess.run(["git", "add", "--", rel_path], cwd=root, check=True)
    # Only commit if there are staged changes
    diff_check = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=root,
    )
    if diff_check.returncode != 0:
        subprocess.run(["git", "commit", "-m", msg], cwd=root, check=True)
    return msg


def write_file(
    path: str,
    contents: str = "",
    commit_message: str = "",
    diff: str | None = None,
) -> dict[str, Any]:
    """Write or patch a file inside the repository, commit with [docchat], and run doctests for .py files.

    >>> _is_path_safe("one.txt", Path("/tmp/repo"))
    True
    >>> _is_path_safe("../outside.txt", Path("/tmp/repo"))
    False
    >>> _is_path_safe("/etc/passwd", Path("/tmp/repo"))
    False
    """
    root = _repo_root()
    if not _is_path_safe(path, root):
        raise ValueError(f"Unsafe path rejected: {path!r}")

    # Prefer delegating to tools.write_files if available
    try:
        wf_mod = importlib.import_module("tools.write_files")
        batch_fn = getattr(wf_mod, "write_files", None)
        if callable(batch_fn):
            item: dict[str, Any] = {"path": path, "contents": contents}
            if diff is not None:
                item["diff"] = diff
            return batch_fn([item], commit_message=commit_message)
    except ImportError:
        pass

    target = (root / path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    if diff is not None:
        existing = target.read_text(encoding="utf-8") if target.exists() else ""
        final_text = _apply_unified_diff(existing, diff)
    else:
        final_text = contents

    target.write_text(final_text, encoding="utf-8")
    applied_commit = _commit_with_prefix(root, path, commit_message)

    result: dict[str, Any] = {
        "status": "ok",
        "path": path,
        "commit_message": applied_commit,
    }
    if target.suffix == ".py":
        result["doctests"] = _run_py_doctests(target)
    return result


TOOL_SPEC = {
    "type": "function",
    "function": {
        "name": "write_file",
        "description": (
            "Write UTF-8 text or apply a unified diff to a file inside the repository, "
            "commit changes with a [docchat] prefix, and run doctests for Python files."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path to the file inside the repository.",
                },
                "contents": {
                    "type": "string",
                    "description": "Full UTF-8 file contents to write.",
                },
                "commit_message": {
                    "type": "string",
                    "description": "Short description for the Git commit.",
                },
                "diff": {
                    "type": "string",
                    "description": "Optional unified diff to apply instead of replacing full contents.",
                },
            },
            "required": ["path", "contents", "commit_message"],
        },
    },
}