"""Map a working directory onto an ActivityWatch project name."""

import os
import subprocess
from functools import lru_cache

# Working directories repeat constantly, so caching the git lookup keeps the
# steady state free of subprocess calls.
_CACHE_SIZE = 512

_GIT_TIMEOUT = 2.0


@lru_cache(maxsize=_CACHE_SIZE)
def resolve(path: str) -> str:
    """Return the project name for a working directory.

    Inside a git repository this is the repository root's name, so work in any
    subdirectory rolls up into one project. Outside git the directory's own name
    is used instead.
    """
    root = _git_root(path)
    if root is None:
        return os.path.basename(path.rstrip("/")) or "/"
    return os.path.basename(root)


def _git_root(path: str) -> str | None:
    """Return the repository root containing a path, or None if there is none."""
    try:
        result = subprocess.run(
            ["git", "-C", path, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT,
            check=False,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None

    if result.returncode != 0:
        return None

    return result.stdout.strip() or None
