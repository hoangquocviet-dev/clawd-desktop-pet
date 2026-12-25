"""Giường, cây nước, bàn ăn, bàn học, bàn làm việc, góc nhạc."""

from __future__ import annotations

import math
import random
import re
from typing import Optional, Tuple

from clawd.system.world import ScreenObject, WorldSnapshot


BED_NAMES = ("clawd bed", "bed|giường")
WATER_NAMES = ("clawd water", "water|cây nước|bình nước|uống nước")
DINING_NAMES = ("clawd dining", "dining|bàn ăn")
STUDY_NAMES = ("clawd study", "study|bàn học|góc học tập")


class FurnitureMixin:
    """Giường, cây nước, bàn ăn, bàn học, bàn làm việc, góc nhạc."""

    def _is_at_work_desk(self, world: WorldSnapshot) -> bool:
        desk_x, desk_y = self._work_desk_seat_pos(world)
        return math.hypot(self.x - desk_x, self.y - desk_y) < 34.0

    def _work_desk_seat_pos(self, world: WorldSnapshot) -> Tuple[float, float]:
        d = world.work_desk
        return (d.cx - self.pet_w / 2.0, float(world.taskbar.top - self.pet_h))

    def _music_spot_seat_pos(self, world: WorldSnapshot) -> Tuple[float, float]:
        m = world.music_spot
        # Nestle snugly right into the purple beanbag cushion beside the mini pixel speaker!
        return (m.left + 23.0 - self.pet_w / 2.0, float(world.taskbar.top - self.pet_h + 3.0))

    def _is_at_music_spot(self, world: WorldSnapshot) -> bool:
        mx, my = self._music_spot_seat_pos(world)
        return math.hypot(self.x - mx, self.y - my) < 34.0

    def go_to_music_spot(self, world: WorldSnapshot, say_line: bool = False) -> None:
        """Fly or hop over to Clawd's cozy Music Chill Spot right above the '^' tray button!"""
        dest_x, dest_y = self._music_spot_seat_pos(world)
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None
        if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
            self.x, self.y = dest_x, dest_y
            self.facing = 1
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "MUSIC_DANCE"
            self.expression = "happy"
            self.state_timer = 6.0
        else:
            spot_obj = ScreenObject(id="music_spot_seat", kind="taskbar", rect=world.music_spot)
            self._jump_to_ledge(
                spot_obj,
                world,
                duration=8.0,
                on_arrive="music_chill",
                dest_override=(dest_x, dest_y),
            )
        if say_line:
            self.say("Ra góc loa chill nghe nhạc thôi~", 3.2)

    def _find_furniture_icon(self, icons: list[ScreenObject], own_name: str, renamed: str) -> Optional[ScreenObject]:
        for ic in icons:
            if own_name in ic.title.lower():
                self._own_furniture_seen.add(own_name)
                return ic
        if own_name in self._own_furniture_seen:
            return None
        for ic in icons:
            if re.search(rf"(?<!\w)(?:{renamed})(?!\w)", ic.title.lower()):
                return ic
        return None

    def _find_bed_icon(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        ic = self._find_furniture_icon(world.desktop_icons, *BED_NAMES)
        if ic is not None:
            self._last_known_bed_rect = ic.rect
        return ic

    def _find_water_icon(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        ic = self._find_furniture_icon(world.desktop_icons, *WATER_NAMES)
        if ic is not None:
            self._last_known_water_rect = ic.rect
        return ic

    def _find_dining_icon(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        ic = self._find_furniture_icon(world.desktop_icons, *DINING_NAMES)
        if ic is not None:
            self._last_known_dining_rect = ic.rect
        return ic

    def _find_study_icon(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        ic = self._find_furniture_icon(world.desktop_icons, *STUDY_NAMES)
        if ic is not None:
            self._last_known_study_rect = ic.rect
        return ic

    def _remember_furniture(self, dt: float, world: WorldSnapshot) -> None:
        """Note where the furniture icons are, covered or not, so needs still work while a window hides them."""
        self._furniture_scan_accum += dt
        icons = world.desktop_icons + world.covered_icons
        if self._furniture_scan_accum < 1.0 or not icons:
            return
        self._furniture_scan_accum = 0.0
        for names, attr in (
            (BED_NAMES, "_last_known_bed_rect"),
            (WATER_NAMES, "_last_known_water_rect"),
            (DINING_NAMES, "_last_known_dining_rect"),
            (STUDY_NAMES, "_last_known_study_rect"),
        ):
            ic = self._find_furniture_icon(icons, *names)
            if ic is not None:
                setattr(self, attr, ic.rect)

    def _nap_on_taskbar(self) -> None:
        """Recover energy on the spot when the bed icon has never been seen."""
        self._need_auto_cooldown = 60.0
        self._pending_ai_directive = None
        self._sleep_from_afk = False
        self.occlusion_rect = None
        self.vx = 0.0
        self.vy = 0.0
        self.tilt_deg = 0.0
        self.state = "SLEEP"
        self.state_timer = random.uniform(120.0, 180.0)
        self.say("Buồn ngủ quá mà chưa thấy giường, tui chợp mắt ở đây nha~", 4.0, from_ai=True)

    def _refill_on_the_spot(self, activity: str, line: str, world: WorldSnapshot) -> None:
        """Eat or drink right here when the furniture icon has never been seen."""
        self.trigger_activity(activity, world, speech=line)
        self.say(line, 4.0, from_ai=True, important=True)

    def _refuse_action(self, lines: list[str]) -> None:
        """Stubbornly refuse a forced eat/drink/sleep when that stat is already 100%! (+12% Bướng)"""
        self.stubborn = min(100.0, self.stubborn + 12.0)
        self.occlusion_rect = None
        self.vx = 0.0
        self.vy = 0.0
        self.state = "REFUSE"
        self.state_timer = 2.4
        self.say(random.choice(lines), 3.6)

    def go_to_water_icon(self, world: WorldSnapshot, duration: float = 6.2, say_line: bool = True) -> None:
        """Fly to 'Clawd Water', pour 1 single glass, and drink — REFUSES if Thirst is already 100%!"""
        if self.thirst >= 99.0:
            self._refuse_action([
                "Uống no nước 100% rồi, óc ách bụng luôn nè!",
                "Không uống nữa đâu, đầy bình rồi!",
                "Đầy 100% nước rồi, tui không uống nữa đâu!",
            ])
            return
        one_cup_dur = 6.2
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None
        self.sleeping_bed_rect = None
        self.active_dining_rect = None
        self.water_phase_elapsed = 0.0

        if say_line:
            self.say(
                self._pick_line("WATER", [
                    "Khát quá! Rót 1 cốc nước mát uống đã~",
                    "Đi uống 1 cốc nước thôi! Bạn cũng uống nước nha~",
                    "Rót ly nước mát lạnh nạp năng lượng nào!",
                ]),
                3.2,
            )

        water_ic = self._find_water_icon(world)
        if water_ic is not None:
            dest_x = water_ic.rect.left + water_ic.rect.width * 0.68
            dest_y = float(max(world.virtual_rect.top + 4, water_ic.rect.bottom - self.pet_h - 3))
            if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
                self.x, self.y = dest_x, dest_y
                self.facing = -1
                self.attached_obj_id = water_ic.id
                self.attached_last_rect = water_ic.rect
                self.active_water_rect = water_ic.rect
                self.water_phase_elapsed = 0.0
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "COFFEE"
                self.state_timer = one_cup_dur
            else:
                self._jump_to_ledge(
                    water_ic,
                    world,
                    duration=one_cup_dur,
                    on_arrive="drink_at_water",
                    dest_override=(dest_x, dest_y),
                )
        elif self._last_known_water_rect is not None:
            r = self._last_known_water_rect
            self.x = r.left + r.width * 0.68
            self.y = float(max(world.virtual_rect.top + 4, r.bottom - self.pet_h - 3))
            self.facing = -1
            self.attached_obj_id = None
            self.active_water_rect = r
            self.water_phase_elapsed = 0.0
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "COFFEE"
            self.state_timer = one_cup_dur
        else:
            self._refill_on_the_spot("COFFEE", "Chưa thấy cây nước ngoài Desktop, tui uống tạm ở đây nha~", world)

    def go_to_dining_icon(self, world: WorldSnapshot, duration: float = 12.0, say_line: bool = True) -> None:
        """Fly to 'Clawd Dining' and eat 1 meal — REFUSES stubbornly if Hunger is already 100%!"""
        if self.hunger >= 99.0:
            self._refuse_action([
                "No căng bụng 100% rồi, không ăn nữa đâu!",
                "Bụng sắp nổ rồi, bắt ăn gì nữa trời!",
                "Không ăn đâu, no 100% rồi nè!",
            ])
            return
        meal_dur = 12.0
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None
        self.sleeping_bed_rect = None
        self.active_water_rect = None
        self.active_study_rect = None

        if say_line:
            self.say(
                self._pick_line("DINING", [
                    "Đói bụng quá! Qua bàn ăn làm 1 tô mì nóng hổi thôi~",
                    "Tới giờ ăn rồi! Măm măm thơm phức quá~",
                    "Ngồi vào bàn ăn lấy sức làm việc tiếp nào!",
                ]),
                3.8,
            )

        dining_ic = self._find_dining_icon(world)
        if dining_ic is not None:
            # Sit right behind the red ramen bowl on the 'Clawd Dining' table!
            dest_x = dining_ic.rect.cx - self.pet_w / 2.0
            dest_y = float(max(world.virtual_rect.top + 4, dining_ic.rect.top - self.pet_h * 0.08))
            if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
                self.x, self.y = dest_x, dest_y
                self.attached_obj_id = dining_ic.id
                self.attached_last_rect = dining_ic.rect
                self.active_dining_rect = dining_ic.rect
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "SNACK"
                self.state_timer = meal_dur
            else:
                self._jump_to_ledge(
                    dining_ic,
                    world,
                    duration=meal_dur,
                    on_arrive="eat_at_dining",
                    dest_override=(dest_x, dest_y),
                )
        elif self._last_known_dining_rect is not None:
            r = self._last_known_dining_rect
            self.x = r.cx - self.pet_w / 2.0
            self.y = float(max(world.virtual_rect.top + 4, r.top - self.pet_h * 0.08))
            self.attached_obj_id = None
            self.active_dining_rect = r
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "SNACK"
            self.state_timer = meal_dur
        else:
            self._refill_on_the_spot("SNACK", "Chưa thấy bàn ăn ngoài Desktop, tui gặm tạm bánh ở đây nha~", world)

    def go_to_study_icon(self, world: WorldSnapshot, duration: float = 16.0, say_line: bool = True) -> None:
        """Fly to 'Clawd Study' desk, stay at least 5s, and switch to fresh Gemini scholar speech!"""
        study_dur = max(5.0, float(duration))
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None
        self.sleeping_bed_rect = None
        self.active_water_rect = None
        self.active_dining_rect = None
        self.mortar_rage_active = False
        self.mortar_hovering = False
        self.study_min_lock_timer = 5.0
        self.study_speech_requested = True

        if say_line:
            self.say("Đang bay tới bàn học để nghiền ngẫm tri thức mới đây...", 3.0)

        study_ic = self._find_study_icon(world)
        if study_ic is not None:
            dest_x = study_ic.rect.cx - self.pet_w / 2.0
            dest_y = float(max(world.virtual_rect.top + 4, study_ic.rect.top - self.pet_h * 0.08))
            if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
                self.x, self.y = dest_x, dest_y
                self.attached_obj_id = study_ic.id
                self.attached_last_rect = study_ic.rect
                self.active_study_rect = study_ic.rect
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "READING"
                self.expression = "curious"
                self.state_timer = study_dur
                self.study_min_lock_timer = 5.0
                self._study_refresh_timer = 6.5
                self.study_speech_requested = True
            else:
                self._jump_to_ledge(
                    study_ic,
                    world,
                    duration=study_dur,
                    on_arrive="study_at_desk",
                    dest_override=(dest_x, dest_y),
                )
        elif self._last_known_study_rect is not None:
            r = self._last_known_study_rect
            self.x = r.cx - self.pet_w / 2.0
            self.y = float(max(world.virtual_rect.top + 4, r.top - self.pet_h * 0.08))
            self.attached_obj_id = None
            self.active_study_rect = r
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "READING"
            self.expression = "curious"
            self.state_timer = study_dur
            self.study_min_lock_timer = 5.0
            self._study_refresh_timer = 6.5
            self.study_speech_requested = True
        else:
            self.say("Ra màn hình Desktop bấm Clawd Study để tui ngồi vào bàn học nha~", 2.8, from_ai=True)

    def go_to_sleep_bed(
        self, world: WorldSnapshot, duration: Optional[float] = None, say_line: bool = True, while_away: bool = False
    ) -> None:
        """Fly to 'Clawd Bed' and nap 5-20 min — REFUSES stubbornly if Energy is already 100%!
        while_away=True sleeps until the user is back, whatever the Energy is."""
        if self.energy >= 99.0 and not while_away:
            self._refuse_action([
                "Tỉnh táo 100% thế này sao ngủ được!",
                "Không chịu đi ngủ đâu, năng lượng đầy tràn luôn nè!",
                "Mắt mở thao láo 100%, không lên giường đâu!",
            ])
            return
        nap_dur = float(duration) if duration is not None else random.uniform(300.0, 1200.0)
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None
        self._sleep_from_afk = while_away

        if say_line:
            self.say(
                random.choice([
                    "Ngáp... lười quá, bay lên ổ ngủ chút nha~",
                    "Buồn ngủ quá đi, về giường chợp mắt tí nhé~",
                    "Lên ổ cuộn tròn ngủ như mèo đây... Zzz",
                ]),
                4.0,
            )

        bed_icon = self._find_bed_icon(world)
        if bed_icon is not None:
            # Nestle Clawd snugly INSIDE the wooden bed frame with head resting on the white pillow!
            dest_x = bed_icon.rect.left + bed_icon.rect.width * 0.22
            dest_y = float(max(world.virtual_rect.top + 4, bed_icon.rect.top + bed_icon.rect.height * 0.24))
            self._sleep_climb_queue = []
            self._sleep_climb_nap_dur = nap_dur
            if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
                self.x, self.y = dest_x, dest_y
                self.attached_obj_id = bed_icon.id
                self.attached_last_rect = bed_icon.rect
                self.sleeping_bed_rect = bed_icon.rect
                self.bed_tuck_progress = 0.0
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "SLEEP"
                self.state_timer = nap_dur
            elif (self.y - dest_y) > 160.0 and random.random() < 0.55:
                # Multi-hop playful stair-climb up toward Clawd Bed (using Desktop icons as stepping stones!)
                steps: list[Tuple[float, float]] = []
                cands = [
                    ic for ic in world.desktop_icons
                    if ic.id != bed_icon.id
                    and (dest_y + 45.0) < (ic.rect.top - self.pet_h) < (self.y - 45.0)
                    and abs(ic.rect.cx - bed_icon.rect.cx) < 420.0
                ]
                cands.sort(key=lambda ic: ic.rect.top, reverse=True)
                last_y = self.y
                for ic in cands:
                    iy = float(ic.rect.top - self.pet_h)
                    if last_y - iy >= 145.0:
                        steps.append((ic.rect.cx - self.pet_w / 2.0, iy))
                        last_y = iy
                        if len(steps) >= 3:
                            break
                if not steps:
                    for k in (1, 2, 3):
                        frac = k / 4.0
                        sx = self.x + (dest_x - self.x) * frac + (36.0 if k % 2 == 1 else -28.0)
                        sy = self.y + (dest_y - self.y) * frac
                        steps.append((max(world.primary_rect.left + 8.0, min(world.primary_rect.right - self.pet_w - 8.0, sx)), sy))
                first_x, first_y = steps[0]
                self._sleep_climb_queue = steps[1:]
                self._jump_to_ledge(
                    bed_icon,
                    world,
                    duration=nap_dur,
                    on_arrive="sleep_step",
                    dest_override=(first_x, first_y),
                    force_style="run_jump",
                )
            else:
                self._jump_to_ledge(
                    bed_icon,
                    world,
                    duration=nap_dur,
                    on_arrive="sleep_at_bed",
                    dest_override=(dest_x, dest_y),
                    force_style="rocket",
                )
        elif self._last_known_bed_rect is not None:
            # User is currently inside an app window covering Desktop -> tuck Clawd directly into its Desktop bed
            # (main.py automatically hides Clawd behind covering app windows so it NEVER floats sleeping on top of Discord!)
            r = self._last_known_bed_rect
            self.x = r.left + r.width * 0.22
            self.y = float(max(world.virtual_rect.top + 4, r.top + r.height * 0.24))
            self.attached_obj_id = None
            self.sleeping_bed_rect = r
            self.bed_tuck_progress = 1.0
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "SLEEP"
            self.state_timer = nap_dur
        elif self.y + self.pet_h >= world.taskbar.top - 20.0:
            self._nap_on_taskbar()
        else:
            # Desktop bed has never been seen yet -> yawn & wait politely
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "SIT"
            self.state_timer = 8.0
            if say_line:
                self.say("Hơi buồn ngủ mà chưa thấy giường ngoài Desktop~", 3.5, from_ai=True)

    def go_to_work_desk(self, world: WorldSnapshot, say_line: bool = False) -> None:
        """Fly or walk back to Clawd's mini work desk above the Start button and start coding."""
        dest_x, dest_y = self._work_desk_seat_pos(world)
        self.occlusion_rect = None
        self.attached_obj_id = None
        self._pending_ai_directive = None

        if math.hypot(dest_x - self.x, dest_y - self.y) < 34.0:
            self.x, self.y = dest_x, dest_y
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "CODE_LAPTOP"
            self.state_timer = 14.0
        else:
            desk_obj = ScreenObject(id="work_desk_seat", kind="taskbar", rect=world.work_desk)
            self._jump_to_ledge(
                desk_obj,
                world,
                duration=14.0,
                on_arrive="work_at_desk",
                dest_override=(dest_x, dest_y),
            )
        if say_line and self._typing_sync_speech_cooldown <= 0:
            self._typing_sync_speech_cooldown = 55.0
            self.say(
                random.choice([
                    "Về bàn ngồi code cùng bạn đây!",
                    "Thấy bạn gõ chữ rồi, để tui về bàn làm việc cùng!",
                    "Cạch cạch cạch... tập trung làm việc nào!",
                ]),
                3.5,
            )
