"""Background execution helper for Qt. Callbacks always run on the GUI thread."""
from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot

log = logging.getLogger(__name__)


class _Relay(QObject):
    """Lives in the GUI thread; queued delivery guarantees callbacks run there."""
    deliver = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.deliver.connect(self._run, Qt.QueuedConnection)

    @Slot(object, object)
    def _run(self, fn, arg):
        try:
            fn(arg)
        except Exception:  # noqa: BLE001
            log.exception("Callback failed")


_relay: _Relay | None = None


class _Job(QRunnable):
    def __init__(self, fn, on_done, on_error):
        super().__init__()
        self.fn, self.on_done, self.on_error = fn, on_done, on_error

    def run(self):
        assert _relay is not None
        try:
            res = self.fn()
        except Exception as e:  # noqa: BLE001 - surfaced to UI
            log.error("Background job failed: %s\n%s", e, traceback.format_exc())
            if self.on_error:
                _relay.deliver.emit(self.on_error, str(e))
            return
        if self.on_done:
            _relay.deliver.emit(self.on_done, res)


def run_async(fn: Callable[[], Any], on_done: Callable[[Any], None] | None = None,
              on_error: Callable[[str], None] | None = None) -> None:
    global _relay
    if _relay is None:
        _relay = _Relay()  # first call happens on the GUI thread
    QThreadPool.globalInstance().start(_Job(fn, on_done, on_error))
