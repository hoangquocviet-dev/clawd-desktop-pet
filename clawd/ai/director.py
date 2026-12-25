"""Quyết định khi nào hỏi AI, trả lời chat và học câu thoại mới."""

from __future__ import annotations

import json
import random
import threading
import time
from typing import Callable, Optional

from clawd import paths
from clawd.ai.local_fallback import LocalFallbackMixin
from clawd.ai.personas import ALL_LEARNED_ACTIONS, STUDY_PERSONAS
from clawd.ai.providers import ProvidersMixin, _extract_json, _is_unaccented_vietnamese
from clawd.brain.directive import AIDirective
from clawd.config import PetConfig
from clawd.storage import save_text
from clawd.system.world import WorldSnapshot


AFK_PAUSE_SEC = 120.0


class AIDirector(ProvidersMixin, LocalFallbackMixin):
    """Asynchronous Hybrid AI Director: calls Gemini/OpenAI API or smart local heuristics."""

    def __init__(self, cfg: PetConfig, on_directive: Callable[[AIDirective], None]) -> None:
        self.cfg = cfg
        self.on_directive = on_directive
        self._busy = False
        self._chat_busy = False
        self._chat_lock = threading.Lock()
        self._chat_queue: list[tuple] = []
        self.study_mode: bool = False
        self._learning_pack_busy: bool = False
        self.learned_persona: str = ""
        self.learned_persona_history: list[str] = []
        self.learned_lines: dict[str, list[str]] = {}
        self.on_learned_pack: Optional[Callable[[str, dict[str, list[str]]], None]] = None
        self._last_call_ts = 0.0
        self._last_fg_id: Optional[str] = None
        self.last_status: str = "Sẵn sàng"
        self.vital_stats: tuple[float, float, float] = (86.0, 82.0, 90.0)  # (hunger, thirst, energy)
        self._load_learned_pack()

    def _load_learned_pack(self) -> None:
        if not paths.LEARNED_PACK_PATH.exists():
            return
        try:
            data = json.loads(paths.LEARNED_PACK_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.learned_persona = str(data.get("persona_style", "")).strip()
                raw_hist = data.get("persona_history", [])
                if isinstance(raw_hist, list):
                    self.learned_persona_history = [str(x).strip() for x in raw_hist if str(x).strip()][-15:]
                raw_lines = data.get("lines", {})
                if isinstance(raw_lines, dict):
                    self.learned_lines = {
                        str(k).upper(): [str(x).strip() for x in v if str(x).strip()]
                        for k, v in raw_lines.items()
                        if isinstance(v, list)
                    }
        except Exception:
            pass

    def trigger_learn_new_pack(self, requested_style: Optional[str] = None) -> None:
        """Called when user clicks Clawd Study or picks a persona from menu:
        calls Gemini API key to learn a brand-new 5-lines-per-action vocabulary & persona pack!"""
        if self._learning_pack_busy or self.cfg.ai_provider == "local_only":
            return
        self._learning_pack_busy = True
        threading.Thread(
            target=self._learn_pack_worker,
            args=(requested_style,),
            daemon=True,
        ).start()

    def _learn_pack_worker(self, requested_style: Optional[str] = None) -> None:
        learned = False
        try:
            prev_style = self.learned_persona or "Mặc định cũ"
            if requested_style and requested_style.strip():
                chosen_style = requested_style.strip()
            else:
                recent = set(self.learned_persona_history[-10:]) | {prev_style}
                fresh_styles = [p for p in STUDY_PERSONAS if p not in recent]
                chosen_style = random.choice(fresh_styles or list(STUDY_PERSONAS))

            prompt = (
                "Clawd vừa ngồi vào bàn học bài! Hãy nhập vai và tạo cho Clawd MỘT BỘ NGÔN TỪ & VĂN PHONG NÓI CHUYỆN MỚI HOÀN TOÀN "
                f"theo ĐÚNG phong cách: '{chosen_style}' (khác hẳn phong cách cũ: '{prev_style}').\n"
                "Yêu cầu BẮT BUỘC:\n"
                "- Mọi câu thoại phải thể hiện RÕ NÉT cá tính, cách xưng hô và từ vựng đặc trưng của phong cách "
                f"'{chosen_style}'!\n"
                "- Viết tiếng Việt có dấu đầy đủ, đúng chính tả 100%, tự nhiên, KHÔNG dùng emoji.\n"
                "- MỖI LOẠI hành động PHẢI có ĐÚNG 5 CÂU KHÁC NHAU (không lặp ý, không lặp chữ), mỗi câu tối đa 12 từ, MỚI TOANH 100%.\n"
                "- Trả về DUY NHẤT 1 JSON object hợp lệ theo mẫu:\n"
                "{\n"
                f'  "persona_style": "{chosen_style}",\n'
                '  "study_greeting": "<1 câu khoe vừa học được bộ từ mới cực hay theo đúng phong cách này>",\n'
                '  "lines": {\n'
                + ",\n".join(
                    f'    "{act}": ["<câu 1>", "<câu 2>", "<câu 3>", "<câu 4>", "<câu 5>"]'
                    for act in ALL_LEARNED_ACTIONS
                )
                + "\n  }\n}"
            )
            raw = self._ask_long_text(prompt, max_tokens=4096)
            parsed = _extract_json(raw or "")
            if isinstance(parsed, dict) and isinstance(parsed.get("lines"), dict):
                persona = str(parsed.get("persona_style") or chosen_style).strip()
                greeting = str(parsed.get("study_greeting") or f"Vừa học xong phong cách mới: {persona}!").strip()
                clean_lines: dict[str, list[str]] = {}
                for act in ALL_LEARNED_ACTIONS:
                    arr = parsed["lines"].get(act)
                    if isinstance(arr, list):
                        valid = [str(x).strip() for x in arr if str(x).strip() and not _is_unaccented_vietnamese(str(x))]
                        if valid:
                            clean_lines[act] = valid
                if clean_lines:
                    hist = [h for h in self.learned_persona_history if h != persona] + [persona]
                    self.learned_persona_history = hist[-15:]
                    payload = {
                        "persona_style": persona,
                        "persona_history": self.learned_persona_history,
                        "study_greeting": greeting,
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "lines": clean_lines,
                    }
                    save_text(paths.LEARNED_PACK_PATH, json.dumps(payload, ensure_ascii=False, indent=2))
                    self.learned_persona = persona
                    self.learned_lines = clean_lines
                    self.last_status = f"Đã học bộ từ mới: {persona}"
                    learned = True
                    if self.on_learned_pack is not None:
                        self.on_learned_pack(greeting, clean_lines)
        except Exception as exc:
            self.last_status = f"Lỗi học từ mới: {exc}"
        finally:
            self._learning_pack_busy = False
        if not learned and requested_style and self.on_learned_pack is not None:
            self.on_learned_pack("Chưa học được phong cách mới rồi, lát nữa bạn thử lại nha!", None)

    def ask_quick_chat(
        self,
        question: str,
        world: WorldSnapshot,
        on_directive: Callable[[AIDirective], None],
    ) -> bool:
        """Answer a direct quick-chat message OR execute a physical command on screen
        (e.g. 'nhảy lên Postman', 'trốn sau Cốc Cốc', 'nhào lộn đi') using the shared Gemini pool."""
        q = question.strip()
        if not q:
            return False
        with self._chat_lock:
            if self._chat_busy:
                if len(self._chat_queue) >= 3:
                    return False
                self._chat_queue.append((q, world, on_directive))
                return True
            self._chat_busy = True
        threading.Thread(target=self._run_quick_chat_queue, args=((q, world, on_directive),), daemon=True).start()
        return True

    def _run_quick_chat_queue(self, item: Optional[tuple]) -> None:
        last_reply = 0.0
        while item is not None:
            question, world, on_directive = item

            def deliver(directive: AIDirective) -> None:
                nonlocal last_reply
                if last_reply:
                    time.sleep(max(0.0, 5.0 - (time.monotonic() - last_reply)))
                last_reply = time.monotonic()
                on_directive(directive)

            try:
                self._run_quick_chat_worker(question, world, deliver)
            except Exception as exc:
                self.last_status = f"Lỗi trò chuyện: {exc}"
            with self._chat_lock:
                item = self._chat_queue.pop(0) if self._chat_queue else None
                if item is None:
                    self._chat_busy = False

    def _run_quick_chat_worker(
        self,
        question: str,
        world: WorldSnapshot,
        on_directive: Callable[[AIDirective], None],
    ) -> None:
        try:
            objs_lines = []
            share_titles = self.cfg.ai_vision_screenshot
            ui_objs = world.ui_elements[:12] if share_titles else []
            for obj in (world.desktop_icons[:80] + world.popups[:8] + world.windows[:15] + ui_objs):
                label = obj.title[:40] if (share_titles or obj.kind == "icon") else obj.process_name
                objs_lines.append(f"  - id={obj.id} kind={obj.kind} title='{label}'")
            objs_text = "\n".join(objs_lines) if objs_lines else "  (chỉ có thanh Taskbar)"

            fg = world.foreground_window
            app_ctx = (fg.title[:45] if share_titles else fg.process_name) if fg else "Desktop"
            hg, th, en = self.vital_stats
            persona_line = (
                f"Phong cách nói chuyện hiện tại của Clawd: '{self.learned_persona}' — hãy trả lời đúng chất, đúng xưng hô và giọng điệu của phong cách này!\n"
                if self.learned_persona
                else ""
            )

            prompt = (
                "Bạn là bộ não AI điều khiển Clawd — linh vật pixel màu cam sống trực tiếp trên màn hình Windows của người dùng. "
                "Mỗi khi người dùng nhắn tin hoặc ra lệnh, bạn PHẢI phân tích ý định của người dùng và chọn ĐÚNG action để điều khiển cơ thể Clawd thực hiện ngay trên màn hình!\n"
                f"{persona_line}"
                "Clawd CÓ THỂ nhảy/bay jetpack lên BẤT KỲ icon, cửa sổ, popup nào trong danh sách bên dưới, hoặc làm mọi trò vui, đi ăn, uống nước, đi ngủ, học bài, nổi bướng bắn tên lửa...\n"
                "Quy tắc viết câu thoại: KHÔNG nhắc tới 'Python' hay 'pythonw', BẮT BUỘC viết tiếng Việt có dấu đầy đủ chuẩn chính tả, KHÔNG dùng emoji, KHÔNG markdown.\n\n"
                f"Chỉ số hiện tại của Clawd: Ăn={int(round(hg))}% | Nước={int(round(th))}% | Ngủ={int(round(en))}%\n"
                f"Màn hình hiện tại: {app_ctx}\n"
                f"Các vật thể đang thấy trên màn hình:\n{objs_text}\n\n"
                f"Người dùng vừa nhắn/ra lệnh cho Clawd: \"{question}\"\n\n"
                "Hãy trả về DUY NHẤT 1 JSON object hợp lệ:\n"
                "{\n"
                '  "action": "ICON_HOP" | "SIT_ON" | "PEEK_BEHIND" | "CLIMB" | "GO_WATER" | "GO_DINING" | "GO_STUDY" | "GO_DESK" | "SLEEP" | "MORTAR" | "CALM" | "CHASE_MOUSE" | "PLAY_VOLLEYBALL" | "COFFEE" | "DANCE" | "BACKFLIP" | "SNACK" | "CURIOUS_SCAN" | "STRETCH" | "GAMING" | "HEADPHONES" | "FISHING" | "WIZARD" | "READING" | "WORKOUT" | "SUNGLASSES" | "PARTY" | "RAIN_CLOUD" | "SKATEBOARD" | "KITE_FLYING" | "WALK" | "HAPPY",\n'
                '  "target_id": "<id chính xác của icon/cửa sổ khớp yêu cầu trong danh sách trên, hoặc null>",\n'
                '  "side": "top" | "left" | "right" | "auto",\n'
                '  "speech_bubble": "<câu trả lời tiếng Việt tự nhiên, đúng tính cách Clawd, ngắn gọn 1-2 câu>",\n'
                '  "duration_sec": 12\n'
                "}\n"
                "Bảng ánh xạ action chuẩn:\n"
                "- GO_WATER: đi uống nước / ra cây nước.\n"
                "- GO_DINING: đi ăn cơm / ra bàn ăn.\n"
                "- GO_STUDY: đi học bài / ra bàn học Clawd Study học từ mới.\n"
                "- SLEEP: đi ngủ / về giường Clawd Bed.\n"
                "- GO_DESK: về bàn làm việc / ngồi code.\n"
                "- MORTAR: bật chế độ bướng / bướng 100% / nổi giận / vác súng cối / bắn tên lửa đuổi chuột.\n"
                "- CALM: hết bướng / tắt bướng / bình tĩnh lại / cất súng cối.\n"
                "- CHASE_MOUSE: đuổi theo con trỏ chuột.\n"
                "- PLAY_VOLLEYBALL: chơi bóng chuyền, chuyền bóng qua lại với bạn nhỏ cún con trên thanh Taskbar.\n"
                "- FISHING: đi câu cá | KITE_FLYING: đi thả diều chạy dọc màn hình | BACKFLIP: nhào lộn | DANCE: nhảy múa | COFFEE: uống cà phê | SNACK: ăn vặt | CURIOUS_SCAN: soi kính lúp | STRETCH: vươn vai | GAMING: chơi game | HEADPHONES: nghe nhạc chill | WIZARD: làm phù thủy bắn phép | READING: đọc sách | WORKOUT: tập gym nâng tạ | SUNGLASSES: đeo kính râm ngầu | PARTY: tiệc tùng pháo giấy | RAIN_CLOUD: che ô dưới mây mưa | SKATEBOARD: lướt ván trượt | WALK: đi dạo.\n"
                "- ICON_HOP / SIT_ON: nhảy hoặc bay lên BẤT KỲ icon ứng dụng/thư mục nào (ICON_HOP) hoặc cửa sổ/popup nào (SIT_ON) trong danh sách trên với đúng target_id khớp tên (tự hiểu mọi tên gọi tắt, không dấu hoặc Việt-Anh như: 'thùng rác' = 'Recycle Bin', 'máy tính' = 'This PC', 'cốc cốc' = 'Cốc Cốc', 'chrome' = 'Google Chrome', 'edge' = 'Microsoft Edge', 'vpn' = 'OpenVPN GUI', 'docker' = 'Docker Desktop', 'discord' = 'Discord', 'postman' = 'Postman', 'wps' = 'WPS Office/PDF', 'ultraview' = 'UltraViewer', 'giường' = 'Clawd Bed', 'cây nước' = 'Clawd Water', 'bàn ăn' = 'Clawd Dining', 'bàn học' = 'Clawd Study'...).\n"
                "- PEEK_BEHIND / CLIMB: trốn sau (PEEK_BEHIND) hoặc trèo lên mép (CLIMB) vật thể khớp target_id.\n"
                "- HAPPY: chỉ dùng khi người dùng trò chuyện/hỏi đáp bình thường không kèm yêu cầu hành động cụ thể."
            )
            raw = self._ask_chat_text(prompt, json_mode=True)
            parsed = _extract_json(raw) if raw else None
            if parsed:
                d = self._dict_to_directive(parsed)
                # Safety net: if user explicitly asked to jump/peek/climb onto an app/icon on screen,
                # resolve its exact target_id fuzzily even if Gemini returned a title or missed it!
                q_low = question.lower()
                wants_move = any(k in q_low for k in ("nhảy", "nhay", "bay lên", "bay len", "đậu", "dau", "lên ", "len ", "trốn", "tron", "núp", "nup", "leo", "trèo", "treo", "ngồi lên", "ngoi len"))
                if d.action in ("ICON_HOP", "SIT_ON", "PEEK_BEHIND", "CLIMB") or wants_move:
                    resolved = world.find_by_id(d.target_id) if d.target_id else None
                    if resolved is None:
                        resolved = world.find_by_query(question)
                    if resolved is not None:
                        d.target_id = resolved.id
                        if d.action not in ("ICON_HOP", "SIT_ON", "PEEK_BEHIND", "CLIMB"):
                            if any(k in q_low for k in ("trốn", "tron", "núp", "nup")):
                                d.action = "PEEK_BEHIND"
                            elif any(k in q_low for k in ("leo", "trèo", "treo")):
                                d.action = "CLIMB"
                            else:
                                d.action = "ICON_HOP" if resolved.kind == "icon" else "SIT_ON"
                if d.speech_bubble and _is_unaccented_vietnamese(d.speech_bubble):
                    fixed = self._ask_chat_text(
                        f"Thêm đầy đủ dấu tiếng Việt chuẩn chính tả cho câu sau (chỉ trả về đúng câu đã thêm dấu, không giải thích): {d.speech_bubble}",
                        json_mode=False,
                    )
                    if fixed and not _is_unaccented_vietnamese(fixed):
                        d.speech_bubble = fixed.strip().strip('"').strip("'")
                    else:
                        d.speech_bubble = "Ok để tui làm liền nha!"
                if not d.speech_bubble:
                    d.speech_bubble = "Ok để tui làm liền!"
                on_directive(d)
            else:
                on_directive(
                    AIDirective(
                        action="HAPPY",
                        speech_bubble="Hic, mạng hoặc kho key đang bận chút, bạn nhắn lại sau vài giây nha!",
                        duration_sec=8.0,
                    )
                )
        except Exception:
            on_directive(
                AIDirective(
                    action="HAPPY",
                    speech_bubble="Tui bị vấp dây mạng mất rồi, thử nhắn lại nha!",
                    duration_sec=7.0,
                )
            )

    def maybe_think(self, world: WorldSnapshot, force: bool = False) -> bool:
        """Start one background AI call when it is due; returns whether it started."""
        if not self.cfg.ai_enabled or self.cfg.focus_mode:
            return False
        if self._busy:
            return False
        if not force and world.idle_seconds > AFK_PAUSE_SEC:
            return False

        now = time.monotonic()
        fg_id = world.foreground_window.id if world.foreground_window else None
        fg_changed = fg_id != self._last_fg_id
        self._last_fg_id = fg_id

        min_cooldown = 25.0 if (fg_changed or world.new_popups) else float(max(15, self.cfg.ai_interval_sec))
        if not force and (now - self._last_call_ts) < min_cooldown:
            return False

        self._last_call_ts = now
        self._busy = True
        threading.Thread(
            target=self._run_worker,
            args=(world,),
            daemon=True,
        ).start()
        return True

    def _run_worker(self, world: WorldSnapshot) -> None:
        try:
            directive: Optional[AIDirective] = None
            provider = self.cfg.ai_provider

            if provider == "gemini":
                directive = self._call_gemini_with_rotation(world)
            elif provider == "openai_compatible" and self._openai_key():
                directive = self._call_openai_compat(world)

            if directive is None:
                directive = self._local_smart_fallback(world)

            self.on_directive(directive)
        except Exception as exc:
            self.on_directive(self._local_smart_fallback(world))
            self.last_status = f"Lỗi AI (dùng local): {exc}"
        finally:
            self._busy = False
