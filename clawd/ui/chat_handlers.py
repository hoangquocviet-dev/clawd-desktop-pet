"""Nhận câu hỏi từ ô chat và hiện câu trả lời."""

from __future__ import annotations

import time
from typing import Optional

from clawd.brain.directive import AIDirective, IN_MOTION_STATES


class ChatHandlersMixin:
    """Nhận câu hỏi từ ô chat và hiện câu trả lời."""

    def _switch_persona(self, style_name: Optional[str]) -> None:
        if self.cfg.ai_provider == "local_only":
            self.brain.say("Đang ở chế độ không dùng AI nên tui chưa học phong cách mới được nha!", 5.0, from_ai=True)
            return
        if style_name:
            self.brain.say(f"Đang học phong cách '{style_name}', đợi tui vài giây nha!", 5.0, from_ai=True)
        else:
            self.brain.say("Đang mở sách học một phong cách mới tinh, đợi xíu nha!", 5.0, from_ai=True)
        self.director.trigger_learn_new_pack(requested_style=style_name)

    def _on_learned_pack_on_ui(self, greeting: str, lines: object) -> None:
        self._tray.setToolTip(f"Clawd Desktop Pet — {self.director.last_status}")
        if isinstance(lines, dict):
            self.brain.apply_learned_speech_pack(greeting, lines)
        else:
            self.brain.say(greeting, 5.0, from_ai=True)

    def _open_quick_chat(self) -> None:
        cx = int(self.brain.x + self.renderer.width / 2.0)
        cy = int(self.brain.y)
        # Attentive head-tilt pose while waiting for user's message
        if not self.brain._is_hard_locked():
            self.brain.vx = 0.0
            self.brain.state = "IDLE"
            self.brain.tilt_deg = 9.0
            self.brain.state_timer = 15.0
        self.quick_chat.open_at(cx, cy, self.geometry())

    def _on_quick_chat_cancelled(self) -> None:
        """Resume Clawd's lively movement immediately when user closes Quick Chat without sending."""
        self.typing_meter.reset()
        self._chat_typing_suppress_until = time.monotonic() + 1.8
        self.brain.tilt_deg = 0.0
        if self.brain.state == "IDLE":
            if (
                self.brain.attached_obj_id is None
                and self.brain.y + self.brain.pet_h < self.world.taskbar.top - 10.0
            ):
                self.brain.state = "FALL"
                self.brain.travel_style = "parachute"
                self.brain._fall_style_decided = True
                self.brain._fall_elapsed = 0.2
                self.brain.vx = 0.0
                self.brain.vy = 20.0
            else:
                self.brain.state_timer = min(self.brain.state_timer, 0.35)

    def _on_quick_chat_submit(self, question: str) -> None:
        self.typing_meter.reset()
        self._chat_typing_suppress_until = time.monotonic() + 2.8
        self.brain._typing_focus_timer = 0.0
        self.brain.occlusion_rect = None
        if self.brain.try_handle_quick_command(question, self.world):
            return
        if self.cfg.ai_provider == "local_only":
            self.brain.say(
                "Đang ở chế độ không dùng AI, tui chỉ hiểu lệnh ghi chú, hẹn giờ và bóng chuyền thôi nha!",
                6.0,
                from_ai=True,
            )
            return
        # Force fresh Desktop icon scan right before asking AI so newly uncovered icons (e.g. Recycle Bin) are always seen!
        if self.cfg.enable_desktop_icons:
            self.perception.refresh_icons_now()
            live_mouse = self.world.mouse_pos
            self.world = self.perception.poll(include_icons=True)
            self.world.mouse_pos = live_mouse
        if self.brain.state not in IN_MOTION_STATES:
            self.brain.state = "CURIOUS_SCAN"
            self.brain.state_timer = 15.0
        self.brain.say("Đang nghĩ chút nha...", 14.0)
        accepted = self.director.ask_quick_chat(
            question,
            self.world,
            on_directive=lambda d: self.chat_directive_received.emit(d),
        )
        if not accepted:
            self.brain.say("Từ từ nha, tui đang trả lời dở mấy câu trước!", 4.0, from_ai=True)

    def _on_chat_directive_on_ui(self, directive: AIDirective) -> None:
        self._tray.setToolTip(f"Clawd Desktop Pet — {self.director.last_status}")
        # Direct user command executes immediately (jumps to requested icon/window, does trick, or replies!)
        self.brain.apply_ai_directive(directive, self.world, force=True)
        if directive.speech_bubble:
            self.brain.say(directive.speech_bubble, 12.0, from_ai=True)
