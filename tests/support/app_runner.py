"""Runs the command line the way a user would, whichever layout the app has."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from netops_labs.catalog.storage import OLD_CATALOG_FILE, read_catalog

from .fake_gns3 import FakeGns3Server


@dataclass
class CommandRecord:
    """Everything a person or a GNS3 server could observe from one command."""

    exit_code: int
    printed: str
    files: Dict[str, bytes] = field(default_factory=dict)
    requests: List[Dict[str, Any]] = field(default_factory=list)
    console_input: Dict[str, List[List[str]]] = field(default_factory=dict)


def load_catalog(app_dir: Path) -> Dict[str, Any]:
    """Read the catalog of any copy of the app, also one from before the catalog was a folder."""
    return read_catalog(app_dir / "catalogs" / OLD_CATALOG_FILE)


def command_line(app_dir: Path) -> List[str]:
    if (app_dir / "netops_labs" / "__main__.py").exists():
        return [sys.executable, "-m", "netops_labs"]
    return [sys.executable, "gns3_ccnp_lab_generator.py"]


def run_command(
    app_dir: Path, catalog: Dict[str, Any], arguments: List[str], with_consoles: bool = False
) -> CommandRecord:
    app_dir = app_dir.resolve()
    with tempfile.TemporaryDirectory() as temporary, FakeGns3Server(catalog, with_consoles) as server:
        # An explicit empty config keeps a developer's local settings out of the result.
        config_path = Path(temporary) / "config.json"
        config_path.write_text("{}", encoding="utf-8")
        output_dir = Path(temporary).resolve() / "labs"
        completed = subprocess.run(
            [
                *command_line(app_dir),
                "--server",
                server.url,
                "--config",
                str(config_path),
                "--out",
                str(output_dir),
                *arguments,
            ],
            cwd=app_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            stdin=subprocess.DEVNULL,
            timeout=600,
        )
        for console in server.consoles.values():
            console.idle.wait(5)

        replacements = [(server.url, "<server>"), (str(output_dir), "<output>"), (str(app_dir), "<app>")]
        # A copy from before the catalog was a folder reports the file instead.
        replacements.append((f"catalogs/{OLD_CATALOG_FILE}", "catalogs"))
        replacements += [(str(console.port), f"<console {name}>") for name, console in server.consoles.items()]

        def comparable_output(text: str) -> str:
            """Drop differences that come only from the program name or folder length."""
            text = normalize(text)
            # A crash is compared by its error, not by where the code lives.
            text = re.sub(r"Traceback \(most recent call last\):\n(?:  .*\n|\n)*", "", text)
            text = re.sub(r"usage: .*?(?=\[-h\])", "usage: ", text, flags=re.DOTALL)
            if "[-h]" in text:
                return " ".join(text.split())
            return re.sub(r"-{3,}", "---", re.sub(r" {2,}", "  ", text))

        def normalize(text: str) -> str:
            for actual, placeholder in replacements:
                text = text.replace(actual, placeholder)
            return text

        files = {}
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                raw = path.read_bytes().decode("utf-8", "surrogateescape")
                files[path.relative_to(output_dir).as_posix()] = normalize(raw).encode("utf-8", "surrogateescape")
        return CommandRecord(
            exit_code=completed.returncode,
            printed=comparable_output(completed.stdout + completed.stderr),
            files=files,
            requests=server.requests,
            console_input={name: console.sessions for name, console in server.consoles.items()},
        )
