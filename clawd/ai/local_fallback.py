"""Tự chọn hành động khi không gọi được AI."""

from __future__ import annotations

import random

from clawd.brain.directive import AIDirective
from clawd.system.world import WorldSnapshot


class LocalFallbackMixin:
    """Tự chọn hành động khi không gọi được AI."""

    def _local_smart_fallback(self, world: WorldSnapshot) -> AIDirective:
        """Context-aware local director so Clawd feels alive even without an API key."""
        self.last_status = (
            "Đang ở chế độ không dùng AI, Clawd tự chọn hành động"
            if self.cfg.ai_provider == "local_only"
            else "Không gọi được AI, Clawd tự chọn hành động"
        )
        if world.idle_seconds > 120:
            return AIDirective(action="SLEEP", speech_bubble="Zzz... ngủ chút nha", duration_sec=15.0)

        if world.popups and random.random() < 0.35:
            p = world.popups[0]
            return AIDirective(
                action=random.choice(["PEEK_BEHIND", "SIT_ON", "CLIMB", "WALK", "HAPPY"]),
                target_id=p.id,
                side="auto",
                expression="curious",
                speech_bubble=random.choice(["Popup gì đây ta?", "Để tui ngó thử coi!", "Hmm...", ""]),
                duration_sec=9.0,
            )

        fg = world.foreground_window
        proc = (fg.process_name.lower() if fg else "")
        title = (fg.title.lower() if fg else "")

        if any(k in proc for k in ("code", "pycharm", "idea", "windowsterminal", "powershell", "cmd", "cursor", "antigravity")):
            return AIDirective(
                action=random.choice([
                    "COFFEE", "CURIOUS_SCAN", "WIZARD",
                    "HEADPHONES", "FISHING", "STRETCH", "WORKOUT", "SUNGLASSES", "SKATEBOARD",
                ]),
                target_id=fg.id if fg else None,
                side=random.choice(["top", "right"]),
                expression="curious",
                speech_bubble=random.choice([
                    "Úm ba la hết sạch bug!",
                    "Làm ngụm cà phê nạp caffeine~",
                    "Đang ngồi câu bug đây!",
                    "Đọc docs kỹ lắm nha~",
                ]),
                duration_sec=10.0,
            )

        if any(k in title for k in ("youtube", "netflix", "twitch", "tiktok", "spotify")):
            return AIDirective(
                action=random.choice(["SNACK", "DANCE", "HEADPHONES", "GAMING", "PARTY", "SKATEBOARD", "SUNGLASSES"]),
                target_id=fg.id if fg else None,
                side="right",
                expression="happy",
                speech_bubble=random.choice(["Gặm bánh xem ké với!", "Chill lo-fi quá~", "Tung pháo giấy ăn mừng!"]),
                duration_sec=10.0,
            )

        if world.desktop_icons and random.random() < 0.45:
            ic = random.choice(world.desktop_icons)
            label = ic.title[:22]
            return AIDirective(
                action=random.choice(["ICON_HOP", "PEEK_BEHIND"]),
                target_id=ic.id,
                side="auto",
                expression="happy",
                speech_bubble=random.choice([
                    f"Nhảy lên {label} nè!",
                    f"Đố tìm thấy tui sau {label}!",
                    f"Ngồi nhờ lên {label} chút nha~",
                ]),
                duration_sec=8.0,
            )

        if fg:
            return AIDirective(
                action=random.choice(["PEEK_BEHIND", "SIT_ON", "WALK", "CHASE_MOUSE"]),
                target_id=fg.id,
                side="auto",
                speech_bubble=random.choice(["", "Hôm nay làm gì thế?", "Tui đang đi tuần màn hình!"]),
                duration_sec=9.0,
            )

        return AIDirective(action="WALK", duration_sec=6.0)
