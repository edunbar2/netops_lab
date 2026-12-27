"""Decide what a learner gets to see of tracks, lessons and labs.

Catalog entries hold the faults and answers next to the texts for learners. Only the functions
here pass anything on to the site, so that Challenge mode never gives the answer away early.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from netops_labs.catalog.scenarios import is_legacy_scenario
from netops_labs.gns3.interfaces import resolve_node_template_key, topology_link_rows
from netops_labs.learning.store import REMOVED, LearningStore

GUIDED = "guided"
CHALLENGE = "challenge"


class StudentView:
    def __init__(self, catalog: Dict[str, Any], store: LearningStore, host_type: str):
        self.catalog = catalog
        self.store = store
        self.host_type = host_type
        self._places = self._find_places()

    def _find_places(self) -> Dict[tuple, Dict[str, Any]]:
        """Work out where each lesson and lab sits in a track, and what comes after it."""
        places: Dict[tuple, Dict[str, Any]] = {}
        for track_id, track in self.catalog["tracks"].items():
            items = [
                (kind, item_id, module["title"])
                for module in track.get("modules", [])
                for item in module["items"]
                for kind, item_id in item.items()
            ]
            for index, (kind, item_id, module_title) in enumerate(items):
                following = items[index + 1][:2] if index + 1 < len(items) else None
                place = {"track": track_id, "track_name": track["name"], "module": module_title, "next": following}
                places.setdefault((kind, item_id), place)
        return places

    def _place(self, kind: str, item_id: str) -> Optional[Dict[str, Any]]:
        place = self._places.get((kind, item_id))
        if not place:
            return None
        return {**place, "next": self._item(*place["next"]) if place["next"] else None}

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
            "lab_count": len(path_labs or all_labs),
            "labs_done": len(self.store.completed_labs().intersection(path_labs)),
        }

    def track(self, track_id: str) -> Dict[str, Any]:
        track = self.catalog["tracks"][track_id]
        done = {"lab": self.store.completed_labs(), "lesson": self.store.finished_lessons()}
        return {
            **self._track_summary(track_id),
            "introduction": track.get("introduction") or track["summary"],
            "leads_to": [
                {"id": next_id, "name": self.catalog["tracks"][next_id]["name"]} for next_id in track["leads_to"]
            ],
            "modules": [
                {
                    "title": module["title"],
                    "goal": module["goal"],
                    "items": [
                        {**self._item(kind, item_id), "done": item_id in done[kind]}
                        for item in module["items"]
                        for kind, item_id in item.items()
                    ],
                }
                for module in track.get("modules", [])
            ],
            "extra_practice": [self._item("lab", lab_id) for lab_id in track.get("extra_practice", [])],
        }

    def lesson(self, lesson_id: str) -> Dict[str, Any]:
        return {"id": lesson_id, **self.catalog["lessons"][lesson_id], "place": self._place("lesson", lesson_id)}

    # ---------- Labs ----------

    def lab(self, lab_id: str) -> Dict[str, Any]:
        """Describe a lab before it starts."""
        lab = self.catalog["scenarios"][lab_id]
        learner = lab.get("learner", {})
        lesson_id = learner.get("lesson")
        return {
            **self._item("lab", lab_id),
            "place": self._place("lab", lab_id),
            "situation": learner.get("situation") or lab["symptom"],
            # Until a lab is rewritten for the site, its old description may name the cause.
            "rewritten": bool(learner.get("situation")),
            "teaches": learner.get("teaches") or learner.get("topic") or lab["topic"],
            "outcomes": learner.get("outcomes", []),
            "lesson": self._item("lesson", lesson_id) if lesson_id else None,
            "notes": lab["prerequisites"],
            "diagram": self._diagram(lab["topology"]),
        }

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
        view = self.lab(session["lab_id"])
        hints = learner.get("hints") or lab["hints"]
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

    @staticmethod
    def _step(step: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "title": step["title"],
            "instructions": step["instructions"],
            "command_groups": step.get("command_groups", []),
            "see": step["done_when"],
            "why": step.get("why", ""),
        }
