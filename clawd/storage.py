"""Ghi file dữ liệu an toàn trên một luồng nền, để ổ đĩa chậm không làm Clawd khựng hình."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path


def write_text_atomic(path: Path, text: str) -> None:
    """Write to a temp file then swap it in, so a crash or power loss never leaves a half-written file."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.02)


class _BackgroundSaver:
    """Writes files one at a time; when a file is saved again before its turn, only the newest text is written."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._pending: dict[Path, str] = {}
        self._writing = False
        self._thread: threading.Thread | None = None

    def save(self, path: Path, text: str) -> None:
        with self._cond:
            self._pending[path] = text
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()
            self._cond.notify_all()

    def flush(self, timeout: float = 5.0) -> bool:
        with self._cond:
            return self._cond.wait_for(lambda: not self._pending and not self._writing, timeout)

    def _loop(self) -> None:
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._pending)
                path = next(iter(self._pending))
                text = self._pending.pop(path)
                self._writing = True
            try:
                write_text_atomic(path, text)
            except OSError:
                pass
            finally:
                with self._cond:
                    self._writing = False
                    self._cond.notify_all()


_saver = _BackgroundSaver()


def save_text(path: Path, text: str) -> None:
    """Queue a file to be written; returns immediately."""
    _saver.save(path, text)


def flush_saves(timeout: float = 5.0) -> bool:
    """Wait until every queued file is on disk (call before quitting)."""
    return _saver.flush(timeout)
