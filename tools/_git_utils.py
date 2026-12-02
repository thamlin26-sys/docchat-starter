"""Git working tree checks, commits, and unified diff patching."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import git

from tools.safe import is_path_safe


def get_repo_root(cwd: Path | None = None) -> Path:
    """Return the Git working tree root if cwd is at the root; else raise RuntimeError."""
    base = (cwd or Path.cwd()).resolve()
    try:
        repo = git.Repo(base)
    except (git.exc.InvalidGitRepositoryError, git.exc.NoSuchPathError) as exc:
        raise RuntimeError(f"Not a Git working tree: {base}") from exc

    top = Path(repo.git.rev_parse("--show-toplevel").strip()).resolve()
    if top != base:
        raise RuntimeError(f"Current folder {base} is not the Git working tree root ({top}).")
    return top


def resolve_safe_rel_path(repo_root: Path, rel_path: str) -> Path:
    """Validate rel_path via is_path_safe and ensure it resolves inside repo_root."""
    if not is_path_safe(rel_path):
        raise ValueError("Unsafe path")
    root_resolved = repo_root.resolve()
    target = (root_resolved / rel_path).resolve()
    if target == root_resolved or root_resolved not in target.parents:
        raise ValueError("Unsafe path")
    return target


def _normalize_patch_path(header: str) -> str:
    """Extract and normalize 'a/...' or 'b/...' header path."""
    raw = header.strip().split("\t", 1)[0].strip()
    if raw.startswith(("a/", "b/")):
        raw = raw[2:]
    return PurePosixPath(raw.replace("\\", "/")).as_posix()


def validate_diff(diff_text: str, rel_path: str) -> None:
    """Verify diff targets only rel_path and does not create, delete, or rename files."""
    if not isinstance(diff_text, str) or not diff_text.strip():
        raise ValueError("Empty diff")

    expected = PurePosixPath(str(rel_path).replace("\\", "/")).as_posix()
    if not is_path_safe(expected):
        raise ValueError("Unsafe path")

    saw_old = False
    saw_new = False
    for line in diff_text.splitlines():
        if line.startswith(
            ("new file mode", "deleted file mode", "rename from ", "rename to ", "copy from ", "copy to ")
        ):
            raise ValueError("Unsupported diff operation")
        if line.startswith("--- "):
            raw_old = line[4:].strip().split("\t", 1)[0].strip()
            if raw_old == "/dev/null":
                raise ValueError("File creation/deletion patches are not supported")
            norm_old = _normalize_patch_path(raw_old)
            if not is_path_safe(norm_old) or norm_old != expected:
                raise ValueError(f"Patch header '{norm_old}' does not match '{expected}'")
            saw_old = True
        elif line.startswith("+++ "):
            raw_new = line[4:].strip().split("\t", 1)[0].strip()
            if raw_new == "/dev/null":
                raise ValueError("File creation/deletion patches are not supported")
            norm_new = _normalize_patch_path(raw_new)
            if not is_path_safe(norm_new) or norm_new != expected:
                raise ValueError(f"Patch header '{norm_new}' does not match '{expected}'")
            saw_new = True

    if not (saw_old and saw_new):
        raise ValueError("Invalid unified diff headers")


def apply_diff_to_existing_file(repo_root: Path, rel_path: str, diff_text: str) -> str:
    """Validate and apply a unified diff to an existing UTF-8 file, returning updated text."""
    target = resolve_safe_rel_path(repo_root, rel_path)
    if not target.is_file():
        raise FileNotFoundError(f"File not found for patch: {rel_path}")

    validate_diff(diff_text, rel_path)
    original_bytes = target.read_bytes()
    original_bytes.decode("utf-8")

    norm_rel = PurePosixPath(str(rel_path).replace("\\", "/")).as_posix()
    patch_str = diff_text if diff_text.endswith("\n") else diff_text + "\n"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_root = Path(tmpdir)
        tmp_repo = git.Repo.init(tmp_root)
        tmp_file = tmp_root / norm_rel
        tmp_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_file.write_bytes(original_bytes)
        tmp_repo.index.add([norm_rel])
        tmp_repo.index.commit("base")

        patch_file = tmp_root / "patch.diff"
        patch_file.write_text(patch_str, encoding="utf-8")

        check = subprocess.run(
            ["git", "apply", "--check", "--whitespace=nowarn", str(patch_file)],
            cwd=tmp_root,
            capture_output=True,
            text=True,
        )
        if check.returncode != 0:
            raise ValueError((check.stderr or check.stdout or "Patch check failed").strip())

        applied = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(patch_file)],
            cwd=tmp_root,
            capture_output=True,
            text=True,
        )
        if applied.returncode != 0:
            raise ValueError((applied.stderr or applied.stdout or "Patch apply failed").strip())

        return tmp_file.read_text(encoding="utf-8")


def stage_and_commit(repo_root: Path, rel_paths: list[str], commit_message: str) -> None:
    """Stage changed/deleted paths and commit once with '[docchat] <commit_message>'."""
    repo = git.Repo(repo_root)
    existing = []
    removed = []
    for rel in rel_paths:
        norm = PurePosixPath(str(rel).replace("\\", "/")).as_posix()
        if (repo_root / norm).exists():
            existing.append(norm)
        else:
            removed.append(norm)
    if existing:
        repo.index.add(existing)
    if removed:
        repo.index.remove(removed, ignore_unmatch=True)
    repo.index.commit(f"[docchat] {commit_message}")