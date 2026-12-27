#!/usr/bin/env python3
"""Check that two copies of the desktop app look and act the same.

Runs the same tour of the window in both copies, then compares every widget's
text, size and font, the screenshots, and the requests sent to GNS3.

    python tests/compare_desktop.py --baseline ../baseline
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

sys.path[:0] = [str(folder) for folder in Path(__file__).resolve().parents[:2]]
from support.app_runner import load_catalog  # noqa: E402
from support.fake_gns3 import FakeGns3Server  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1]
FIRST_PORT = 38080
NOT_COPIED = shutil.ignore_patterns(
    ".git", ".venv", "build", "dist", "data", "generated_labs", "node_modules", "__pycache__", "*.local.json"
)


def run_tour(app_dir: Path, folder: Path) -> Tuple[List[Dict[str, Any]], List[Any], Dict[str, bytes]]:
    copy, output = folder / "app", folder / "output"
    for path in (copy, output):
        shutil.rmtree(path, ignore_errors=True)
    shutil.copytree(app_dir, copy, ignore=NOT_COPIED)
    output.mkdir()
    with FakeGns3Server(load_catalog(copy), with_consoles=True, first_port=FIRST_PORT) as server:
        completed = subprocess.run(
            [
                sys.executable,
                str(APP_DIR / "tests" / "support" / "desktop_tour.py"),
                str(copy),
                server.url,
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=600,
            env={**os.environ, "PYTHONHASHSEED": "0"},
        )
        if completed.returncode:
            raise SystemExit(f"The tour failed in {app_dir}:\n{completed.stdout}{completed.stderr[-3000:]}")
    steps = json.loads((output / "tour.json").read_text(encoding="utf-8"))
    pictures = {picture.name: picture.read_bytes() for picture in sorted(output.glob("*.png"))}
    return steps, server.requests, pictures


def widget_differences(expected: Any, actual: Any, where: str = "window") -> Iterator[str]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        where = f"{where}/{expected.get('kind', '')}"
        for key in expected.keys() | actual.keys():
            if key == "children":
                left, right = expected[key], actual[key]
                if len(left) != len(right):
                    yield f"{where}: {len(left)} children became {len(right)}"
                for number, (first, second) in enumerate(zip(left, right)):
                    yield from widget_differences(first, second, f"{where}[{number}]")
            elif expected.get(key) != actual.get(key):
                yield f"{where} {key}: {str(expected.get(key))[:160]!r} became {str(actual.get(key))[:160]!r}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that two copies of the desktop app look and act the same.")
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--current", type=Path, default=APP_DIR)
    parser.add_argument("--keep", type=Path, help="Save the recordings and screenshots in this new folder.")
    options = parser.parse_args()

    with tempfile.TemporaryDirectory() as temporary:
        # Both tours use the same folder and ports, because both appear on screen.
        folder = Path(temporary)
        before, before_requests, before_pictures = run_tour(options.baseline, folder)
        after, after_requests, after_pictures = run_tour(options.current, folder)
        if options.keep:
            for name, pictures in (("before", before_pictures), ("after", after_pictures)):
                (options.keep / name).mkdir(parents=True)
                for picture, content in pictures.items():
                    (options.keep / name / picture).write_bytes(content)

        problems = []
        if before_requests != after_requests:
            problems.append("GNS3 requests")
        if [step["step"] for step in before] != [step["step"] for step in after]:
            problems.append("steps")
        for first, second in zip(before, after):
            found = [key for key in ("status", "messages") if first[key] != second[key]]
            found += list(widget_differences(first["window"], second["window"]))
            problems += [f"{first['step']}: {item}" for item in found[:5]]
        problems += [
            f"screenshot {name}" for name in before_pictures if before_pictures[name] != after_pictures.get(name)
        ]
    for item in problems[:60]:
        print(f"CHANGED {item}")
    print(
        f"{len(before)} steps, {len(before_pictures)} screenshots and {len(before_requests)} GNS3 requests compared, "
        f"{len(problems)} differences."
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
