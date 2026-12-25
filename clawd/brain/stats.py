"""Chỉ số ăn/nước/ngủ, cấp độ và việc lưu chúng."""

from __future__ import annotations

import json
import random

from clawd import paths
from clawd.storage import save_text


class StatsMixin:
    """Chỉ số ăn/nước/ngủ, cấp độ và việc lưu chúng."""

    def _load_stats(self) -> None:
        if not paths.STATS_PATH.exists():
            return
        try:
            data = json.loads(paths.STATS_PATH.read_text(encoding="utf-8"))
            self.health = max(10.0, min(100.0, float(data.get("health", 100.0))))
            self.hunger = max(5.0, min(100.0, float(data.get("hunger", 86.0))))
            self.thirst = max(5.0, min(100.0, float(data.get("thirst", 82.0))))
            self.energy = max(5.0, min(100.0, float(data.get("energy", 90.0))))
            self.stubborn = max(0.0, min(100.0, float(data.get("stubborn", 0.0))))
            self.ball_best_combo = max(0, int(data.get("ball_best_combo", 0)))
            self.level = max(1, int(data.get("level", 1)))
            self.exp = max(0, int(data.get("exp", 0)))
        except Exception:
            pass

    def save_stats(self) -> None:
        try:
            save_text(
                paths.STATS_PATH,
                json.dumps(
                    {
                        "health": round(self.health, 1),
                        "hunger": round(self.hunger, 1),
                        "thirst": round(self.thirst, 1),
                        "energy": round(self.energy, 1),
                        "stubborn": round(self.stubborn, 1),
                        "ball_best_combo": int(self.ball_best_combo),
                        "level": int(self.level),
                        "exp": int(self.exp),
                    },
                    indent=2,
                ),
            )
        except Exception:
            pass

    def exp_for_next_level(self) -> int:
        return 100 * max(1, self.level)

    def gain_exp(self, amount: int, reason: str = "") -> None:
        if amount <= 0:
            return
        self.exp += int(amount)
        leveled = False
        while self.exp >= self.exp_for_next_level():
            self.exp -= self.exp_for_next_level()
            self.level += 1
            leveled = True
        if leveled:
            self.save_stats()
            self.ball_popups.append(
                {"x": self.x + self.pet_w / 2.0, "y": self.y - 16.0, "text": f"LEVEL UP! Lv.{self.level}", "age": 0.0, "big": True}
            )
            self.explosions.append(
                {"x": self.x + self.pet_w / 2.0, "y": self.y, "age": 0.0, "hit_mouse": True, "seed": random.uniform(0.0, 6.28)}
            )
            unlock_msg = ""
            if self.level == 2:
                unlock_msg = " Mở khóa Khăn choàng Siêu nhân đỏ!"
            elif self.level == 4:
                unlock_msg = " Mở khóa Vương miện Vàng!"
            elif self.level == 6:
                unlock_msg = " Mở khóa Hào quang Sao lấp lánh!"
            self.say(f"Lên cấp Lv.{self.level} rồi nè!!{unlock_msg}", 4.5, from_ai=True, important=True)
