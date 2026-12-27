"""Print numbered progress lines while a lab is generated."""

from __future__ import annotations


class ProgressReporter:
    """Emit simple flushed progress lines for CLI and GUI subprocess readers."""

    def __init__(self, total_steps: int):
        self.total_steps = max(1, int(total_steps))
        self.current_step = 0

    def step(self, message: str) -> None:
        self.current_step += 1
        print(f"[{self.current_step}/{self.total_steps}] {message}", flush=True)

    def detail(self, message: str) -> None:
        print(f"  - {message}", flush=True)
