"""Check My Work by asking questions: the questions a lab asks, the grading, and the solved state."""

import json
import unittest
from pathlib import Path

from netops_labs.catalog.questions_file import parse_lab_questions
from netops_labs.learning import lab_questions

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

from test_learning_site import SiteTestCase

from netops_labs.learning.store import DATABASE_NAME, LearningStore
from netops_labs.learning.student_view import StudentView

LABS = Path("catalogs") / "labs"
QUESTION_KEYS = {"question", "answers", "chosen", "right", "explanation"}


def pick_lab(questions, checks):
    """The first lab, by name, whose folder has exactly the wanted files."""
    for folder in sorted(LABS.iterdir()):
        if not (folder / "lab.json").is_file():
            continue
        has_questions = (folder / "questions.md").is_file()
        has_checks = (folder / "checks.json").is_file()
        if has_questions == questions and has_checks == checks:
            return folder.name
    raise AssertionError(f"no lab with questions={questions}, checks={checks}")


QUIZ_LAB = pick_lab(questions=True, checks=False)
CHECKED_LAB = pick_lab(questions=False, checks=True)
UNWRITTEN_LAB = pick_lab(questions=False, checks=False)


def sample():
    """The sample questions.md, parsed by the catalog code."""
    path = LABS / QUIZ_LAB / "questions.md"
    return parse_lab_questions(path.read_text(encoding="utf-8"))


class LabQuestionGradingTests(unittest.TestCase):
    """The pure grading module, usable without fastapi installed."""

    def setUp(self):
        self.questions = sample()
        self.items = self.questions["questions"]
        self.right = [question["right_answer"] for question in self.items]
        self.wrong = [(question["right_answer"] + 1) % len(question["answers"]) for question in self.items]

    def test_the_page_sees_the_questions_but_no_right_answers_or_explanations(self):
        payload = lab_questions.public_payload(self.questions)
        self.assertEqual(payload["title"], self.questions["title"])
        self.assertTrue(payload["title"])
        self.assertTrue(payload["introduction"])
        self.assertGreaterEqual(len(payload["questions"]), 3)
        for question in payload["questions"]:
            self.assertEqual(set(question), {"question", "answers"})
        text = json.dumps(payload)
        self.assertNotIn("right_answer", text)
        self.assertNotIn("explanation", text)
        for question in self.items:
            self.assertNotIn(question["explanation"], text)

    def test_a_right_answer_gets_its_explanation(self):
        result = lab_questions.grade(self.questions, self.right)
        self.assertTrue(result["all_right"])
        for question, graded in zip(self.items, result["questions"]):
            self.assertEqual(set(graded), QUESTION_KEYS)
            self.assertTrue(graded["right"])
            self.assertEqual(graded["chosen"], question["right_answer"])
            self.assertEqual(graded["explanation"], question["explanation"])

    def test_a_wrong_answer_gets_no_explanation_and_no_right_answer_position(self):
        result = lab_questions.grade(self.questions, self.wrong)
        self.assertFalse(result["all_right"])
        text = json.dumps(result)
        for question, chosen, graded in zip(self.items, self.wrong, result["questions"]):
            self.assertEqual(set(graded), QUESTION_KEYS)
            self.assertFalse(graded["right"])
            self.assertEqual(graded["chosen"], chosen)
            self.assertNotEqual(chosen, question["right_answer"])
            self.assertIsNone(graded["explanation"])
            self.assertNotIn("right_answer", graded)
            self.assertNotIn(question["explanation"], text)

    def test_not_sure_is_not_right_and_gets_no_explanation(self):
        result = lab_questions.grade(self.questions, [None] * len(self.items))
        self.assertFalse(result["all_right"])
        self.assertEqual([graded["right"] for graded in result["questions"]], [False] * len(self.items))
        self.assertEqual([graded["explanation"] for graded in result["questions"]], [None] * len(self.items))

    def test_answers_that_do_not_fit_raise_value_error(self):
        for answers in (
            self.right[:-1],
            [*self.right, self.right[0]],
            [*self.right[:-1], len(self.items[-1]["answers"])],
            [*self.right[:-1], -1],
        ):
            with self.assertRaises(ValueError):
                lab_questions.grade(self.questions, answers)


@unittest.skipIf(TestClient is None, "needs install/requirements-web.txt and httpx")
class LabQuestionSiteTests(SiteTestCase):
    """The routes, on the real catalog, with a session whose devices are not configured."""

    def setUp(self):
        super().setUp()
        self.client = self.open_site()
        self.session = self.start_without_setup(self.client, QUIZ_LAB, mode="challenge")
        self.address = f"/api/sessions/{self.session['id']}/questions"
        self.items = self.catalog["scenarios"][QUIZ_LAB]["questions"]["questions"]
        self.right = [question["right_answer"] for question in self.items]
        self.wrong = [(question["right_answer"] + 1) % len(question["answers"]) for question in self.items]

    def view(self):
        store = LearningStore(self.folder / DATABASE_NAME)
        return StudentView(self.catalog, store, "alpine")

    def test_the_questions_reach_the_page_without_right_answers_or_explanations(self):
        response = self.client.get(self.address)
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["title"], parse_lab_questions((LABS / QUIZ_LAB / "questions.md").read_text(encoding="utf-8"))["title"])
        self.assertTrue(payload["title"])
        self.assertTrue(payload["introduction"])
        self.assertGreaterEqual(len(payload["questions"]), 3)
        for question in payload["questions"]:
            self.assertEqual(set(question), {"question", "answers"})
        self.assertNotIn("right_answer", response.text)
        self.assertNotIn("explanation", response.text)
        for question in self.items:
            self.assertNotIn(question["explanation"], response.text)

    def test_a_wrong_answer_is_not_given_the_right_one(self):
        response = self.client.post(self.address, json={"answers": self.wrong})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertFalse(result["all_right"])
        for question, chosen, graded in zip(self.items, self.wrong, result["questions"]):
            self.assertEqual(set(graded), QUESTION_KEYS)
            self.assertFalse(graded["right"])
            self.assertEqual(graded["chosen"], chosen)
            self.assertNotEqual(chosen, question["right_answer"])
            self.assertIsNone(graded["explanation"])
            self.assertNotIn("right_answer", graded)
            self.assertNotIn(question["explanation"], response.text)

    def test_a_right_answer_gets_its_explanation(self):
        response = self.client.post(self.address, json={"answers": self.right})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result["all_right"])
        for question, graded in zip(self.items, result["questions"]):
            self.assertTrue(graded["right"])
            self.assertEqual(graded["chosen"], question["right_answer"])
            self.assertEqual(graded["explanation"], question["explanation"])

    def test_all_right_saves_the_lab_as_solved(self):
        response = self.client.post(self.address, json={"answers": self.right})
        self.assertEqual(response.status_code, 200, response.text)
        session = LearningStore(self.folder / DATABASE_NAME).session(self.session["id"])
        self.assertEqual(self.view().check(session, None)["state"], "solved")
        self.assertEqual(self.client.get(f"/api/sessions/{self.session['id']}").json()["check"]["state"], "solved")
        saved = LearningStore(self.folder / DATABASE_NAME).last_check(self.session["id"])
        self.assertEqual([result["title"] for result in saved["results"]], [question["question"] for question in self.items])
        self.assertEqual({result["state"] for result in saved["results"]}, {"works"})

    def test_a_partly_wrong_attempt_does_not_save_solved(self):
        response = self.client.post(self.address, json={"answers": [self.right[0], *self.wrong[1:]]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["all_right"])
        session = LearningStore(self.folder / DATABASE_NAME).session(self.session["id"])
        self.assertIsNone(self.view().check(session, None))
        self.assertIsNone(self.client.get(f"/api/sessions/{self.session['id']}").json()["check"])

    def test_answers_that_do_not_fit_are_refused_with_422(self):
        for answers in (
            self.right[:-1],
            [*self.right, self.right[0]],
            [*self.right[:-1], 99],
            [*self.right[:-1], -1],
        ):
            self.assertEqual(self.client.post(self.address, json={"answers": answers}).status_code, 422)

    def test_an_unknown_session_is_refused_with_404(self):
        self.assertEqual(self.client.get("/api/sessions/no-such-session/questions").status_code, 404)
        self.assertEqual(self.client.post("/api/sessions/no-such-session/questions", json={"answers": []}).status_code, 404)


@unittest.skipIf(TestClient is None, "needs install/requirements-web.txt and httpx")
class LabQuestionRulesTests(SiteTestCase):
    def test_a_lab_view_says_which_kind_of_check_my_work_it_has(self):
        client = self.open_site()
        quiz = client.get(f"/api/labs/{QUIZ_LAB}").json()
        self.assertEqual((quiz["checked"], quiz["questions"]), (True, True))
        checked = client.get(f"/api/labs/{CHECKED_LAB}").json()
        self.assertEqual((checked["checked"], checked["questions"]), (True, False))
        plain = client.get(f"/api/labs/{UNWRITTEN_LAB}").json()
        self.assertEqual((plain["checked"], plain["questions"]), (False, False))

    def test_a_lab_without_questions_refuses_the_question_routes_with_409(self):
        client = self.open_site()
        session = self.start_without_setup(client, CHECKED_LAB, mode="challenge")
        address = f"/api/sessions/{session['id']}/questions"
        self.assertEqual(client.get(address).status_code, 409)
        self.assertEqual(client.post(address, json={"answers": [0]}).status_code, 409)


if __name__ == "__main__":
    unittest.main()
