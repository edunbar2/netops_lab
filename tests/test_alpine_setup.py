"""The lab PC's setup tries again when its address doesn't take, as can happen on a busy server."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

TEMPLATES = Path(__file__).resolve().parent.parent / "config_templates"

# Stands in for `ip`: adding the address fails the first two times.
FAKE_IP = """#!/bin/sh
case "$1 $2" in
  "addr add") echo x >> "$STATE/tries"; [ $(wc -l < "$STATE/tries") -gt 2 ] && echo "inet $3 scope global eth0" > "$STATE/address" ;;
  "addr show") cat "$STATE/address" 2>/dev/null ;;
esac
"""


@unittest.skipUnless(shutil.which("sh") and os.name == "posix", "needs a Unix shell")
class AlpineSetupTests(unittest.TestCase):
    def test_tries_again_until_the_address_is_there(self):
        template = Environment(loader=FileSystemLoader(str(TEMPLATES))).get_template("alpine_host_setup.j2")
        script = template.render(hostname="PC1", ip="192.168.50.100/24", gateway="192.168.50.1")
        line = next(line for line in script.splitlines() if "ip addr add" in line)
        with tempfile.TemporaryDirectory() as folder:
            for name, text in (("ip", FAKE_IP), ("sleep", "#!/bin/sh\n")):
                file = Path(folder) / name
                file.write_text(text)
                file.chmod(0o755)
            env = {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "STATE": folder}
            subprocess.run(["sh", "-c", line], env=env, check=True)
            self.assertEqual(len((Path(folder) / "tries").read_text().split()), 3)
            self.assertIn("192.168.50.100/24", (Path(folder) / "address").read_text())

    def test_every_lab_pc_brings_its_port_up_before_its_address(self):
        environment = Environment(loader=FileSystemLoader(str(TEMPLATES)))
        names = ["alpine_host_setup.j2", *(path.name for path in TEMPLATES.glob("*workstation_setup.j2"))]
        self.assertEqual(len(names), 4)
        for name in names:
            with self.subTest(name):
                script = environment.get_template(name).render(ip="192.168.60.100/24", gateway="192.168.60.1")
                self.assertLess(script.index("ip link set eth0 up"), script.index("ip addr add"))


if __name__ == "__main__":
    unittest.main()
