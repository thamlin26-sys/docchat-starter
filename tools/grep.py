"""Search UTF-8 files using a regex and a filename glob."""
import glob
import re
from pathlib import Path
from tools.safe import is_path_safe


def grep(regex, path):
    r"""Return every matching line, preserving duplicates across files.

    >>> import os, tempfile
    >>> previous = os.getcwd()
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     os.chdir(folder)
    ...     _ = Path('one.txt').write_text('apple\npear\napple\n')
    ...     _ = Path('two.txt').write_text('apple\n')
    ...     print(grep('^apple$', '*.txt'))
    ...     print(repr(grep('missing', '*.txt')))
    ...     print(repr(grep('apple', '*.csv')))
    ...     _ = Path('bad.bin').write_bytes(bytes([255]))
    ...     print(repr(grep('apple', '*.bin')))
    ...     Path('escape.txt').symlink_to(Path(previous) / 'README.md')
    ...     print(repr(grep('missing', '*.txt')))
    ...     os.chdir(previous)
    apple
    apple
    apple
    ''
    ''
    ''
    ''
    >>> grep('anything', '../outside')
    'Unsafe path'
    """
    if not is_path_safe(path):
        return 'Unsafe path'
    matches = []
    for name in sorted(glob.glob(path)):
        if not is_path_safe(name):
            continue
        try:
            lines = Path(name).read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError):
            continue
        matches.extend(line for line in lines if re.search(regex, line))
    return '\n'.join(matches)
