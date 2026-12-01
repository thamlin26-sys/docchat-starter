"""List files relative to the working directory."""
import os
from tools.safe import is_path_safe


def ls(path='.'):
    """Return sorted names or a readable error.

    >>> import tempfile
    >>> from pathlib import Path
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('z.txt').write_text('last')
    ...     _ = Path('a.txt').write_text('first')
    ...     print(ls())
    ...     print(ls('missing'))
    ...     os.chdir(previous)
    a.txt
    z.txt
    Cannot list folder
    >>> ls('../outside')
    'Unsafe path'
    """
    if not is_path_safe(path):
        return 'Unsafe path'
    try:
        return '\n'.join(sorted(os.listdir(path)))
    except OSError:
        return 'Cannot list folder'
