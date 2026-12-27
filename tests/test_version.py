import unittest

from netops_labs.paths import APP_DIR
from netops_labs.version import APP_VERSION


class VersionTests(unittest.TestCase):
    def test_version_file_matches_the_app(self):
        self.assertEqual((APP_DIR / "VERSION").read_text(encoding="utf-8").strip(), APP_VERSION)


if __name__ == "__main__":
    unittest.main()
