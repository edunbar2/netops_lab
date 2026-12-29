"""Apply a scenario's faults to a topology and its device configs."""

from __future__ import annotations

import copy
import re
from typing import Any, Dict, Tuple

from netops_labs.labs.config_rendering import render_configs
from netops_labs.labs.nested_data import append_nested_value, delete_nested_value, extend_nested_value, set_nested_value


def apply_data_patches(
    topology: Dict[str, Any], scenario: Dict[str, Any], patch_field: str = "data_patches"
) -> Dict[str, Any]:
    """Return a copy of topology changed by the patches in scenario[patch_field].

    `data_patches` produce the state the learner starts from. The optional
    `solution_data_patches` produce the finished state for the answer key, which
    build labs need because their goal is not part of the shared topology.
    Both start from the unmodified topology.
    """
    modified = copy.deepcopy(topology)

    for idx, patch in enumerate(scenario.get(patch_field, []), start=1):
        device = patch.get("device")
        if device not in modified["nodes"]:
            raise SystemExit(f"Data patch {idx}: unknown device {device!r}")

        node = modified["nodes"][device]
        action = patch["action"]
        # Paths are relative to the node object unless they explicitly start with "topology."
        if patch["path"].startswith("topology."):
            target_obj = modified
            path = patch["path"][len("topology.") :]
        else:
            target_obj = node
            path = patch["path"]

        try:
            if action == "set":
                set_nested_value(target_obj, path, patch["value"])
            elif action == "delete":
                delete_nested_value(target_obj, path)
            elif action == "append":
                append_nested_value(target_obj, path, patch["value"])
            elif action == "extend":
                extend_nested_value(target_obj, path, patch["values"])
            else:
                raise ValueError(f"Unsupported data patch action: {action}")
        except Exception as exc:
            raise SystemExit(f"Data patch {idx} failed on {device}: {exc}") from exc

    return modified


def apply_text_patches(configs: Dict[str, str], scenario: Dict[str, Any]) -> Dict[str, str]:
    patched = dict(configs)
    for idx, patch in enumerate(scenario.get("config_patches", []), start=1):
        device = patch["device"]
        if device not in patched:
            raise SystemExit(f"Text patch {idx}: unknown device {device!r}")

        before = patched[device]
        action = patch["action"]
        if action == "replace":
            find, replacement = patch["find"], patch["replace"]
            if find not in before:
                raise SystemExit(f"Text patch {idx}: string not found on {device}: {find!r}")
            patched[device] = before.replace(find, replacement, patch.get("count", 1))
        elif action == "remove":
            find = patch["find"]
            if find not in before:
                raise SystemExit(f"Text patch {idx}: string not found on {device}: {find!r}")
            patched[device] = before.replace(find, "", patch.get("count", 1))
        elif action == "append":
            patched[device] = before.rstrip() + "\n" + patch["text"].rstrip() + "\n"
        elif action == "append_before_end":
            text = patch["text"].rstrip()
            if "\nend\n" in before:
                patched[device] = before.replace("\nend\n", f"\n{text}\nend\n", 1)
            else:
                patched[device] = before.rstrip() + f"\n{text}\nend\n"
        elif action == "regex_replace":
            patched_text, n = re.subn(
                patch["pattern"], patch["replace"], before, count=patch.get("count", 1), flags=re.MULTILINE
            )
            if n == 0:
                raise SystemExit(f"Text patch {idx}: regex matched nothing on {device}: {patch['pattern']!r}")
            patched[device] = patched_text
        else:
            raise SystemExit(f"Text patch {idx}: unsupported action {action!r}")

    return patched


def render_start_and_finish(
    environment: Any, topology: Dict[str, Any], lab: Dict[str, Any], host_type: str
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Return the configurations of a lab at the start and at the end, by device."""
    start = apply_text_patches(render_configs(environment, apply_data_patches(topology, lab), host_type), lab)
    finished = render_configs(environment, apply_data_patches(topology, lab, "solution_data_patches"), host_type)
    return start, finished
