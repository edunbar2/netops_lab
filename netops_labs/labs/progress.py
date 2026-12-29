"""Report progress while a lab is generated."""

from __future__ import annotations


class ProgressReporter:
    """Emit simple flushed progress lines for the command line."""

    def __init__(self, total_steps: int):
        self.total_steps = max(1, int(total_steps))
        self.current_step = 0

    def step(self, message: str) -> None:
        self.current_step += 1
        print(f"[{self.current_step}/{self.total_steps}] {message}", flush=True)

    def detail(self, message: str) -> None:
        print(f"  - {message}", flush=True)

    def project_created(self, project_id: str) -> None:
        """Called as soon as the GNS3 project exists, so that it can be removed if the rest fails."""

    def devices_created(self) -> None:
        """Called when GNS3 has created every device, before they are linked and started."""

    def before_start(self) -> None:
        """Called when the lab is cabled, before its devices are started."""

    def device(self, name: str, state: str) -> None:
        """Called when a device is `creating`, `starting`, `configuring`, `ready` or has a `problem`."""
