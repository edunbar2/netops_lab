"""Start the desktop window: python -m netops_labs.desktop"""

import sys

try:
    import PySide6  # noqa: F401
except ImportError as exc:  # pragma: no cover - used only when dependency is absent
    print(
        "PySide6 is required for the desktop window.\n"
        "Install it with: python3 -m pip install -r install/requirements-pyside6.txt\n"
        f"Import error: {exc}",
        file=sys.stderr,
    )
    raise

from netops_labs.desktop.app import main

if __name__ == "__main__":
    raise SystemExit(main())
