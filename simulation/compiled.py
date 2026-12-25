"""Where Numba keeps compiled code, so that only the first start after a change has to compile.

Numba itself watches only the file that a function is in. After a change to `config.py` it would
silently keep running old rules (D-008). Here every version of the code has its own folder, named
after the contents of all files that hold compiled functions or the numbers built into them.

This must run before the first `@njit(cache=True)`: `simulation/__init__.py` sees to that.
"""

import hashlib
import shutil
from pathlib import Path

import numba
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ("simulation", "environment", "agents", "training")


def fingerprint(root: Path = ROOT) -> str:
    """The same for the same code, and different after any change to it."""
    digest = hashlib.blake2b(np.__version__.encode(), digest_size=8)
    for path in sorted(path for name in PACKAGES for path in (root / name).glob("*.py")):
        digest.update(path.name.encode() + path.read_bytes())
    return digest.hexdigest()


folder = ROOT / ".compiled" / fingerprint()
if not folder.exists():  # the code has changed, so nothing compiled before is of use
    shutil.rmtree(folder.parent, ignore_errors=True)
numba.config.CACHE_DIR = str(folder)
