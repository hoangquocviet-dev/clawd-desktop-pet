"""Lệnh hành động gửi cho Clawd và danh sách các trò."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


REMINDER_RING_SEC = 9.0
ALL_TRICK_STATES = (
    "DANCE",
    "COFFEE",
    "CODE_LAPTOP",
    "BACKFLIP",
    "SNACK",
    "CURIOUS_SCAN",
    "STRETCH",
    "GAMING",
    "HEADPHONES",
    "FISHING",
    "WIZARD",
    "READING",
    "WORKOUT",
    "SUNGLASSES",
    "PARTY",
    "RAIN_CLOUD",
    "SKATEBOARD",
    "KITE_FLYING",
)
IN_MOTION_STATES = ("HOP", "FALL", "THROWN", "CLIMB", "PEEK", "BACKFLIP", "BALL_PLAY", "CHASE_BONE")


@dataclass
class AIDirective:
    action: str
    target_id: Optional[str] = None
    side: str = "auto"  # top | left | right | auto
    expression: str = "normal"
    speech_bubble: str = ""
    duration_sec: float = 10.0
