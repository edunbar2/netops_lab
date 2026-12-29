"""Stand-ins for the processes in which the runner tries its labs."""

from __future__ import annotations

import argparse
import contextlib
import io
from multiprocessing import Pipe
from typing import Any, Dict

from tools import lab_runs


class LabRunInThisProcess(lab_runs.LabRun):
    """Tries the whole lab when it is started, so that a test can patch what the trial uses."""

    def _start(self, options: argparse.Namespace, catalog: Dict[str, Any]) -> None:
        self.news, news = Pipe(duplex=False)
        with self.log.open("a", encoding="utf-8") as file, contextlib.redirect_stdout(file):
            with contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(SystemExit):
                what = (options, catalog, self.lab_id, self.name)
                lab_runs._try_and_tell(news, lambda stage: news.send(("stage", stage)), *what)
        news.close()

    def close(self) -> None:
        self.news.close()
