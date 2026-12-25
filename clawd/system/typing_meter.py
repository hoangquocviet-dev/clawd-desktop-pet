from __future__ import annotations

import ctypes
import threading
import time
from collections import deque

user32 = ctypes.windll.user32

# Standard printable/editing virtual-key codes (ONLY used to count keystroke rhythm; NEVER logs characters!)
_TRACKED_VKS = (
    list(range(0x30, 0x3A))  # 0-9
    + list(range(0x41, 0x5B))  # A-Z
    + [0x08, 0x0D, 0x20, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xDB, 0xDD]
)


class TypingMeter:
    """Privacy-safe typing speed meter: only counts recent keystroke timestamps in memory
    (never stores key names or text) to sync Clawd's mini laptop animation with your typing rhythm."""

    def __init__(self, window_sec: float = 3.0) -> None:
        self._window_sec = window_sec
        self._timestamps: deque[float] = deque(maxlen=120)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._enabled = True
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        # Prime GetAsyncKeyState latch bits once
        for vk in _TRACKED_VKS:
            user32.GetAsyncKeyState(vk)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.reset()

    def reset(self) -> None:
        """Clear recorded keystroke rhythm & drain pending key-press latches (e.g. after Quick Chat)."""
        with self._lock:
            self._timestamps.clear()
        for vk in _TRACKED_VKS:
            user32.GetAsyncKeyState(vk)

    def get_cps(self) -> float:
        """Return approximate keys-per-second over the last few seconds."""
        now = time.monotonic()
        cutoff = now - self._window_sec
        with self._lock:
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
            return len(self._timestamps) / self._window_sec

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if self._enabled:
                now = time.monotonic()
                pressed_count = 0
                for vk in _TRACKED_VKS:
                    # Bit 0 (0x0001): key was pressed since last poll — zero hooks, zero keylogging
                    if user32.GetAsyncKeyState(vk) & 0x0001:
                        pressed_count += 1
                if pressed_count > 0:
                    with self._lock:
                        for _ in range(min(pressed_count, 4)):
                            self._timestamps.append(now)
            self._stop_event.wait(timeout=0.12)
