"""Read text files relative to the working directory."""
from pathlib import Path
from tools.safe import is_path_safe


def cat(path):
    r"""Return all UTF-8 text or a readable error.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('notes.txt').write_text('Café\nBring a laptop.', encoding='utf-8')
    ...     print(cat('notes.txt'))
    ...     print(cat('missing.txt'))
    ...     _ = Path('binary.txt').write_bytes(bytes([255]))
    ...     print(cat('binary.txt'))
    ...     os.chdir(previous)
    Café
    Bring a laptop.
    Cannot read file
    Cannot read file
    >>> cat('../outside')
    'Unsafe path'
    """
    if not is_path_safe(path):
        return 'Unsafe path'
    try:
        return Path(path).read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return 'Cannot read file'
