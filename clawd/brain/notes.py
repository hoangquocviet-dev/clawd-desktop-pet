"""Giấy nhớ dán trên Desktop."""

from __future__ import annotations

import json
import random

from clawd import paths
from clawd.storage import save_text
from clawd.system.world import WorldSnapshot

MAX_NOTES = 8


class NotesMixin:
    """Giấy nhớ dán trên Desktop."""

    def _load_sticky_notes(self) -> None:
        if not paths.NOTES_PATH.exists():
            return
        try:
            raw = json.loads(paths.NOTES_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                self.sticky_notes = [n for n in raw if isinstance(n, dict) and n.get("text")][:MAX_NOTES]
        except Exception:
            pass

    def save_sticky_notes(self) -> None:
        try:
            save_text(paths.NOTES_PATH, json.dumps(self.sticky_notes, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def notes_full(self) -> bool:
        """Say so when the board has no room left, instead of dropping an old note."""
        if len(self.sticky_notes) < MAX_NOTES:
            return False
        self.say(f"Đủ {MAX_NOTES} tờ giấy nhớ rồi, đánh dấu xong bớt 1 tờ rồi dán tiếp nha!", 5.0, from_ai=True)
        return True

    def _free_note_pos(self, world: WorldSnapshot) -> tuple[int, int]:
        pr = world.primary_rect
        taken = [(n.get("x", -9999), n.get("y", -9999)) for n in self.sticky_notes]
        nx = ny = 0
        for idx in range(MAX_NOTES):
            nx = int(max(pr.left + 120, pr.right - 340 - (idx % 3) * 165))
            ny = int(max(pr.top + 115, pr.top + 120 + (idx // 3) * 95))
            if not any(abs(nx - x) < 40 and abs(ny - y) < 40 for x, y in taken):
                break
        return nx, ny

    def add_sticky_note(self, text: str, world: WorldSnapshot) -> None:
        clean = text.strip()[:120]
        if not clean or self.notes_full():
            return
        nx, ny = self._free_note_pos(world)
        nid = f"note_{int(random.random() * 1000000)}"
        self.sticky_notes.append({"id": nid, "text": clean, "x": nx, "y": ny})
        self.save_sticky_notes()
        self.gain_exp(12, "note")
        self.say(f"Đã dán tờ giấy nhớ lên Desktop: '{clean[:28]}'", 3.6, from_ai=True)

    def complete_sticky_note(self, note_id: str) -> None:
        before = len(self.sticky_notes)
        self.sticky_notes = [n for n in self.sticky_notes if n.get("id") != note_id]
        if len(self.sticky_notes) < before:
            self.save_sticky_notes()
            self.gain_exp(20, "note_done")
            self.explosions.append(
                {"x": self.x + self.pet_w / 2.0, "y": self.y, "age": 0.0, "hit_mouse": True, "seed": random.uniform(0.0, 6.28)}
            )
            self.say("Xong việc rồi! Xé giấy nhớ ăn mừng thôi!!", 3.2, from_ai=True)
