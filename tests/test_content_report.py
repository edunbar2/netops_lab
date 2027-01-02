import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from content_report import unreviewed_lessons  # noqa: E402


class UnreviewedLessonsTest(unittest.TestCase):
    def test_lists_lessons_without_a_recorded_reviewer(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertEqual(unreviewed_lessons(folder, ["b", "a"]), ["a", "b"])
            (folder / "reviews.json").write_text(json.dumps({"a": "Reader", "b": ""}), encoding="utf-8")
            self.assertEqual(unreviewed_lessons(folder, ["b", "a"]), ["b"])

    def test_record_names_only_lessons_that_exist(self):
        lessons = Path(__file__).resolve().parents[1] / "catalogs" / "lessons"
        record = json.loads((lessons / "reviews.json").read_text(encoding="utf-8"))
        self.assertEqual([name for name in record if not (lessons / f"{name}.md").is_file()], [])


if __name__ == "__main__":
    unittest.main()
