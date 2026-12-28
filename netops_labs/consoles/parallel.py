"""Set up several devices at once."""

from __future__ import annotations

import threading
from typing import Any, Callable, List, Optional, TypeVar

Result = TypeVar("Result")

# Devices boot at the same time anyway. This is how many are typed into at once, which keeps the
# load on the GNS3 server modest: a busy IOSvL2 switch has crashed while its config was typed.
DEVICES_AT_ONCE = 4


def run_at_once(jobs: List[Callable[[], Result]], at_once: int = DEVICES_AT_ONCE) -> List[Result]:
    """Run the jobs in threads and return their results in the order of the jobs.

    Every job gets to finish. Then the first exception, in the same order, is raised. The threads
    are daemons, so that a stuck console does not stop the program from ending.
    """
    results: List[Any] = [None] * len(jobs)
    errors: List[Optional[BaseException]] = [None] * len(jobs)
    free = threading.Semaphore(max(1, at_once))

    def run(index: int) -> None:
        try:
            results[index] = jobs[index]()
        except BaseException as exc:
            errors[index] = exc
        finally:
            free.release()

    threads = []
    for index in range(len(jobs)):
        free.acquire()
        thread = threading.Thread(target=run, args=(index,), daemon=True)
        thread.start()
        threads.append(thread)
    for thread in threads:
        # In short steps, because Windows can't interrupt a longer wait with Ctrl+C.
        while thread.is_alive():
            thread.join(0.5)
    for error in errors:
        if error:
            raise error
    return results
