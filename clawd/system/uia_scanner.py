from __future__ import annotations

import threading
import time
from typing import List, Optional, Tuple

import mss

from clawd.system.world import Rect, ScreenObject


try:
    import uiautomation as auto  # type: ignore
except Exception:
    auto = None


INTERESTING_CONTROLS = {
    "ListItemControl",
    "TreeItemControl",
    "TabItemControl",
    "ButtonControl",
    "EditControl",
    "DocumentControl",
    "HyperlinkControl",
    "MenuItemControl",
}


class UIAScanner:
    """Background thread that reads interactive UI elements inside the active window:
    1) Focused input box & its rounded container (instant, any DOM depth — e.g. chat box!)
    2) Element currently under the mouse cursor (so dragging & dropping Clawd onto any box works!)
    3) Bounded BFS of visible sidebar rows, tabs, inputs, and buttons."""

    def __init__(self, dpr: float = 1.0) -> None:
        self.dpr = max(1.0, float(dpr))
        self.own_hwnd: int = 0
        self._lock = threading.Lock()
        self._target_hwnd: int = 0
        self._target_rect: Rect = Rect(0, 0, 1920, 1080)
        self._mouse_pos: Tuple[int, int] = (0, 0)
        self._elements: List[ScreenObject] = []
        self._recent_boxes: List[ScreenObject] = []  # Focused & hovered boxes (kept warm for landing)
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._enabled: bool = True
        self._thread: threading.Thread | None = None
        self._last_bfs_ts: float = 0.0
        self._bfs_elements: List[ScreenObject] = []

    def start(self) -> None:
        if auto is None or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            with self._lock:
                self._elements = []
                self._recent_boxes = []
                self._bfs_elements = []

    def update_target(self, hwnd: int, win_rect: Rect, mouse_pos: Tuple[int, int]) -> None:
        changed = hwnd != self._target_hwnd
        self._target_hwnd = hwnd
        self._target_rect = win_rect
        self._mouse_pos = mouse_pos
        if changed:
            with self._lock:
                self._elements = []
                self._recent_boxes = []
                self._bfs_elements = []
            self._last_bfs_ts = 0.0
            self._wake_event.set()

    def get_elements(self) -> List[ScreenObject]:
        with self._lock:
            return list(self._elements)

    def _has_visible_edge(self, sct: mss.mss, r: Rect) -> bool:
        """Verify via actual screen pixels that rect r has a visible border, fill difference, or text
        near its top edge — rejects invisible transparent React/Electron layout wrapper divs!"""
        try:
            px_l = max(0, int(round((r.left + 8) * self.dpr)))
            px_r = max(px_l + 8, int(round((r.right - 8) * self.dpr)))
            px_t = max(2, int(round(r.top * self.dpr)))
            width = min(px_r - px_l, 400)
            if width < 16:
                return False

            # Capture a thin 10px strip spanning 3px ABOVE r.top to 7px BELOW r.top
            grab_box = {"left": px_l, "top": px_t - 3, "width": width, "height": 10}
            raw = sct.grab(grab_box)
            buf = raw.rgb  # RGB bytes, stride = width * 3
            stride = width * 3

            # Sample 12 evenly spaced columns across the top edge
            step = max(1, width // 12)
            edge_diffs = 0
            interior_vals: list[int] = []

            for col in range(0, width, step):
                # Pixel 2px above top edge (row 1)
                idx_above = 1 * stride + col * 3
                r_a, g_a, b_a = buf[idx_above], buf[idx_above + 1], buf[idx_above + 2]

                # Pixel right on border (row 3) and slightly inside (row 6)
                idx_on = 3 * stride + col * 3
                r_o, g_o, b_o = buf[idx_on], buf[idx_on + 1], buf[idx_on + 2]

                idx_in = 6 * stride + col * 3
                r_i, g_i, b_i = buf[idx_in], buf[idx_in + 1], buf[idx_in + 2]

                diff_border = abs(r_o - r_a) + abs(g_o - g_a) + abs(b_o - b_a)
                diff_inside = abs(r_i - r_a) + abs(g_i - g_a) + abs(b_i - b_a)
                if diff_border >= 11 or diff_inside >= 11:
                    edge_diffs += 1
                interior_vals.append(r_i + g_i + b_i)

            # Require a real continuous horizontal border (>= 7 of 12 cols), rejecting tiny icons/glyphs!
            if edge_diffs >= 7:
                return True
            return False
        except Exception:
            return False

    def _run_loop(self) -> None:
        if auto is None:
            return
        with auto.UIAutomationInitializerInThread():
            with mss.mss() as sct:
                while not self._stop_event.is_set():
                    if self._enabled and self._target_hwnd:
                        fg_rect = self._target_rect
                        hwnd = self._target_hwnd
                        mx, my = self._mouse_pos

                        # Fast probes (~5-15ms): focused chat box + element under cursor
                        fast_boxes = self._probe_focused_and_hovered(sct, hwnd, fg_rect, mx, my)

                        # Periodic BFS (~180ms max, every 2.2s): sidebar items, tabs, buttons
                        now = time.monotonic()
                        if (now - self._last_bfs_ts) >= 2.2:
                            self._last_bfs_ts = now
                            self._bfs_elements = self._scan_hwnd_bfs(sct, hwnd, fg_rect)

                        merged = self._merge_elements(fast_boxes, self._bfs_elements)
                        with self._lock:
                            if self._enabled and hwnd == self._target_hwnd:
                                self._elements = merged

                    self._wake_event.wait(timeout=0.45)
                    self._wake_event.clear()

    def _ctrl_to_rect(
        self, ctrl, fg_rect: Rect, max_h: int = 160, max_w: int = 440
    ) -> Optional[Rect]:
        try:
            if ctrl.IsOffscreen:
                return None
            br = ctrl.BoundingRectangle
            if not br or br.width() <= 0 or br.height() <= 0:
                return None
            inv = 1.0 / self.dpr
            r = Rect(
                int(round(br.left * inv)),
                int(round(br.top * inv)),
                int(round(br.right * inv)),
                int(round(br.bottom * inv)),
            )
            effective_max_w = min(max_w, int(fg_rect.width * 0.65))
            if (
                120 <= r.width <= max(220, effective_max_w)
                and 24 <= r.height <= max_h
                and r.top >= fg_rect.top + 28
                and r.bottom <= fg_rect.bottom - 8
                and r.left >= fg_rect.left
                and r.right <= fg_rect.right
            ):
                return r
        except Exception:
            pass
        return None

    def _probe_focused_and_hovered(
        self, sct: mss.mss, hwnd: int, fg_rect: Rect, mx: int, my: int
    ) -> List[ScreenObject]:
        found: List[ScreenObject] = []
        if auto is None:
            return found

        # 1. Focused control (e.g. rounded chat input box!) — allow wider up to 920px if it has a visible border!
        try:
            foc = auto.GetFocusedControl()
            if foc and getattr(foc, "NativeWindowHandle", 0) != self.own_hwnd:
                cur = foc
                for level in range(3):
                    if not cur:
                        break
                    r = self._ctrl_to_rect(cur, fg_rect, max_h=150, max_w=920)
                    if r and self._has_visible_edge(sct, r):
                        name = (cur.Name or "").strip() or "Chat Input"
                        found.append(
                            ScreenObject(
                                id=f"ui_foc_{level}",
                                kind="ui_element",
                                rect=r,
                                hwnd=hwnd,
                                title=name[:40],
                                z_order=5,
                            )
                        )
                        break
                    cur = cur.GetParentControl()
        except Exception:
            pass

        # 2. Live control directly under mouse cursor (only if visibly drawn on screen!)
        try:
            px = int(round(mx * self.dpr))
            py = int(round(my * self.dpr))
            hov = auto.ControlFromPoint(px, py)
            if hov and getattr(hov, "NativeWindowHandle", 0) != self.own_hwnd:
                ctype = getattr(hov, "ControlTypeName", "")
                if ctype in INTERESTING_CONTROLS:
                    r = self._ctrl_to_rect(hov, fg_rect, max_h=110, max_w=440)
                    name = (hov.Name or "").strip()
                    if r and name and self._has_visible_edge(sct, r):
                        found.append(
                            ScreenObject(
                                id="ui_hov_0",
                                kind="ui_element",
                                rect=r,
                                hwnd=hwnd,
                                title=name[:40],
                                z_order=6,
                            )
                        )
        except Exception:
            pass

        return found

    def _merge_elements(
        self, fast_boxes: List[ScreenObject], bfs_boxes: List[ScreenObject]
    ) -> List[ScreenObject]:
        merged: List[ScreenObject] = []
        seen: set[tuple[int, int, int, int]] = set()
        for obj in fast_boxes + bfs_boxes:
            r = obj.rect
            sig = (r.left // 8, r.top // 8, r.right // 8, r.bottom // 8)
            if sig not in seen:
                seen.add(sig)
                merged.append(obj)
        return merged[:30]

    def _scan_hwnd_bfs(self, sct: mss.mss, hwnd: int, fg_rect: Rect) -> List[ScreenObject]:
        results: List[ScreenObject] = []
        if auto is None:
            return results

        start_ts = time.monotonic()
        max_time = 0.20
        max_nodes = 320
        max_results = 22
        visited = 0

        try:
            root = auto.ControlFromHandle(hwnd)
            if not root:
                return results

            queue: list[tuple[object, int]] = [(root, 0)]
            seen_rects: set[tuple[int, int, int, int]] = set()

            while queue and visited < max_nodes and len(results) < max_results:
                if (time.monotonic() - start_ts) > max_time:
                    break
                ctrl, depth = queue.pop(0)
                visited += 1
                if depth > 16:
                    continue

                if depth > 0:
                    try:
                        ctype = ctrl.ControlTypeName
                        if ctype in INTERESTING_CONTROLS:
                            name = (ctrl.Name or "").strip()
                            if name:
                                max_w = 880 if ctype == "EditControl" else 420
                                r = self._ctrl_to_rect(ctrl, fg_rect, max_h=120, max_w=max_w)
                                if r and self._has_visible_edge(sct, r):
                                    sig = (r.left // 8, r.top // 8, r.right // 8, r.bottom // 8)
                                    if sig not in seen_rects:
                                        seen_rects.add(sig)
                                        results.append(
                                            ScreenObject(
                                                id=f"ui_{len(results)}",
                                                kind="ui_element",
                                                rect=r,
                                                hwnd=hwnd,
                                                title=name[:40],
                                                z_order=10,
                                            )
                                        )
                    except Exception:
                        pass

                try:
                    children = ctrl.GetChildren()
                    for ch in children[:24]:
                        queue.append((ch, depth + 1))
                except Exception:
                    pass
        except Exception:
            pass

        return results
