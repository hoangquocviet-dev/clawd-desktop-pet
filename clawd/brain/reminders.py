"""Hẹn giờ, nhắc việc và nhắc nghỉ mắt."""

from __future__ import annotations

import datetime
import json
import random
import time

from clawd import paths
from clawd.brain.directive import REMINDER_RING_SEC
from clawd.storage import save_text
from clawd.system.world import WorldSnapshot


class RemindersMixin:
    """Hẹn giờ, nhắc việc và nhắc nghỉ mắt."""

    @property
    def reminder_ringing(self) -> bool:
        return self.anim_t < self._reminder_ring_until

    def _load_reminders(self) -> None:
        if not paths.REMINDERS_PATH.exists():
            return
        try:
            raw = json.loads(paths.REMINDERS_PATH.read_text(encoding="utf-8"))
            self.reminders = [
                {"label": str(r["label"])[:80], "due_ts": float(r["due_ts"]), "total_sec": float(r.get("total_sec", 0.0))}
                for r in raw
                if isinstance(r, dict) and r.get("label") and r.get("due_ts")
            ]
        except Exception:
            pass

    def _save_reminders(self) -> None:
        try:
            save_text(paths.REMINDERS_PATH, json.dumps(self.reminders, ensure_ascii=False, indent=2))
        except Exception:
            pass

    @staticmethod
    def _format_span(sec: float) -> str:
        total = int(round(sec))
        if total >= 3600:
            total = int(round(total / 60.0)) * 60
        hours, rest = divmod(total, 3600)
        mins, secs = divmod(rest, 60)
        parts = [f"{n} {unit}" for n, unit in ((hours, "giờ"), (mins, "phút"), (secs, "giây")) if n]
        return " ".join(parts) or "0 giây"

    def add_reminder(self, seconds: float, label: str, at_clock: bool = False) -> None:
        sec = max(5.0, float(seconds))
        lbl = label.strip()[:80] or "Đến giờ hẹn rồi!"
        due_ts = time.time() + sec
        self.reminders.append({"label": lbl, "due_ts": due_ts, "total_sec": sec})
        self._save_reminders()
        self.gain_exp(10, "reminder")
        if at_clock:
            due = datetime.datetime.fromtimestamp(due_ts + 0.5)
            day = "hôm nay" if due.date() == datetime.date.today() else "ngày mai"
            self.say(f"Đã hẹn {due:%H:%M} {day} nhắc bạn: '{lbl}' (còn {self._format_span(sec)})!", 6.0, from_ai=True)
        else:
            self.say(f"Đã bấm giờ {self._format_span(sec)} nhắc bạn: '{lbl}'!", 4.0, from_ai=True)

    def clear_reminders(self) -> None:
        count = len(self.reminders)
        self.reminders = []
        self._save_reminders()
        self.say(f"Đã hủy {count} lời nhắc rồi nha!" if count else "Đang không có lời nhắc nào hết á!", 3.6, from_ai=True)

    def trigger_pomodoro_break(self, world: WorldSnapshot) -> None:
        """Gentle break / water / eye-rest reminder: stretch first, then hold a cup of water/coffee!"""
        self.work_seconds = 0.0
        self._pending_ai_directive = None
        self.occlusion_rect = None
        self.vx = 0.0
        self.vy = 0.0
        self.tilt_deg = 0.0
        self.state = "STRETCH"
        self.state_timer = 5.0
        self._pomodoro_followup_coffee = True
        mins = max(1, int(self.cfg.pomodoro_minutes))
        self.say(
            f"Làm việc {mins} phút rồi! Vươn vai uống ngụm nước nghỉ mắt 1 phút nha~",
            9.5,
            from_ai=True,
            important=True,
        )

    def _step_reminders(self, world: WorldSnapshot) -> None:
        if not self.reminders or self.reminder_ringing:
            return
        now = time.time()
        r0 = min(self.reminders, key=lambda r: r["due_ts"])
        if r0["due_ts"] > now:
            return
        self.reminders.remove(r0)
        self._save_reminders()
        self.explosions.append(
            {"x": self.x + self.pet_w / 2.0, "y": self.y, "age": 0.0, "hit_mouse": True, "seed": random.uniform(0.0, 6.28)}
        )
        self.ball_popups.append(
            {"x": self.x + self.pet_w / 2.0, "y": self.y - 14.0, "text": "RENG RENG!!", "age": 0.0, "big": True}
        )
        if not self._is_hard_locked() and self.state != "SLEEP":
            self.state = "PARTY"
            self.state_timer = 4.5
        msg = f"Reng reng! Đến giờ rồi: {r0['label']}"
        if now - r0["due_ts"] > 90.0:
            due = datetime.datetime.fromtimestamp(r0["due_ts"])
            when = f"{due:%H:%M}" if due.date() == datetime.date.today() else f"{due:%H:%M} ngày {due:%d/%m}"
            msg = f"Nhắc trễ nè, hẹn lúc {when}: {r0['label']}"
        self.say(msg, REMINDER_RING_SEC, from_ai=True, important=True)
        self._reminder_ring_until = self.anim_t + REMINDER_RING_SEC
        self.fired_reminders.append(msg)
