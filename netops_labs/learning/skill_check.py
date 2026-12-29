"""Decide from the answers to a skill check which modules a learner already knows.

It only leads to a suggestion. Nothing is locked, and nothing counts as done because of it.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

# One slip is allowed in each module. The catalog check asks for at least three questions in each.
MISSES_ALLOWED = 1


def all_questions(check: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [question for module in check["modules"] for question in module["questions"]]


def minutes(check: Dict[str, Any]) -> int:
    """Allow about half a minute for a question."""
    return max(1, round(len(all_questions(check)) / 2))


def grade(check: Dict[str, Any], answers: List[Optional[int]]) -> List[Dict[str, Any]]:
    """Count the right answers in each module. An answer is its position, or None for "I'm not sure".

    Raise ValueError when the answers do not fit the questions.
    """
    questions = all_questions(check)
    if len(answers) != len(questions):
        raise ValueError("The questions have changed. Reload the page and take the skill check again.")
    for question, answer in zip(questions, answers):
        if answer is not None and not 0 <= answer < len(question["answers"]):
            raise ValueError(f"There is no answer {answer} to “{question['question']}”")
    left = iter(answers)
    results = []
    for module in check["modules"]:
        chosen = [next(left) for _ in module["questions"]]
        right = sum(answer == question["right_answer"] for question, answer in zip(module["questions"], chosen))
        results.append(
            {
                "title": module["title"],
                "count": len(chosen),
                "answered": sum(answer is not None for answer in chosen),
                "right": right,
                "known": right >= len(chosen) - MISSES_ALLOWED,
            }
        )
    return results
