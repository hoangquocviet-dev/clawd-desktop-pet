from __future__ import annotations

from typing import Optional

import mss

from clawd.system.world import Rect


def _find_ledge_in_rgb_bytes(
    buf: bytes,
    width: int,
    height: int,
    strip_left: int,
    strip_top: int,
    start_row: int = 4,
) -> Optional[Rect]:
    """Scan downward through an RGB image strip to find the first continuous horizontal
    box/card/input-bar top border (ignores jagged text lines!)."""
    if width < 64 or height < start_row + 8:
        return None
    stride = width * 3
    # Sample 18 evenly spaced columns across the horizontal strip
    n_cols = 18
    cols = [int(4 + i * (width - 9) / (n_cols - 1)) for i in range(n_cols)]

    for row in range(start_row, height - 3):
        above_off = (row - 2) * stride
        on_off = row * stride

        border_hits = 0
        # Verify horizontal smoothness (a real box border has uniform color across cols,
        # whereas text has large brightness jumps between letters and gaps!)
        on_lumas: list[int] = []
        above_lumas: list[int] = []

        for c in cols:
            ia = above_off + c * 3
            io = on_off + c * 3

            ra, ga, ba = buf[ia], buf[ia + 1], buf[ia + 2]
            ro, go, bo = buf[io], buf[io + 1], buf[io + 2]

            diff_on = abs(ro - ra) + abs(go - ga) + abs(bo - ba)
            if diff_on >= 12:
                border_hits += 1

            on_lumas.append(ro + go + bo)
            above_lumas.append(ra + ga + ba)

        # Require >= 82% of columns to show the border right on `row` (0px gap!)
        if border_hits >= int(n_cols * 0.82):
            on_lumas.sort()
            above_lumas.sort()
            on_spread = on_lumas[-2] - on_lumas[1]
            above_spread = above_lumas[-2] - above_lumas[1]
            if on_spread <= 36 and above_spread <= 36:
                y_world = strip_top + row + 1
                return Rect(strip_left - 220, y_world, strip_left + width + 220, y_world + 90)
    return None


def _trace_horizontal_span(
    sct: mss.mss,
    x_center_px: int,
    y_px: int,
    screen_w_px: int,
) -> tuple[int, int]:
    """Trace left & right along y_px to measure the exact visible width of the card/chat box."""
    half = 480
    left_px = max(0, x_center_px - half)
    right_px = min(screen_w_px, x_center_px + half)
    w = right_px - left_px
    if w < 40 or y_px < 4:
        return (max(0, x_center_px - 180), min(screen_w_px, x_center_px + 180))

    raw = sct.grab({"left": left_px, "top": y_px - 3, "width": w, "height": 8})
    buf = raw.rgb
    stride = w * 3
    mid_col = min(w - 1, max(0, x_center_px - left_px))

    def _is_edge_col(col: int) -> bool:
        ia = 0 * stride + col * 3
        io = 3 * stride + col * 3
        ib = 7 * stride + col * 3
        d1 = abs(buf[io] - buf[ia]) + abs(buf[io + 1] - buf[ia + 1]) + abs(buf[io + 2] - buf[ia + 2])
        d2 = abs(buf[ib] - buf[ia]) + abs(buf[ib + 1] - buf[ia + 1]) + abs(buf[ib + 2] - buf[ia + 2])
        return d1 >= 10 or d2 >= 10

    # Walk left until edge ends (allow small 8px gaps for rounded corners/highlights)
    lx = mid_col
    gap = 0
    for c in range(mid_col, -1, -2):
        if _is_edge_col(c):
            lx = c
            gap = 0
        else:
            gap += 2
            if gap > 14:
                break

    rx = mid_col
    gap = 0
    for c in range(mid_col, w, 2):
        if _is_edge_col(c):
            rx = c
            gap = 0
        else:
            gap += 2
            if gap > 14:
                break

    return (left_px + lx, left_px + rx)


def is_visual_ledge_still_there(
    x_center: float,
    y_ledge: float,
    pet_w: float = 36.0,
    dpr: float = 1.0,
) -> bool:
    """Fast (<0.4ms) verification that the horizontal border has NOT scrolled away.
    Samples wings to the left & right of Clawd's body so Clawd's own sprite never fakes an edge!"""
    wing_w = 32
    half_clear = pet_w / 2.0 + 4.0
    strip_top = max(4, int(round((y_ledge - 5.0) * dpr)))
    strip_h = int(round(14.0 * dpr))

    try:
        with mss.mss() as sct:
            for side in (-1, 1):
                wx = (x_center - half_clear - wing_w) if side < 0 else (x_center + half_clear)
                sl = max(0, int(round(wx * dpr)))
                raw = sct.grab(
                    {
                        "left": sl,
                        "top": strip_top,
                        "width": int(round(wing_w * dpr)),
                        "height": strip_h,
                    }
                )
                buf = raw.rgb
                w = raw.width
                h = raw.height
                stride = w * 3
                cols = [int(2 + i * (w - 5) / 6.0) for i in range(7)]
                for row in range(3, h - 4):
                    above_off = (row - 3) * stride
                    on_off = row * stride
                    below_off = (row + 3) * stride
                    hits = 0
                    on_lumas: list[int] = []
                    for c in cols:
                        ia, io, ib = above_off + c * 3, on_off + c * 3, below_off + c * 3
                        d1 = abs(buf[io] - buf[ia]) + abs(buf[io + 1] - buf[ia + 1]) + abs(buf[io + 2] - buf[ia + 2])
                        d2 = abs(buf[ib] - buf[ia]) + abs(buf[ib + 1] - buf[ia + 1]) + abs(buf[ib + 2] - buf[ia + 2])
                        if d1 >= 11 or d2 >= 11:
                            hits += 1
                        on_lumas.append(buf[io] + buf[io + 1] + buf[io + 2])
                    on_lumas.sort()
                    if hits >= 5 and (on_lumas[-2] - on_lumas[1]) <= 36:
                        return True
        return False
    except Exception:
        return True


def find_visual_ledge_below(
    x_center: float,
    y_feet: float,
    max_y: float,
    screen_w: int = 1920,
    dpr: float = 1.0,
) -> Optional[Rect]:
    """Capture a narrow vertical strip directly below Clawd's feet and locate the nearest
    visible horizontal card/chat-input border (plus exact left-right span) so Clawd lands
    pixel-perfectly on Claude Code, Antigravity, ChatGPT, Discord, or any dark/light box."""
    strip_w = 96
    x_center_px = int(round(x_center * dpr))
    strip_left = max(0, int(round((x_center - strip_w / 2.0) * dpr)))
    strip_top = max(4, int(round((y_feet + 3.0) * dpr)))
    strip_bottom = int(round(max_y * dpr))
    strip_h = strip_bottom - strip_top
    if strip_h < 14:
        return None

    try:
        with mss.mss() as sct:
            raw = sct.grab(
                {
                    "left": strip_left,
                    "top": strip_top,
                    "width": int(round(strip_w * dpr)),
                    "height": strip_h,
                }
            )
            found = _find_ledge_in_rgb_bytes(
                raw.rgb,
                raw.width,
                raw.height,
                strip_left,
                strip_top,
                start_row=4,
            )
            if found is None:
                return None
            # Measure exact horizontal bounds of the detected border!
            lx, rx = _trace_horizontal_span(sct, x_center_px, found.top, int(round(screen_w * dpr)))
            if (rx - lx) < 60:
                return None
            exact_rect = Rect(lx, found.top, rx, found.top + int(round(90 * dpr)))
            return exact_rect.scaled(1.0 / max(1.0, dpr))
    except Exception:
        return None
