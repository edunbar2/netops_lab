"""Read and change values inside nested catalog data by path."""

from __future__ import annotations

from typing import Any, List


def get_nested_value(data: Any, path: str) -> Any:
    current = data
    for part in path.split("."):
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current[part]
    return current


def set_nested_value(data: Any, path: str, value: Any) -> None:
    parts = path.split(".")
    current = data
    for part in parts[:-1]:
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current.setdefault(part, {})
    last = parts[-1]
    if isinstance(current, list):
        current[int(last)] = value
    else:
        current[last] = value


def delete_nested_value(data: Any, path: str) -> None:
    parts = path.split(".")
    current = data
    for part in parts[:-1]:
        current = current[int(part)] if isinstance(current, list) else current[part]
    last = parts[-1]
    if isinstance(current, list):
        del current[int(last)]
    else:
        del current[last]


def append_nested_value(data: Any, path: str, value: Any) -> None:
    target = get_nested_value(data, path)
    if not isinstance(target, list):
        raise ValueError(f"Target is not a list: {path}")
    target.append(value)


def extend_nested_value(data: Any, path: str, values: List[Any]) -> None:
    target = get_nested_value(data, path)
    if not isinstance(target, list):
        raise ValueError(f"Target is not a list: {path}")
    target.extend(values)
