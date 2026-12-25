"""Câu thoại và giới hạn tần suất nói."""

from __future__ import annotations

import json
import random

from clawd import paths


class SpeechMixin:
    """Câu thoại và giới hạn tần suất nói."""

    def _load_learned_speech_lines(self) -> None:
        pack_path = paths.LEARNED_PACK_PATH
        if not pack_path.exists():
            return
        try:
            data = json.loads(pack_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("lines"), dict):
                self.learned_speech_lines = {
                    str(k).upper(): [str(x).strip() for x in v if str(x).strip()]
                    for k, v in data["lines"].items()
                    if isinstance(v, list)
                }
        except Exception:
            pass

    def apply_learned_speech_pack(self, greeting: str, lines: dict[str, list[str]]) -> None:
        self.learned_speech_lines = {k.upper(): list(v) for k, v in lines.items() if v}
        if greeting:
            self.say(greeting, 5.5, from_ai=True)
        # Once the new study pack finishes loading while at Clawd Study, wrap up & hop down soon!
        if self.state == "READING" and self.active_study_rect is not None:
            self.study_min_lock_timer = 0.0
            self.state_timer = min(self.state_timer, 3.5)

    def _classify_learned_category(self, text: str) -> str:
        low = text.lower()
        if "xương" in low:
            return "BONE"
        if any(k in low for k in ("tạm tha", "cất súng", "dỗ")):
            return "CALM"
        if any(k in low for k in ("bướng", "tên lửa", "súng cối", "bắn", "pháo hoa")):
            return "MORTAR"
        if any(k in low for k in ("không ăn", "không uống", "không chịu", "100%", "no căng", "đầy bình")):
            return "REFUSE"
        if any(k in low for k in ("chóng mặt", "sao trời", "xoay vòng")):
            return "DIZZY"
        if any(k in low for k in ("iron man", "phản lực", "hạ cánh", "bung dù", "mang dù", "rơi", "đau", "bẹp", "ném", "nhấc", "đập tường", "nảy tường")):
            return "FALL"
        if any(k in low for k in ("chào", "tadaa", "có mặt")):
            return "GREETING"
        if any(k in low for k in ("buồn ngủ", "ngáp")):
            return "SLEEPY"
        if any(k in low for k in ("giường", "ngủ", "zzz")):
            return "SLEEP"
        if any(k in low for k in ("khát",)):
            return "THIRSTY"
        if any(k in low for k in ("nước", "rót", "ực")):
            return "WATER"
        if any(k in low for k in ("đói", "rột rột")):
            return "HUNGRY"
        if any(k in low for k in ("bàn ăn", "ăn cơm", "măm", "bữa ăn")):
            return "DINING"
        if any(k in low for k in ("chọt", "nhột", "vuốt", "trốn", "lắc chuột")):
            return "PETTING"
        if any(k in low for k in ("popup", "thông báo", "ngó", "trèo", "ngồi lên", "giật mình")):
            return "POPUP"
        if any(k in low for k in ("bàn học", "học", "đọc")):
            return "READING"
        if any(k in low for k in ("code", "bàn làm việc", "gõ")):
            return "WORK_DESK"
        return ""

    def _pick_line(self, key: str, fallback: list[str]) -> str:
        """Use the active learned persona's 5 lines (falling back to built-in only if missing)
        and NEVER repeat recent lines!"""
        learned = self.learned_speech_lines.get(key.upper()) or []
        pool = list(dict.fromkeys(learned)) if learned else list(dict.fromkeys(fallback or []))
        if not pool:
            return ""
        fresh = [s for s in pool if s not in self._recent_speech]
        pick = random.choice(fresh or pool)
        self._recent_speech.append(pick)
        if len(self._recent_speech) > 6:
            self._recent_speech.pop(0)
        return pick

    def allow_reply(self) -> None:
        """Let the next lines through the chatter limit, because the user just asked for something."""
        self._last_touch_t = self.anim_t

    def _may_chat_now(self) -> bool:
        """Limit self-initiated chatter; replies to the user and mini-games are never limited."""
        if not self._autonomous:
            return True
        if self.anim_t - self._last_touch_t < 8.0:
            return True
        if self.bone_mode != "in_tray" or self.ball_mode != "in_tray" or self.state == "MORTAR":
            return True
        return self.anim_t - self._last_speech_t >= float(self.cfg.speech_gap_sec)

    def say(self, text: str, duration: float = 5.5, from_ai: bool = False, important: bool = False) -> None:
        """from_ai=True keeps the exact wording; important=True also bypasses the chatter limit."""
        if not text:
            return
        if self._autonomous and self.reminder_ringing:
            return
        if not important and not self._may_chat_now():
            return
        self._last_speech_t = self.anim_t
        clean = text.strip()
        if not from_ai and self.learned_speech_lines:
            all_learned = {s for vals in self.learned_speech_lines.values() for s in vals}
            if clean not in all_learned:
                cat = self._classify_learned_category(clean)
                pool = self.learned_speech_lines.get(cat) if cat else None
                if pool:
                    fresh = [s for s in pool if s not in self._recent_speech]
                    clean = random.choice(fresh or pool)
        self.speech_text = clean[:240]
        self.speech_timer = duration
        if clean and (not self._recent_speech or self._recent_speech[-1] != clean):
            self._recent_speech.append(clean)
            if len(self._recent_speech) > 6:
                self._recent_speech.pop(0)
