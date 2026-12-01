"""Shared path check for file tools."""
from pathlib import Path


def is_path_safe(path):
    """Allow relative paths that stay within the current folder.

    >>> is_path_safe('notes.txt')
    True
    >>> is_path_safe('docs/../outside')
    False
    >>> is_path_safe('/etc/passwd')
    False
    >>> is_path_safe('version..txt')
    True
    """
    candidate = Path(path)
    return (not candidate.is_absolute()
            and '..' not in candidate.parts
            and candidate.resolve().is_relative_to(Path.cwd().resolve()))
