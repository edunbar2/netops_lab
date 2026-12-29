"""Read the questions that a "just look" lab asks instead of device checks.

Some labs have nothing to configure, so there is nothing for an automatic check to look at. They may
have `catalogs/labs/<lab>/questions.md` in their folder instead: a title, a short introduction, then
each question with its answers and an explanation. The questions are written as in a lesson, see
lesson_file.py:

    # CRUD to HTTP methods

    This lab has nothing to configure. These questions check the mapping.

    ### Which HTTP method creates a new item?

    - [ ] GET
    - [x] POST

    POST sends a new item to the collection, so the server creates it.
"""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.lesson_file import TITLE, LessonError, parse_question


def parse_lab_questions(text: str) -> Dict[str, Any]:
    title = TITLE.search(text)
    if not title:
        raise LessonError("the first line must be the title, such as '# CRUD to HTTP methods'")
    introduction, *parts = text[title.end() :].split("\n### ")
    return {
        "title": title.group("title").strip(),
        "introduction": introduction.strip(),
        "questions": [parse_question(part) for part in parts],
    }
