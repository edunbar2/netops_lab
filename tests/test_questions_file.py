import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from netops_labs.catalog.lesson_file import LessonError
from netops_labs.catalog.questions_file import parse_lab_questions
from netops_labs.catalog.storage import CatalogError, read_catalog
from tools.validate_catalog import CatalogValidator, main


def questions_text(count=3):
    blocks = ["# CRUD to HTTP methods\n", "This lab has nothing to configure.\n"]
    for number in range(1, count + 1):
        blocks.append(
            f"### Question {number}?\n\n- [ ] Wrong\n- [x] Right\n- [ ] Also wrong\n\nBecause it is right.\n"
        )
    return "\n".join(blocks)


class LabQuestionsFileTests(unittest.TestCase):
    def test_a_good_file_parses_into_a_title_an_introduction_and_questions(self):
        parsed = parse_lab_questions(questions_text())
        self.assertEqual(parsed["title"], "CRUD to HTTP methods")
        self.assertEqual(parsed["introduction"], "This lab has nothing to configure.")
        self.assertEqual(
            parsed["questions"][0],
            {
                "question": "Question 1?",
                "answers": ["Wrong", "Right", "Also wrong"],
                "right_answer": 1,
                "explanation": "Because it is right.",
            },
        )
        self.assertEqual(
            [question["question"] for question in parsed["questions"]], ["Question 1?", "Question 2?", "Question 3?"]
        )

    def test_a_question_with_no_right_answer_is_an_error(self):
        text = questions_text().replace("- [x] Right", "- [ ] Right", 1)
        with self.assertRaisesRegex(LessonError, "one marked \\[x\\]"):
            parse_lab_questions(text)

    def test_a_question_with_two_right_answers_is_an_error(self):
        text = questions_text().replace("- [ ] Wrong", "- [x] Wrong", 1)
        with self.assertRaisesRegex(LessonError, "one marked \\[x\\]"):
            parse_lab_questions(text)

    def test_a_file_without_a_title_is_an_error(self):
        text = "This lab has nothing to configure.\n\n### Question 1?\n\n- [ ] Wrong\n- [x] Right\n"
        with self.assertRaisesRegex(LessonError, "first line must be the title"):
            parse_lab_questions(text)


class LabQuestionsCatalogTests(unittest.TestCase):
    def write_folder_catalog(self, directory, questions):
        catalog = Path(directory) / "catalogs"
        (catalog / "labs" / "demo").mkdir(parents=True)
        (catalog / "topologies").mkdir()
        (catalog / "catalog.json").write_text(
            json.dumps({"study_paths": {"ccna-foundations": {"name": "CCNA Foundations"}}}), encoding="utf-8"
        )
        (catalog / "device_templates.json").write_text("{}", encoding="utf-8")
        (catalog / "topologies" / "simple.json").write_text(json.dumps({"nodes": {}}), encoding="utf-8")
        lab = {
            "title": "Match actions to HTTP methods",
            "topology": "simple",
            "domains": ["Automation"],
            "study_paths": ["ccna-foundations"],
            "lab_type": "explore",
            "difficulty": "beginner",
            "platforms": ["gns3"],
            "estimated_minutes": 10,
            "exam_alignment": ["CCNA"],
        }
        (catalog / "labs" / "demo" / "lab.json").write_text(json.dumps(lab), encoding="utf-8")
        (catalog / "labs" / "demo" / "questions.md").write_text(questions, encoding="utf-8")
        return catalog

    def validate(self, catalog):
        validator = CatalogValidator(catalog)
        validator.load()
        return validator.run()

    def run_cli_quietly(self, argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(argv)

    def test_the_real_catalog_loads_questions_only_where_the_file_exists(self):
        catalog = read_catalog(Path("catalogs"))
        labs = Path("catalogs") / "labs"
        asked = sorted(
            lab_id
            for lab_id in catalog["scenarios"]
            if (labs / lab_id).is_dir() and (labs / lab_id / "questions.md").exists()
        )
        self.assertTrue(asked)
        for lab_id in asked:
            with self.subTest(lab_id):
                parsed = parse_lab_questions((labs / lab_id / "questions.md").read_text(encoding="utf-8"))
                lab = catalog["scenarios"][lab_id]
                self.assertEqual(lab["questions"], parsed)
                self.assertTrue(lab["questions"]["title"])
                self.assertGreaterEqual(len(lab["questions"]["questions"]), 3)
                for question in lab["questions"]["questions"]:
                    self.assertTrue(question["answers"][question["right_answer"]])

        plain = next(
            lab_id
            for lab_id in sorted(catalog["scenarios"])
            if (labs / lab_id).is_dir() and not (labs / lab_id / "questions.md").exists()
        )
        self.assertNotIn("questions", catalog["scenarios"][plain])

    def test_a_variant_of_the_lab_also_has_the_questions(self):
        catalog = read_catalog(Path("catalogs"))
        lab = catalog["scenarios"]["ccna_auto_crud_mapping"]
        self.assertEqual(catalog["scenarios"]["ccna_auto_crud_mapping_iosv"]["questions"], lab["questions"])

    def test_a_broken_questions_file_is_named(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.write_folder_catalog(temporary, "No title here.\n")
            with self.assertRaisesRegex(CatalogError, "questions.md"):
                read_catalog(catalog)

    def test_a_lab_with_too_few_questions_is_an_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.write_folder_catalog(temporary, questions_text(count=2))
            report = self.validate(catalog)
            issues = [(issue.path, issue.message) for issue in report.errors]
            self.assertEqual(
                issues, [("scenarios.demo.questions", "The lab 'demo' has 2 questions, but a lab needs at least 3.")]
            )
            self.assertEqual(self.run_cli_quietly(["--catalog", str(catalog), "--strict", "--quiet"]), 1)

    def test_three_questions_are_enough(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = self.write_folder_catalog(temporary, questions_text(count=3))
            self.assertEqual(self.validate(catalog).errors, [])
            self.assertEqual(self.run_cli_quietly(["--catalog", str(catalog), "--strict", "--quiet"]), 0)


if __name__ == "__main__":
    unittest.main()
