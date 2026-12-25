"""Luồng nền đọc trạng thái màn hình."""

from __future__ import annotations

import threading
from typing import Optional

from clawd.config import PetConfig
from clawd.system.perception import Win32Perception
from clawd.system.world import WorldSnapshot


class _BackgroundWorldPoller:
    """Runs Win32 EnumWindows / Desktop-icon polling off the Qt UI thread so 60-80 FPS
    animations (soccer ball, dog bone, kites, rockets) NEVER hitch or stutter!"""

    def __init__(self, perception: Win32Perception, cfg: PetConfig) -> None:
        self._perception = perception
        self._cfg = cfg
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._latest: Optional[WorldSnapshot] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def get_latest(self) -> Optional[WorldSnapshot]:
        with self._lock:
            return self._latest

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                snap = self._perception.poll(include_icons=self._cfg.enable_desktop_icons)
                with self._lock:
                    self._latest = snap
            except Exception:
                pass
            self._stop.wait(timeout=0.22)
