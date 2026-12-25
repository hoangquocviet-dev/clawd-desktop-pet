"""Phản ứng khi người dùng kéo, bấm hoặc ra lệnh."""

from __future__ import annotations

import datetime
import math
import random
import re
from typing import Optional

from clawd.brain.reminder_parser import parse_reminder
from clawd.system.visual_ledge import find_visual_ledge_below
from clawd.system.world import Rect, ScreenObject, WorldSnapshot


class InteractionMixin:
    """Phản ứng khi người dùng kéo, bấm hoặc ra lệnh."""

    def hitbox(self) -> Rect:
        pad = 6
        return Rect(
            int(self.x - pad),
            int(self.y - pad),
            int(self.x + self.pet_w + pad),
            int(self.y + self.pet_h + pad),
        )

    def start_drag(self, mx: float, my: float) -> None:
        self.is_dragging = True
        self._last_touch_t = self.anim_t
        self._pending_ai_directive = None
        self.state = "DRAGGED"
        self.expression = "normal"
        self.travel_style = "none"
        self.mortar_hovering = False
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.vx = 0.0
        self.vy = 0.0
        self._drag_speed_smooth = 0.0
        self._drag_offset = (self.x - mx, self.y - my)
        self.say(
            random.choice([
                "Á! Nhấc tui lên làm gì thế?",
                "Đưa tui đi đâu vậy~",
                "Khoan khoan cao quá!",
                "Ê ê thả tui xuống coi!",
            ]),
            2.6,
        )

    def update_drag(self, mx: float, my: float) -> None:
        if not self.is_dragging:
            return
        nx = mx + self._drag_offset[0]
        ny = my + self._drag_offset[1]
        raw_vx = (nx - self.x) * 26.0
        raw_vy = (ny - self.y) * 26.0
        # Exponential smoothing so fast tosses keep crisp velocity on release
        self.vx = self.vx * 0.45 + raw_vx * 0.55
        self.vy = self.vy * 0.45 + raw_vy * 0.55
        speed = math.hypot(self.vx, self.vy)
        self._drag_speed_smooth = self._drag_speed_smooth * 0.75 + speed * 0.25

        if self._drag_speed_smooth > 480:
            self.expression = "dizzy"
            if self.speech_timer <= 0.2:
                self.say(self._pick_line("DIZZY", ["Chóng mặt quááá!", "Ui ui xoay vòng vòng rồi!"]), 2.0)
        else:
            self.expression = "normal"

        self.tilt_deg = max(-38.0, min(38.0, -self.vx * 0.045))
        self.x = nx
        self.y = ny

    def end_drag(self, world: Optional[WorldSnapshot] = None) -> None:
        if not self.is_dragging:
            return
        self.is_dragging = False
        self._last_touch_t = self.anim_t
        self.expression = "normal"
        self.visual_ledge_obj = None
        throw_speed = math.hypot(self.vx, self.vy)

        # Scan for visible horizontal card/chat-input border ONLY when inside an open app window
        # (never treat horizontal stripes in the Desktop wallpaper as a solid ledge!)
        if world is not None and world.foreground_window is not None:
            cx = self.x + self.pet_w / 2.0
            cy = self.y + self.pet_h
            if world.foreground_window.rect.contains(cx, cy):
                v_rect = find_visual_ledge_below(
                    cx,
                    cy,
                    float(world.taskbar.top - 10),
                    screen_w=world.primary_rect.width,
                    dpr=self.dpr,
                )
                if v_rect is not None:
                    fg_hwnd = world.foreground_window.hwnd
                    self._visual_ledge_fg_hwnd = fg_hwnd
                    self.visual_ledge_obj = ScreenObject(
                        id="visual_ledge",
                        kind="ui_element",
                        rect=v_rect,
                        hwnd=fg_hwnd,
                        title="Khung chat / Thẻ trên màn hình",
                        z_order=4,
                    )

        if throw_speed > 260:
            # THROWN! Increases stubbornness significantly!
            self.stubborn = min(100.0, self.stubborn + 12.0)
            self.vx = max(-1150.0, min(1150.0, self.vx * 0.85))
            self.vy = max(-950.0, min(700.0, self.vy * 0.75))
            self.state = "THROWN"
            self.travel_style = "rocket"  # gives lively trail sparks
            self._throw_bounces = 0
            self._throw_elapsed = 0.0
            self._throw_hit_wall = False
            self.facing = 1 if self.vx >= 0 else -1
            self.say(
                random.choice([
                    "Á á á bay luôn rồi!!",
                    "Vèoooo! Ai cứu tui với!",
                    "Ném nhẹ tay thôiii!",
                ]),
                2.8,
            )
        else:
            # Gentle drop after dragging -> slight stubbornness bump (+5%)
            self.stubborn = min(100.0, self.stubborn + 5.0)
            self.vx = max(-220.0, min(220.0, self.vx * 0.35))
            self.vy = max(-180.0, min(180.0, self.vy * 0.35))
            self.state = "FALL"
            self.travel_style = "none"
            self._fall_elapsed = 0.0
            self._fall_style_decided = False
            self.tilt_deg = 0.0

    def on_click(self, world: Optional[WorldSnapshot] = None) -> None:
        # Clicking Clawd cheers it up and reduces stubbornness by -5% per click!
        self._last_touch_t = self.anim_t
        was_mortar = (self.state == "MORTAR")
        self.stubborn = max(0.0, self.stubborn - 5.0)

        if was_mortar:
            if self.stubborn < 65.0:
                self.mortar_rage_active = False
                was_hovering = self.mortar_hovering or (
                    world is not None and self.attached_obj_id is None and self.y + self.pet_h < world.taskbar.top - 8.0
                )
                self.mortar_hovering = False
                if was_hovering:
                    self.state = "FALL"
                    self.travel_style = "parachute"
                    self._fall_style_decided = True
                    self._fall_elapsed = 0.2
                    self.vx = 0.0
                    self.vy = 20.0
                    self.say("Hừ... nể tình bạn dỗ nên tui cất súng cối hạ cánh đó nha!", 3.5)
                else:
                    self.state = "HAPPY"
                    self.expression = "happy"
                    self.state_timer = 2.6
                    self.say("Hừ... nể tình bạn dỗ nên tui cất súng cối đó nha!", 3.5)
            else:
                self.say(f"Hừ! Còn bướng {int(round(self.stubborn))}%, dỗ nữa đi!", 2.2, from_ai=True)
            return

        if self.state == "PEEK":
            self._trigger_shy_dodge()
            self.say("Á! Bị phát hiện rồi!", 3.0)
            return

        # Never interrupt mid-air states (flying, parachuting, thrown, or chasing bone) into grounded animations!
        if self.state in ("HOP", "FALL", "THROWN", "CHASE_BONE"):
            self.tilt_deg = random.choice([-18.0, 18.0])
            if self.state == "CHASE_BONE":
                self.say("Cho tui cục xương trước đi rồi chọt nha!", 2.4)
            else:
                self.say(
                    random.choice([
                        "Á đang bay mà chọt nhột quá!",
                        "Khoan khoan đợi tui đáp đất đã!",
                        "Chọt giữa trời coi chừng lật dù đó nha!",
                    ]),
                    2.4,
                )
            return

        if self.state == "BALL_PLAY":
            self.tilt_deg = random.choice([-18.0, 18.0])
            self.say(
                random.choice([
                    "Đang chơi bóng mà chọt nhột quá!",
                    "Khoan khoan, đợi tui đỡ trái này đã!",
                ]),
                2.4,
            )
            return

        # Safety guard: if somehow floating in mid-air with no surface, parachute down instead of standing on air!
        if world is not None and self.attached_obj_id is None and self.y + self.pet_h < world.taskbar.top - 10.0:
            self.state = "FALL"
            self.travel_style = "parachute"
            self._fall_style_decided = True
            self._fall_elapsed = 0.2
            self.vx = 0.0
            self.vy = 20.0
            self.say("Đợi tui bung dù hạ cánh đã nha!", 2.5)
            return

        # Track rapid click combos (3+ clicks in 2.4s -> tickled & runs/blasts away!)
        if (self.anim_t - self._last_click_ts) < 2.4:
            self._click_combo += 1
        else:
            self._click_combo = 1
        self._last_click_ts = self.anim_t

        self.occlusion_rect = None
        self.vx = 0.0
        self.tilt_deg = 0.0

        if self._click_combo >= 3:
            self._click_combo = 0
            if world is not None and self.cfg.enable_hiding:
                obj = self._pick_hide_target(world)
                if obj:
                    self._begin_peek(obj, world, side="auto", duration=7.0)
                    self.say("Nhột quá trời, tui trốn đây!", 3.0)
                    return
            self.state = "RUN"
            self.facing = random.choice([-1, 1])
            self.state_timer = 2.0
            self.say("Đừng chọt nữa nhột quá!", 2.8)
            return

        # Varied juicy click animations!
        roll = random.choice(["squish", "happy", "backflip", "party", "sunglasses", "dance"])
        if roll == "squish":
            self.state = "SQUISH"
            self.state_timer = 0.85
            self.say(self._pick_line("PETTING", ["Bẹp! Mềm không?", "Boing boing~", "Nhột nha!"]), 2.5)
        elif roll == "happy":
            self.state = "HAPPY"
            self.expression = "happy"
            self.state_timer = 2.2
            self.say(self._pick_line("PETTING", ["Hehe~", "Cố lên nha!", "Yêu bạn nhiều!"]), 2.8)
        elif roll == "backflip":
            self._flip_base_y = self.y
            self._flip_elapsed = 0.0
            self._flip_duration = 0.75
            self.state = "BACKFLIP"
            self.state_timer = self._flip_duration
            self.say("Bấm trúng nút nhào lộn!", 2.6)
        elif roll == "party":
            self.state = "PARTY"
            self.state_timer = 3.2
            self.say("Chọt phát ra pháo giấy luôn!", 2.8)
        elif roll == "sunglasses":
            self.state = "SUNGLASSES"
            self.state_timer = 3.5
            self.say("Chọt gì mà chọt, ngầu chưa?", 2.8)
        else:
            self.state = "DANCE"
            self.state_timer = 3.4
            self.say("Quẩy nhẹ cái nè!", 2.8)

    def force_hide_now(self, world: WorldSnapshot) -> None:
        obj = self._pick_hide_target(world)
        if obj:
            self._begin_peek(obj, world, side="auto", duration=10.0)
        else:
            self._begin_fallback_peek(world, duration=10.0)
        self.say("Trốn thôi~", 2.5)

    def return_to_taskbar(self, world: WorldSnapshot) -> None:
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.x = world.primary_rect.cx - self.pet_w / 2.0
        self.y = world.taskbar.top - self.pet_h
        self.vx = 0.0
        self.vy = 0.0
        self.state = "IDLE"
        self.state_timer = 2.5

    def trigger_activity(self, activity: str, world: WorldSnapshot, speech: str = "") -> None:
        """Immediately perform a fun expressive activity (DANCE, COFFEE, CODE_LAPTOP, BACKFLIP, SNACK, CURIOUS_SCAN, STRETCH, SLEEP)."""
        act = activity.upper()
        self.occlusion_rect = None
        self.vx = 0.0
        self.vy = 0.0
        self.tilt_deg = 0.0

        if act != "KITE_FLYING" and self._is_off_the_ground(world):
            self._start_parachute()
            self._activity_after_landing = act
            self.say(speech or "Đợi tui đáp đất rồi làm liền nha!", 6.0 if speech else 2.6, from_ai=True)
            return

        # Avoid pinball skateboarding on tiny desktop icons — switch to a chill stationary trick instead
        if act == "SKATEBOARD" and self.attached_obj_id:
            att = (
                self.visual_ledge_obj
                if self.attached_obj_id == "visual_ledge"
                else world.find_by_id(self.attached_obj_id)
            )
            if att is not None and att.rect.width < 180:
                act = random.choice(["COFFEE", "HEADPHONES", "SUNGLASSES", "WIZARD"])

        # Auto-face inward when near the right edge so rods/wands/mugs never clip off-screen
        if self.x > world.primary_rect.right - 120:
            self.facing = -1
        elif self.x < world.primary_rect.left + 80:
            self.facing = 1

        if act == "BACKFLIP":
            self._flip_base_y = self.y
            self._flip_elapsed = 0.0
            self._flip_duration = 0.78
            self.state = "BACKFLIP"
            self.state_timer = self._flip_duration
            self.say(speech or self._pick_line("BACKFLIP", ["Nhào lộn 360° nè!", "Xem tuyệt chiêu đây!"]), 2.8)
            return

        if act == "KITE_FLYING":
            self.start_kite_flying(world, speech=speech)
            return

        defaults = {
            "DANCE": (10.0, ["Quẩy nhẹ chút nào~", "Nhạc êm quá ta~", "Lắc lư thư giãn chút!"]),
            "COFFEE": (15.0, ["Làm ngụm cà phê đi bạn~", "Nạp caffeine nhẹ nhàng nào!", "Cà phê nóng hổi đây~"]),
            "CODE_LAPTOP": (16.0, ["Để tui mở máy code phụ nha!", "Đang gõ code cùng bạn nè~", "Cần mẫn fix bug..."]),
            "SNACK": (11.5, ["Ngon quá~ măm măm!", "Ăn miếng bánh lấy sức đã!", "Bánh quy giòn rụm!"]),
            "CURIOUS_SCAN": (11.0, ["Đang soi tìm bug đây...", "Hmm, chỗ này khả nghi lắm!", "Ngó thử xem sao..."]),
            "STRETCH": (6.5, ["Vươn vai đỡ mỏi cổ nào!", "Thả lỏng vai chút đi bạn~"]),
            "GAMING": (13.0, ["Đang gánh team nè!", "Đợi tui qua màn này đã!", "Chill game chút~"]),
            "HEADPHONES": (16.0, ["Đang nghe lo-fi chill quá~", "Đeo tai nghe tập trung thôi!"]),
            "FISHING": (16.5, ["Ngồi câu vài con bug xem sao...", "Suỵt! Cá sắp cắn câu rồi!", "Câu cá thư giãn tí~"]),
            "WIZARD": (10.5, ["Úm ba la hết sạch bug!", "Bắn phép tăng tốc code nè!"]),
            "READING": (15.5, ["Đang đọc docs kỹ lắm đây~", "À ha! Thì ra là vậy!", "Chăm chỉ đọc tài liệu nào!"]),
            "WORKOUT": (10.5, ["Hự! Nâng tạ tăng cơ nào!", "1... 2... 3... khỏe quá!"]),
            "SUNGLASSES": (10.0, ["Quá ngầu luôn!", "Deal with it~", "Chói quá phải đeo kính râm!"]),
            "PARTY": (9.5, ["Tung hoa chúc mừng nào!", "Hôm nay vui quá xá!"]),
            "RAIN_CLOUD": (13.5, ["Ủa đâu ra đám mây mưa vậy?!", "May quá có mang theo ô vàng~"]),
            "SKATEBOARD": (9.0, ["Trượt ván dạo mát đây!", "Lướt nhẹ qua màn hình~"]),
            "SLEEP": (22.0, ["Ngủ một giấc đã... Zzz"]),
            "HAPPY": (4.0, ["Hehe vui quá!"]),
        }
        dur, default_lines = defaults.get(act, (6.0, [""]))
        chosen_line = self._pick_line(act, default_lines)
        self._sleep_from_afk = False
        self.state = act
        self.state_timer = dur
        if act == "SKATEBOARD":
            self.facing = random.choice([-1, 1])
        if speech:
            self.say(speech, min(6.0, dur), from_ai=True)
        elif chosen_line:
            self.say(chosen_line, 3.6)

    def try_handle_quick_command(self, raw_text: str, world: WorldSnapshot) -> bool:
        """Instant local handler for Sticky Notes & Countdown Timers from Quick Chat."""
        txt = raw_text.strip()
        if not txt:
            return False
        low = txt.lower()

        if re.match(
            r"^(?:hủy|huỷ|huy|xóa|xoá|xoa|bỏ|tắt|tat)\s+(?:(?:hết|het|tất\s*cả|tat\s*ca|các|cac|mọi|moi)\s+)*"
            r"(?:(?:lời|loi|lịch|lich)\s+(?:nhắc|nhac|hẹn|hen)|nhắc|hẹn\s*giờ|hen\s*gio|báo\s*thức|bao\s*thuc|đếm\s*ngược|dem\s*nguoc)"
            r"(?:\s+(?:đi|di|nhé|nhe|nha))*\s*[.!]?$",
            low,
        ):
            self.clear_reminders()
            return True

        # 1) Sticky Note commands: "ghi chú: ...", "note: ...", "dán giấy: ...", "nhắc nhớ: ..."
        m_note = re.match(r"^(?:ghi\s*chú|ghi\s*chu|note|dán\s*giấy|dan\s*giay|nhắc\s*nhớ|nhac\s*nho)(?:\s*[:\-]\s*|\s+)(.+)$", txt, re.IGNORECASE)
        if m_note:
            content = m_note.group(1).strip()
            if content:
                self.add_sticky_note(content, world)
                return True

        # 2) Countdown Timer / Reminder: "nhắc tôi 15 phút nữa họp", "nhắc tôi 15h họp", "hẹn giờ 1 tiếng 30 phút"
        req = parse_reminder(txt, datetime.datetime.now())
        if req is not None:
            if req.problem:
                self.say(req.problem, 6.0, from_ai=True)
            else:
                self.add_reminder(req.seconds, req.label, at_clock=req.is_clock)
            return True

        # 3) Direct Volleyball 1v1 command
        if "bóng chuyền" in low or "bong chuyen" in low or "volleyball" in low:
            self.set_ball_active(True, world)
            return True

        return False
