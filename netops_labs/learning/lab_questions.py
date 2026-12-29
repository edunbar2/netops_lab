"""Grade the questions that a "just look" lab asks instead of device checks.

These are the questions in `catalogs/labs/<lab>/questions.md`. The right answers and their
explanations stay on the server until the learner has answered: a wrong answer gets neither the
explanation nor the position of the right one.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def public_payload(lab_questions: Dict[str, Any]) -> Dict[str, Any]:
    """Return the questions as the page shows them: no right answers, no explanations."""
    return {
        "title": lab_questions["title"],
        "introduction": lab_questions["introduction"],
        "questions": [
            {"question": question["question"], "answers": list(question["answers"])}
            for question in lab_questions["questions"]
        ],
    }


def grade(lab_questions: Dict[str, Any], answers: List[Optional[int]]) -> Dict[str, Any]:
    """Mark each answer, giving the explanation only where the answer is right.

    An answer is its position, or None for "I'm not sure", one per question in question order.
    A wrong answer gets no explanation, and its result never says where the right one is.
    Raise ValueError when the answers do not fit the questions.
    """
    questions = lab_questions["questions"]
    if len(answers) != len(questions):
        raise ValueError("The questions have changed. Reload the page and answer them again.")
    for question, answer in zip(questions, answers):
        if answer is not None and not 0 <= answer < len(question["answers"]):
            raise ValueError(f"There is no answer {answer} to “{question['question']}”")
    results = [
        {
            "question": question["question"],
            "answers": list(question["answers"]),
            "chosen": answer,
            "right": answer == question["right_answer"],
            "explanation": question["explanation"] if answer == question["right_answer"] else None,
        }
        for question, answer in zip(questions, answers)
    ]
    return {"questions": results, "all_right": bool(results) and all(result["right"] for result in results)}
