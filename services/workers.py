"""Background execution helper for Qt."""
from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

log = logging.getLogger(__name__)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, fn: Callable[[], Any]):
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self):
        try:
            res = self.fn()
        except Exception as e:  # noqa: BLE001 - surfaced to UI
            log.error("Background job failed: %s\n%s", e, traceback.format_exc())
            self.signals.failed.emit(str(e))
            return
        self.signals.done.emit(res)


_jobs: set[_Job] = set()


def run_async(fn: Callable[[], Any], on_done: Callable[[Any], None] | None = None,
              on_error: Callable[[str], None] | None = None) -> None:
    job = _Job(fn)
    _jobs.add(job)  # keep Python wrapper alive

    def cleanup():
        _jobs.discard(job)

    job.signals.done.connect(lambda r: (on_done(r) if on_done else None, cleanup()))
    job.signals.failed.connect(lambda m: (on_error(m) if on_error else None, cleanup()))
    QThreadPool.globalInstance().start(job)
