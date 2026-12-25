"""Mô tả màn hình: hình chữ nhật, vật thể, ảnh chụp trạng thái."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    @property
    def cx(self) -> float:
        return (self.left + self.right) / 2.0

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) / 2.0

    def contains(self, x: float, y: float) -> bool:
        return self.left <= x <= self.right and self.top <= y <= self.bottom

    def intersects(self, other: "Rect") -> bool:
        return not (
            self.right <= other.left
            or self.left >= other.right
            or self.bottom <= other.top
            or self.top >= other.bottom
        )

    def to_tuple(self) -> Tuple[int, int, int, int]:
        return (self.left, self.top, self.right, self.bottom)

    def scaled(self, factor: float) -> "Rect":
        if abs(factor - 1.0) < 1e-3:
            return self
        return Rect(
            int(round(self.left * factor)),
            int(round(self.top * factor)),
            int(round(self.right * factor)),
            int(round(self.bottom * factor)),
        )


@dataclass
class ScreenObject:
    id: str
    kind: str  # "window" | "popup" | "icon" | "taskbar"
    rect: Rect
    hwnd: int = 0
    title: str = ""
    process_name: str = ""
    z_order: int = 0  # 0 = topmost visible
    is_foreground: bool = False


@dataclass
class WorldSnapshot:
    virtual_rect: Rect
    primary_rect: Rect
    taskbar: Rect
    work_desk: Rect = field(default_factory=lambda: Rect(590, 1004, 678, 1032))
    sleep_bed: Rect = field(default_factory=lambda: Rect(522, 1018, 576, 1032))
    music_spot: Rect = field(default_factory=lambda: Rect(1620, 1006, 1692, 1032))
    tray_overflow_rect: Optional[Rect] = None
    windows: List[ScreenObject] = field(default_factory=list)
    popups: List[ScreenObject] = field(default_factory=list)
    desktop_icons: List[ScreenObject] = field(default_factory=list)
    covered_icons: List[ScreenObject] = field(default_factory=list)
    ui_elements: List[ScreenObject] = field(default_factory=list)
    new_popups: List[ScreenObject] = field(default_factory=list)
    foreground_window: Optional[ScreenObject] = None
    is_fullscreen_app: bool = False
    idle_seconds: float = 0.0
    mouse_pos: Tuple[int, int] = (0, 0)

    def all_objects(self) -> List[ScreenObject]:
        return self.popups + self.ui_elements + self.windows + self.desktop_icons

    def find_by_id(self, obj_id: str) -> Optional[ScreenObject]:
        if not obj_id:
            return None
        for obj in self.all_objects():
            if obj.id == obj_id:
                return obj
        # Fallback: if AI passed an app/icon title instead of raw id, resolve fuzzily!
        return self.find_by_query(obj_id)

    def find_by_query(self, query: str) -> Optional[ScreenObject]:
        """Smart fuzzy matcher across all visible Desktop icons, windows, popups & UI elements
        (handles Vietnamese/English aliases, accents, abbreviations, and partial app names)."""
        import unicodedata

        def _norm(s: str) -> str:
            s = s.lower().replace("đ", "d")
            s = unicodedata.normalize("NFD", s)
            return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").strip()

        q = _norm(query)
        if not q or len(q) < 2:
            return None

        aliases = {
            "thung rac": ["recycle bin"],
            "may tinh": ["this pc", "my computer"],
            "trinh duyet": ["chrome", "coc coc", "edge"],
            "coc coc": ["coc coc"],
            "coccoc": ["coc coc"],
            "chrome": ["google chrome", "chrome"],
            "edge": ["microsoft edge", "edge"],
            "giuong": ["clawd bed", "bed"],
            "cay nuoc": ["clawd water", "water"],
            "ban an": ["clawd dining", "dining"],
            "ban hoc": ["clawd study", "study"],
            "vpn": ["openvpn", "vpn"],
            "ultraview": ["ultraviewer", "ultraview"],
            "pdf": ["wps pdf", "pdf"],
            "wps": ["wps office", "wps pdf", "wps"],
            "docker": ["docker desktop", "docker"],
            "discord": ["discord"],
            "postman": ["postman"],
            "zalo": ["zalo"],
            "vscode": ["visual studio code", "code"],
            "vs code": ["visual studio code", "code"],
            "cap nhat": ["windows update"],
        }
        terms = [q]
        for k, vals in aliases.items():
            if k in q:
                terms.extend(vals)

        # Prefer Desktop icons & windows over tiny UI elements
        pool = self.desktop_icons + self.popups + self.windows + self.ui_elements
        best_obj: Optional[ScreenObject] = None
        best_score = 0
        for obj in pool:
            t_norm = _norm(obj.title)
            p_norm = _norm(obj.process_name.replace(".exe", ""))
            if not t_norm and not p_norm:
                continue
            score = 0
            # Direct match against the user's actual query beats alias expansions!
            if q == t_norm or (p_norm and q == p_norm):
                score = 130
            elif len(t_norm) >= 3 and t_norm in q:
                score = 110 + min(20, len(t_norm))
            elif len(q) >= 3 and q in t_norm:
                score = 105 + min(20, len(q))
            for term in terms[1:]:
                if term == t_norm or (p_norm and term == p_norm):
                    score = max(score, 95)
                elif term in t_norm:
                    score = max(score, 75 + min(18, len(term)))
                elif len(t_norm) >= 3 and t_norm in term:
                    score = max(score, 65 + min(18, len(t_norm)))
                elif p_norm and len(p_norm) >= 3 and (term in p_norm or p_norm in term):
                    score = max(score, 60)
            if score > best_score:
                best_score = score
                best_obj = obj
        return best_obj if best_score >= 60 else None
