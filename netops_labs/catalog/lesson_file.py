"""Read a lesson: a page that explains an idea without a lab.

A lesson is Markdown. Its title is the first heading, and it says how long it takes to read.
It ends with a few questions, where `[x]` marks the right answer:

    # What a VLAN does

    Reading time: 5 minutes

    Everyone in an office can plug into the same switch ...

    ## Check yourself

    ### Who decides which VLAN a PC is in?

    - [ ] The PC's own settings
    - [x] The switch port it's plugged into

    The VLAN is set on the port, so the PC never sees it.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

QUESTIONS_HEADING = "## Check yourself"
TITLE = re.compile(r"\A\s*# (?P<title>.+)\n")
READING_TIME = re.compile(r"^Reading time: (?P<minutes>\d+) minutes?$", re.MULTILINE)
ANSWER = re.compile(r"^- \[(?P<mark>[ x])\] (?P<text>.+)$")


class LessonError(ValueError):
    pass


def parse_lesson(text: str) -> Dict[str, Any]:
    title = TITLE.search(text)
    if not title:
        raise LessonError("the first line must be the title, such as '# What a VLAN does'")
    reading_time = READING_TIME.search(text)
    if not reading_time:
        raise LessonError("there is no line such as 'Reading time: 5 minutes'")
    page, _, questions = text[reading_time.end() :].partition(f"\n{QUESTIONS_HEADING}\n")
    return {
        "title": title.group("title").strip(),
        "minutes": int(reading_time.group("minutes")),
        "text": page.strip(),
        "questions": [_parse_question(part) for part in questions.split("\n### ")[1:]],
    }


def _parse_question(text: str) -> Dict[str, Any]:
    question, _, rest = text.partition("\n")
    answers: List[str] = []
    right: List[int] = []
    explanation: List[str] = []
    for line in rest.splitlines():
        answer = ANSWER.match(line)
        if answer:
            if answer.group("mark") == "x":
                right.append(len(answers))
            answers.append(answer.group("text").strip())
        else:
            explanation.append(line)
    if len(answers) < 2 or len(right) != 1:
        raise LessonError(f"the question '{question.strip()}' needs two or more answers, with one marked [x]")
    return {
        "question": question.strip(),
        "answers": answers,
        "right_answer": right[0],
        "explanation": " ".join(" ".join(explanation).split()),
    }
