"""Read a skill check: questions that suggest where in a track to start.

The file is named after its track, such as `skill_checks/ccna-foundations.md`. After a title and a
short introduction, it has a heading for each module of the track, spelled as in the track's file.
The questions are written as in a lesson, see lesson_file.py:

    # Where should you start?

    These questions cover a little of every module.

    ## Network Fundamentals

    ### Which address can this PC use as its gateway?

    - [ ] 192.168.60.1
    - [x] 192.168.50.1

    The gateway has to be in the PC's own network.
"""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.lesson_file import TITLE, LessonError, parse_question


def parse_skill_check(text: str) -> Dict[str, Any]:
    title = TITLE.search(text)
    if not title:
        raise LessonError("the first line must be the title, such as '# Where should you start?'")
    introduction, *parts = text[title.end() :].split("\n## ")
    modules = []
    for part in parts:
        name, *questions = part.split("\n### ")
        modules.append({"title": name.strip(), "questions": [parse_question(each) for each in questions]})
    return {"title": title.group("title").strip(), "introduction": introduction.strip(), "modules": modules}
