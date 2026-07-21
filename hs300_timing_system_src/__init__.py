"""Package bootstrap for the hs300_timing_system_src project."""

from __future__ import annotations

import sys
from pathlib import Path


_PACKAGE_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _PACKAGE_DIR.parent

# Expose the repository root as part of this package namespace so the
# existing layer directories can be imported as subpackages.
if str(_PROJECT_ROOT) not in __path__:
    __path__.append(str(_PROJECT_ROOT))

# Keep backward compatibility for any remaining external references.
sys.modules.setdefault("hs300_timing_system", sys.modules[__name__])


def get_project_root() -> Path:
    """Return the repository root directory."""

    return _PROJECT_ROOT
