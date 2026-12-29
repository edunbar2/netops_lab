"""Decide what a learner gets to see of tracks, lessons and labs.

Catalog entries hold the faults and answers next to the texts for learners. Only the functions
here pass anything on to the site, so that Challenge mode never gives the answer away early.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from netops_labs.catalog.scenarios import is_legacy_scenario
from netops_labs.consoles.asa import is_asa
from netops_labs.consoles.ios_checkpoint import can_keep_checkpoints
from netops_labs.gns3.interfaces import resolve_node_template_key, topology_link_rows
from netops_labs.learning import lab_questions, skill_check
from netops_labs.learning.diagnosis import LAST_HINT
from netops_labs.learning.store import REMOVED, LearningStore

GUIDED = "guided"
CHALLENGE = "challenge"

# What search shows and accepts. The catalog mixes two sets of words for difficulty and one
# odd lab type; these are mapped here so the catalog itself stays as it is.
DIFFICULTIES = ("intro", "easy", "medium", "hard")
DIFFICULTY_ALIASES = {"beginner": "intro", "intermediate": "medium", "advanced": "hard", "capstone": "hard"}
TYPE_ALIASES = {"design-interpretation": "interpretation"}

# How the address says yes or no. The search page's checkbox sends guided=yes, and the other words
# are the ones a link or a person may write for the same answer.
YES = ("yes", "true", "on", "1")
NO = ("no", "false", "off", "0")


def _guided(value: Any) -> Optional[bool]:
    """Read the guided filter: `None`, `True`, `False`, or the word from the address.

    A missing, blank or `None` answer means the reader did not ask, so both kinds of lab stay.
    Anything that is not one of the words above is refused, as an unknown difficulty or type is.
    """
    if value is None or isinstance(value, bool):
        return value
    answer = str(value).strip().lower()
    if not answer:
        return None
    if answer in YES:
        return True
    if answer in NO:
        return False
    raise ValueError(f"There is no yes or no answer for guided called {value}.")


def _difficulty(value: Any) -> str:
    name = str(value or "").strip().lower()
    return DIFFICULTY_ALIASES.get(name, name)


def _lab_type(value: Any) -> str:
    name = str(value or "").strip().lower()
    return TYPE_ALIASES.get(name, name)


def _starts_a_word(term: str, text: str) -> bool:
    """True when `term` matches the start of a word in `text`, ignoring case."""
    return re.search(r"(?<![0-9a-z])" + re.escape(term), text, re.IGNORECASE) is not None


def _title_match(title: str, words: List[str]) -> bool:
    """A lab is a title match when every word of the query matches the start of a word in its title."""
    return bool(words) and all(_starts_a_word(word, title) for word in words)


def _difficulty_rank(name: str) -> int:
    """Easier labs sort first. A word outside the four is kept, after all of them."""
    return DIFFICULTIES.index(name) if name in DIFFICULTIES else len(DIFFICULTIES)


class StudentView:
    def __init__(self, catalog: Dict[str, Any], store: LearningStore, host_type: str):
        self.catalog = catalog
        self.store = store
        self.host_type = host_type
        self._places = self._find_places()
        # The track whose page was looked at last. A lab in several tracks belongs to that one then.
        self.viewed = ""

    def _find_places(self) -> Dict[tuple, List[Dict[str, Any]]]:
        """Work out where each lesson and lab sits in the tracks."""
        places: Dict[tuple, List[Dict[str, Any]]] = {}
        for track_id, track in self.catalog["tracks"].items():
            for kind, item_id, module_title in self._path(track):
                place = {"track": track_id, "track_name": track["name"], "module": module_title}
                places.setdefault((kind, item_id), []).append(place)
        return places

    @staticmethod
    def _path(track: Dict[str, Any]) -> List[tuple]:
        """List what a track's path holds, in order, as (kind, id, module title)."""
        return [
            (kind, item_id, module["title"])
            for module in track.get("modules", [])
            for item in module["items"]
            for kind, item_id in item.items()
        ]

    def _choose_place(self, kind: str, item_id: str, mine: List[str]) -> Optional[Dict[str, Any]]:
        """Pick a track for something that is in several.

        That is the one looked at last, else the joined one used last, else the first.
        """
        places = self._places.get((kind, item_id))
        if not places:
            return None
        rank = {track_id: index for index, track_id in enumerate(mine)}
        rank[self.viewed] = -1
        return min(places, key=lambda place: rank.get(place["track"], len(rank)))

    def _place(self, kind: str, item_id: str) -> Optional[Dict[str, Any]]:
        place = self._choose_place(kind, item_id, self.store.my_tracks())
        if not place:
            return None
        return {**place, "next": self._suggest(place["track"], after=(kind, item_id))}

    def _hides_topics(self, track_id: str) -> bool:
        """Some tracks name a lab's topic only once it is finished, because it gives the cause away."""
        return bool(self.catalog["tracks"].get(track_id, {}).get("hide_topics"))

    def _item(self, kind: str, item_id: str) -> Dict[str, Any]:
        if kind == "lesson":
            lesson = self.catalog["lessons"][item_id]
            return {
                "kind": kind,
                "id": item_id,
                "title": lesson["title"],
                "topic": "",
                "minutes": lesson["minutes"],
                "guided": False,
            }
        lab = self.catalog["scenarios"][item_id]
        learner = lab.get("learner", {})
        return {
            "kind": kind,
            "id": item_id,
            "title": learner.get("title") or lab["title"],
            "topic": learner.get("topic") or lab["topic"],
            "minutes": lab["estimated_minutes"],
            "guided": bool(lab.get("walkthrough_steps")),
        }

    # ---------- Progress ----------

    def _done(self) -> Set[tuple]:
        """Return the solved labs and finished lessons, as (kind, id)."""
        labs = {("lab", lab_id) for lab_id in self.store.completed_labs()}
        return labs | {("lesson", lesson_id) for lesson_id in self.store.finished_lessons()}

    def _item_in(self, track_id: str, entry: tuple, done: Set[tuple]) -> Dict[str, Any]:
        """Describe something on a track, without its topic where that would give the cause away."""
        item = self._item(*entry)
        if self._hides_topics(track_id) and entry not in done:
            item["topic"] = ""
        return item

    def _last_used(self, track_id: str) -> Optional[tuple]:
        """Return what the learner did last on this path, as (kind, id)."""
        activity = self.store.activity()
        path = [entry[:2] for entry in self._path(self.catalog["tracks"][track_id])]
        used = [(activity[entry], index, entry) for index, entry in enumerate(path) if entry in activity]
        return max(used)[2] if used else None

    def _suggest(self, track_id: str, after: Optional[tuple] = None) -> Optional[Dict[str, Any]]:
        """Suggest what to do next on a track, and say why. Nothing is left when it returns None.

        It goes on from what the learner did last, so skipping something does not hold them back. An
        unsolved lab is suggested again until they work on something else. What was skipped comes at the
        end of the path, and extra practice after that. With `after`, it goes on from that item instead,
        and never suggests the item itself.

        A skill check starts them at the first module they did not know, and leaves the ones they knew
        until after the extra practice. Once they work in such a module anyway, it goes on in there.

        `reason` is "start", "placed", "next", "retry", "skipped", "practice", "extra" or "known".
        """
        track = self.catalog["tracks"][track_id]
        path = self._path(track)
        done = self._done()
        order = [entry[:2] for entry in path]
        check = self.store.skill_check(track_id)
        last = after or self._last_used(track_id)
        placed = bool(check and not after and (not last or check["taken_at"] > self.store.activity()[last]))
        if placed:
            last = None
        start = order.index(last) if last in order else 0
        known = check["known"] - {path[start][2] if last in order else ""} if check else set()
        left = [entry for entry in path[start:] + path[:start] if entry[:2] not in done and entry[:2] != after]
        to_learn = [entry for entry in left if entry[2] not in known]
        extra = [("lab", lab_id, "") for lab_id in track.get("extra_practice", [])]
        extra = [entry for entry in extra if entry[:2] not in done and entry[:2] != after]
        found = to_learn or extra or left
        if not found:
            return None
        *entry, module = found[0]
        entry = tuple(entry)
        if not to_learn:
            # "extra" says that the path is done, which it is not while known modules are left.
            reason = "known" if not extra else "practice" if left else "extra"
        elif entry[0] == "lab" and entry[1] in self.store.tried_labs():
            reason = "retry"
        elif not last:
            reason = "placed" if placed else "start"
        else:
            reason = "next" if order.index(entry) >= start else "skipped"
        return {**self._item_in(track_id, entry, done), "module": module, "reason": reason}

    def _progress(self, track_id: str) -> Dict[str, Any]:
        """Say how far the learner is on a path, as a whole and for each module."""
        track = self.catalog["tracks"][track_id]
        path = self._path(track)
        done = self._done()
        lessons = {entry[:2] for entry in path if entry[0] == "lesson"}
        return {
            "lesson_count": len(lessons),
            "lessons_done": len(lessons & done),
            "minutes_left": sum(self._item(*entry[:2])["minutes"] for entry in path if entry[:2] not in done),
            "module_progress": [
                {
                    "title": module["title"],
                    "count": len(module["items"]),
                    "done": sum(entry in done for item in module["items"] for entry in item.items()),
                }
                for module in track.get("modules", [])
            ],
            "next": self._suggest(track_id),
        }

    def _following_tracks(self, track_id: str) -> List[Dict[str, str]]:
        """List the tracks with a path that this one prepares for."""
        tracks = self.catalog["tracks"]
        return [
            {"id": next_id, "name": tracks[next_id]["name"]}
            for next_id in tracks[track_id].get("leads_to", [])
            if self.has_path(next_id)
        ]

    # ---------- Tracks and lessons ----------

    def tracks(self) -> List[Dict[str, Any]]:
        return [self._track_summary(track_id) for track_id in self.catalog["tracks"]]

    def _track_summary(self, track_id: str) -> Dict[str, Any]:
        track = self.catalog["tracks"][track_id]
        path_labs = [item["lab"] for module in track.get("modules", []) for item in module["items"] if "lab" in item]
        all_labs = [
            lab_id
            for lab_id, lab in self.catalog["scenarios"].items()
            if track_id in lab.get("study_paths", []) and not is_legacy_scenario(lab_id, lab)
        ]
        return {
            "id": track_id,
            "name": track["name"],
            "summary": track["summary"],
            "color": track["color"],
            "leads_to": track.get("leads_to", []),
            "has_path": bool(path_labs),
            "mine": track_id in self.store.my_tracks(),
            "lab_count": len(path_labs or all_labs),
            "labs_done": len(self.store.completed_labs().intersection(path_labs)),
        }

    def track(self, track_id: str) -> Dict[str, Any]:
        track = self.catalog["tracks"][track_id]
        done = self._done()
        tried = self.store.tried_labs()
        taken = self.store.skill_check(track_id)
        known = taken["known"] if taken else set()

        def entry(kind: str, item_id: str) -> Dict[str, Any]:
            return {
                **self._item_in(track_id, (kind, item_id), done),
                "done": (kind, item_id) in done,
                "tried": kind == "lab" and item_id in tried,
            }

        return {
            **self._track_summary(track_id),
            **self._progress(track_id),
            "introduction": track.get("introduction") or track["summary"],
            "leads_to": self._following_tracks(track_id),
            "skill_check": self._skill_check_summary(track_id),
            "modules": [
                {
                    "title": module["title"],
                    "goal": module["goal"],
                    "known": module["title"] in known,
                    "items": [entry(kind, item_id) for item in module["items"] for kind, item_id in item.items()],
                }
                for module in track.get("modules", [])
            ],
            "extra_practice": [entry("lab", lab_id) for lab_id in track.get("extra_practice", [])],
        }

    # ---------- Skill checks ----------

    def _skill_check_summary(self, track_id: str) -> Optional[Dict[str, Any]]:
        check = self.catalog.get("skill_checks", {}).get(track_id)
        if not check:
            return None
        return {
            "question_count": len(skill_check.all_questions(check)),
            "minutes": skill_check.minutes(check),
            "taken": self.store.skill_check(track_id) is not None,
        }

    def skill_check(self, track_id: str) -> Dict[str, Any]:
        """Describe a track's skill check. The right answers stay here until it has been taken."""
        check = self.catalog["skill_checks"][track_id]
        return {
            **self._skill_check_summary(track_id),
            "track_name": self.catalog["tracks"][track_id]["name"],
            "title": check["title"],
            "introduction": check["introduction"],
            "questions": [
                {"module": module["title"], "question": question["question"], "answers": question["answers"]}
                for module in check["modules"]
                for question in module["questions"]
            ],
        }

    def take_skill_check(self, track_id: str, answers: List[Optional[int]]) -> Dict[str, Any]:
        """Save which modules a learner knows, and suggest where to start. This also joins the track."""
        check = self.catalog["skill_checks"][track_id]
        modules = skill_check.grade(check, answers)
        self.store.save_skill_check(track_id, [module["title"] for module in modules if module["known"]])
        self.store.join_track(track_id)
        return {
            "modules": modules,
            # Empty when the learner knows every module.
            "start": next((module["title"] for module in modules if not module["known"]), ""),
            "next": self._suggest(track_id),
            "leads_to": self._following_tracks(track_id),
            "questions": [
                {**question, "chosen": answer} for question, answer in zip(skill_check.all_questions(check), answers)
            ],
        }

    # ---------- My tracks ----------

    def my_tracks(self) -> List[Dict[str, Any]]:
        """Describe each joined track, with where the learner left off. The one used last comes first."""
        done = self._done()
        running = self.store.current_sessions()
        found = []
        for track_id in self.store.my_tracks():
            # A track can be renamed or lose its path while it is joined.
            if track_id not in self.catalog["tracks"] or not self.has_path(track_id):
                continue
            last = self._last_used(track_id)
            labs = {item_id for kind, item_id, _module in self._path(self.catalog["tracks"][track_id]) if kind == "lab"}
            found.append(
                {
                    **self._track_summary(track_id),
                    **self._progress(track_id),
                    "leads_to": self._following_tracks(track_id),
                    "last": self._item_in(track_id, last, done) if last else None,
                    "running": [session["id"] for session in running if session["lab_id"] in labs],
                }
            )
        return found

    def has_path(self, track_id: str) -> bool:
        return bool(self._path(self.catalog["tracks"][track_id]))

    def use_item(self, kind: str, item_id: str) -> None:
        """A learner worked on a lab or lesson. Keep its track at the front, or join it."""
        places = self._places.get((kind, item_id))
        if not places:
            return
        mine = self.store.my_tracks()
        track_id = self._choose_place(kind, item_id, mine)["track"]
        if track_id in mine:
            self.store.use_track(track_id)
        else:
            self.store.join_track(track_id)

    def join_tracks_in_use(self) -> None:
        """Join the tracks with progress from before tracks could be joined, the latest one last."""
        activity = self.store.activity()
        latest = {}
        for track_id, track in self.catalog["tracks"].items():
            times = [activity[entry[:2]] for entry in self._path(track) if entry[:2] in activity]
            if times:
                latest[track_id] = max(times)
        for track_id in sorted(latest, key=latest.get):
            self.store.join_track(track_id)

    def lesson(self, lesson_id: str) -> Dict[str, Any]:
        return {"id": lesson_id, **self.catalog["lessons"][lesson_id], "place": self._place("lesson", lesson_id)}

    # ---------- Labs ----------

    def lab(self, lab_id: str, reveal: bool = False) -> Dict[str, Any]:
        """Describe a lab before it starts. `reveal` names the topic even on a track that hides it."""
        lab = self.catalog["scenarios"][lab_id]
        learner = lab.get("learner", {})
        lesson_id = learner.get("lesson")
        place = self._place("lab", lab_id)
        view = {
            **self._item("lab", lab_id),
            "place": place,
            "situation": learner.get("situation") or lab["symptom"],
            # Until a lab is rewritten for the site, its old description may name the cause.
            "rewritten": bool(learner.get("situation")),
            "teaches": learner.get("teaches") or learner.get("topic") or lab["topic"],
            "outcomes": learner.get("outcomes", []),
            # What a build lab asks for. A troubleshooting lab's would say what to fix.
            "requirements": [] if lab["lab_type"] == "troubleshooting" else lab.get("requirements", []),
            "lesson": self._item("lesson", lesson_id) if lesson_id else None,
            "notes": [*lab["prerequisites"], *self._login_notes(lab["topology"])],
            "diagram": self._diagram(lab["topology"]),
            # Whether "Check My Work" can tell if this lab is solved.
            "checked": "automatic_checks" in lab or bool(lab.get("questions")),
            # True when the check asks questions.md instead of reading the devices.
            "questions": bool(lab.get("questions")),
        }
        if not reveal and place and self._hides_topics(place["track"]) and lab_id not in self.store.completed_labs():
            view.update(topic="", teaches="", outcomes=[], lesson=None)
        return view

    def _login_notes(self, topology_id: str) -> List[str]:
        """What the user needs to type to get into a device that comes with a password."""
        nodes = self.catalog["topologies"][topology_id]["nodes"]
        notes = [
            f"{name} starts with its configuration. If enable asks for a password, it is admin."
            for name, node in nodes.items()
            if is_asa(node)
        ]
        # The default in config_templates/ios_common_header.j2.
        if any(node.get("device_os") == "ios" for node in nodes.values()):
            notes.append("If enable asks for a password on a router or switch, it is admin.")
        return notes

    def _diagram(self, topology_id: str) -> Dict[str, Any]:
        topology = self.catalog["topologies"][topology_id]
        devices = []
        for name, node in topology["nodes"].items():
            template_key = resolve_node_template_key(node, self.host_type)
            template = self.catalog["templates"].get(template_key, {})
            devices.append(
                {
                    "name": name,
                    "x": int(node["x"]),
                    "y": int(node["y"]),
                    "kind": "computer" if node.get("template") == "host" else template.get("category", "other"),
                    "console": template.get("node_console_type") or template.get("console_type") or "telnet",
                    "checkpoints": can_keep_checkpoints(node),
                }
            )
        computers = {device["name"] for device in devices if device["kind"] == "computer"}
        links = [
            # Computers have one port, and its name depends on their system.
            {
                "a": row["a"],
                "a_port": "" if row["a"] in computers else row["a_interface"],
                "b": row["b"],
                "b_port": "" if row["b"] in computers else row["b_interface"],
            }
            for row in topology_link_rows(self.catalog, topology, self.host_type)
        ]
        return {"devices": devices, "links": links}

    def session(self, session: Dict[str, Any], device_states: Dict[str, str]) -> Dict[str, Any]:
        """Describe a started lab. What it holds depends on the mode and on the hints opened so far."""
        lab = self.catalog["scenarios"][session["lab_id"]]
        learner = lab.get("learner", {})
        view = self.lab(session["lab_id"], reveal=True)
        hints = lab["hints"]
        steps = lab.get("walkthrough_steps", [])
        answers_open = session["mode"] == GUIDED or session["status"] == REMOVED
        if not answers_open:
            for field in ("topic", "teaches", "outcomes", "lesson"):
                view.pop(field)
        return {
            "id": session["id"],
            "status": session["status"],
            "mode": session["mode"],
            "step": session["step"],
            "step_count": len(steps),
            "notes": session["notes"],
            "completed": session["completed"],
            "problems": session["problems"],
            "device_states": device_states,
            "lab": view,
            "goals": learner.get("goals") or lab["expected_results"],
            "hints": hints[: session["hints_shown"]],
            "hint_count": len(hints),
            "steps": [self._step(step) for step in steps] if answers_open else [],
        }

    def check(self, session: Dict[str, Any], running: Any) -> Optional[Dict[str, Any]]:
        """Describe the check that is running, or else the last one. Never says what is asked, or for what answer.

        `running` has the results so far. The hint is written by netops_labs/learning/diagnosis.py, and names an
        area to look at.
        """
        if running:
            return {
                "state": "running",
                "minutes_left": 0,
                "at": None,
                "results": [self._check_result(each) for each in running.results],
                "settling_seconds": running.settling_seconds,
                "hint": None,
            }
        last = self.store.last_check(session["id"])
        if not last:
            return None
        states = {each["state"] for each in last["results"]}
        hint = None
        if last.get("hint"):
            hint = {
                "text": last["hint"],
                "not_read": last.get("not_read", []),
                "level": last["level"],
                "last_level": LAST_HINT,
                "step": self._repairing_step(session) if last["lab_fault"] else None,
            }
        if last.get("minutes_left"):
            state = "settling"
        elif "fails" in states:
            state = "failed"
        else:
            state = "solved" if states == {"works"} else "unclear"
        return {
            "state": state,
            "minutes_left": last.get("minutes_left", 0),
            "at": last["at"],
            "results": [self._check_result(each) for each in last["results"]],
            "settling_seconds": 0,
            "hint": hint,
        }

    @staticmethod
    def _check_result(result: Dict[str, str]) -> Dict[str, str]:
        return {"title": result["title"], "state": result["state"], "note": result.get("note", "")}

    def _repairing_step(self, session: Dict[str, Any]) -> Optional[int]:
        """In Guided mode, return the number of the step that makes the repair, counted from 0."""
        if session["mode"] != GUIDED:
            return None
        lab = self.catalog["scenarios"][session["lab_id"]]
        repair = {
            command.strip()
            for part in lab["automatic_checks"]["solution"]
            for command in part["commands"]
            if command.strip() not in ("configure terminal", "end") and not command.startswith("interface ")
        }
        for index, step in enumerate(lab.get("walkthrough_steps", [])):
            groups = [*step.get("command_groups", []), *step.get("solution", {}).get("command_groups", [])]
            if any(command.strip() in repair for group in groups for command in group["commands"]):
                return index
        return None

    @staticmethod
    def _step(step: Dict[str, Any]) -> Dict[str, Any]:
        view = {
            "title": step["title"],
            "instructions": step["instructions"],
            "command_groups": step.get("command_groups", []),
            "how": step.get("how", ""),
            "see": step["done_when"],
            "why": step.get("why", ""),
        }
        if step.get("solution"):
            view["solution"] = step["solution"]
        return view

    # ---------- Lab questions ----------

    def lab_questions(self, session: Dict[str, Any]) -> Dict[str, Any]:
        """The questions a lab asks, as the page shows them. No right answers, no explanations."""
        return lab_questions.public_payload(self.catalog["scenarios"][session["lab_id"]]["questions"])

    def answer_lab_questions(self, session: Dict[str, Any], answers: List[Optional[int]]) -> Dict[str, Any]:
        """Grade the answers, and save the lab as solved when every one is right.

        The saved outcome is the shape `check` reads for a checks.json lab, so the lab is solved
        the same way. A wrong answer saves nothing: the page shows the graded answers instead.
        """
        lab = self.catalog["scenarios"][session["lab_id"]]
        result = lab_questions.grade(lab["questions"], answers)
        if result["all_right"]:
            self.store.save_last_check(
                session["id"],
                {
                    "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "results": [
                        {"title": question["question"], "state": "works"} for question in result["questions"]
                    ],
                },
            )
        return result

    # ---------- Search ----------

    @staticmethod
    def _shown_title(lab: Dict[str, Any]) -> str:
        learner = lab.get("learner", {})
        return learner.get("title") or lab.get("title", "")

    @classmethod
    def _search_text(cls, lab: Dict[str, Any]) -> str:
        """The words search reads. The id, the fault and anything an answer needs stay out."""
        learner = lab.get("learner", {})
        texts = [
            cls._shown_title(lab),
            learner.get("situation") or lab.get("symptom", ""),
            learner.get("topic") or lab.get("topic", ""),
            *lab.get("tags", []),
        ]
        return "\n".join(str(text) for text in texts if text)

    def search_labs(
        self,
        q: str = "",
        difficulty: Optional[str] = None,
        type: Optional[str] = None,
        guided: Optional[bool | str] = None,
    ) -> List[Dict[str, Any]]:
        """Find the labs a learner may see, by words and by difficulty, type and written steps.

        Every word of `q` must match the start of a word in the title, situation, topic or tags.
        A result holds only what the site shows: never the topic, the tags, the situation, the
        hints, the steps or anything about the fault. `guided` is a yes or no answer, given as a
        bool or as the word the address uses; blank or `None` keeps both kinds of lab.
        """
        words = str(q or "").split()
        wanted_difficulty = _difficulty(difficulty) if difficulty else None
        wanted_guided = _guided(guided)
        if wanted_difficulty and wanted_difficulty not in DIFFICULTIES:
            raise ValueError(f"There is no difficulty called {difficulty}.")
        wanted_type = _lab_type(type) if type else None
        labs = [
            (lab_id, lab) for lab_id, lab in self.catalog["scenarios"].items() if not is_legacy_scenario(lab_id, lab)
        ]
        if wanted_type and wanted_type not in {_lab_type(lab.get("lab_type")) for _, lab in labs}:
            raise ValueError(f"There is no lab type called {type}.")
        done = self.store.completed_labs()
        mine = self.store.my_tracks()
        results: List[Dict[str, Any]] = []
        for lab_id, lab in labs:
            lab_difficulty = _difficulty(lab.get("difficulty"))
            lab_type = _lab_type(lab.get("lab_type"))
            has_steps = bool(lab.get("walkthrough_steps"))
            if wanted_difficulty and lab_difficulty != wanted_difficulty:
                continue
            if wanted_type and lab_type != wanted_type:
                continue
            if wanted_guided is not None and wanted_guided != has_steps:
                continue
            text = self._search_text(lab)
            if any(not _starts_a_word(word, text) for word in words):
                continue
            place = self._choose_place("lab", lab_id, mine)
            results.append(
                {
                    "kind": "lab",
                    "id": lab_id,
                    "title": self._shown_title(lab),
                    "minutes": lab["estimated_minutes"],
                    "guided": has_steps,
                    "difficulty": lab_difficulty,
                    "type": lab_type,
                    "done": lab_id in done,
                    "track": place["track"] if place else None,
                    "module": place["module"] if place else None,
                }
            )
        return sorted(
            results,
            key=lambda result: (
                not _title_match(result["title"], words),
                _difficulty_rank(result["difficulty"]),
                result["title"].casefold(),
                result["id"],
            ),
        )
