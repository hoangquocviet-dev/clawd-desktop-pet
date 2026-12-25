"""Tự chọn việc tiếp theo khi không ai ra lệnh."""

from __future__ import annotations

import datetime
import math
import random
from typing import Optional, Tuple

from clawd.brain.directive import ALL_TRICK_STATES
from clawd.system.world import ScreenObject, WorldSnapshot


class AutonomyMixin:
    """Tự chọn việc tiếp theo khi không ai ra lệnh."""

    def _update_focus_corner(self, dt: float, world: WorldSnapshot) -> None:
        self.occlusion_rect = None
        self.attached_obj_id = None
        target_x = world.primary_rect.right - self.pet_w - 14
        target_y = world.taskbar.top - self.pet_h
        self.x += (target_x - self.x) * min(1.0, dt * 6.0)
        self.y += (target_y - self.y) * min(1.0, dt * 6.0)
        self.state = "SIT"
        self.tilt_deg = 0.0

    def _react_to_new_popup(self, popup: ScreenObject, world: WorldSnapshot) -> None:
        # Random cooldown so consecutive popups don't make Clawd spam reactions
        self._popup_react_cooldown = random.uniform(14.0, 22.0)

        # Build weighted pool of diverse, natural reactions
        can_perch = popup.rect.top >= world.virtual_rect.top + self.pet_h + 16
        can_peek = self.cfg.enable_hiding and bool(self._valid_peek_sides(popup.rect, world))
        can_climb = can_perch and popup.rect.height > 120

        choices: list[Tuple[str, float]] = [
            ("ignore", 0.22),
            ("glance", 0.18),
            ("startle", 0.14),
            ("approach", 0.12),
        ]
        if can_perch:
            choices.append(("hop_on", 0.13))
        if can_climb:
            choices.append(("climb", 0.10))
        if can_peek:
            choices.append(("peek", 0.11))

        # Avoid repeating the exact same popup reaction twice in a row
        filtered = [(k, w) for k, w in choices if k != self._last_popup_reaction]
        if not filtered:
            filtered = choices
        names = [k for k, _ in filtered]
        weights = [w for _, w in filtered]
        pick = random.choices(names, weights=weights, k=1)[0]
        self._last_popup_reaction = pick

        if pick == "ignore":
            # Mind its own business!
            return

        if pick == "glance":
            # Just look toward the popup from afar with a casual remark
            self.look_target = (popup.rect.cx, popup.rect.cy)
            self.facing = 1 if popup.rect.cx >= self.x else -1
            if random.random() < 0.7:
                self.say(random.choice(["Ồ, gì mới hiện ra kìa~", "Có thông báo hả?", "Hmm..."]), 3.2)
            return

        if pick == "startle":
            self.occlusion_rect = None
            self.state = "STARTLED"
            self.state_timer = 0.55
            self.facing = 1 if popup.rect.cx >= self.x else -1
            self.say(random.choice(["Ủa giật cả mình!", "Ớ!"]), 2.4)
            return

        if pick == "approach":
            # Casually walk toward the popup's horizontal position
            self.occlusion_rect = None
            self.facing = 1 if popup.rect.cx >= self.x else -1
            self.state = "WALK"
            self.state_timer = random.uniform(2.0, 3.8)
            return

        if pick == "climb":
            self._begin_climb(popup, world)
            self.say(random.choice(["Leo lên ngó thử coi!", "Cho tui trèo lên với~"]), 3.0)
            return

        if pick == "hop_on":
            self._jump_to_ledge(popup, world, duration=random.uniform(5.0, 8.0))
            self.say(random.choice(["Chỗ ngồi mới kìa!", "Húp chỗ này nha!"]), 3.0)
            return

        if pick == "peek":
            self._begin_peek(popup, world, side="auto", duration=random.uniform(6.5, 10.0))
            self.say(random.choice(["Núp đây ngó trộm tí~", "Đố thấy tui!"]), 3.0)

    def _step_stationary(self, dt: float, world: WorldSnapshot) -> None:
        self.state_timer -= dt
        if self.state == "DANCE":
            self.tilt_deg = math.sin(self.anim_t * 11.0) * 11.0
        elif self.state == "REFUSE":
            # Rapid stubborn head-shake left-right!
            self.tilt_deg = math.sin(self.anim_t * 24.0) * 18.0
        elif self.state == "COFFEE" and self.active_water_rect is not None:
            prev_we = self.water_phase_elapsed
            self.water_phase_elapsed += dt
            if 2.4 <= self.water_phase_elapsed <= 5.2:
                # Lean head back happily while gulping down the cup!
                self.tilt_deg = 14.0 + math.sin(self.anim_t * 9.0) * 4.0
                if prev_we < 2.4:
                    self.say("Ực ực... mát lạnh đã khát quá!", 3.2)
            else:
                self.tilt_deg *= 0.82
        else:
            self.tilt_deg *= 0.82
        # If user has been AFK > 150s, only fall asleep if Clawd Bed is visible on Desktop!
        if world.idle_seconds > 150 and self.state not in ("SLEEP", "SNACK", "COFFEE"):
            if self._find_bed_icon(world) is not None:
                self.go_to_sleep_bed(world, duration=None, say_line=False, while_away=True)
                return
            self.state = "SIT"
            self.state_timer = 15.0
            return
        if self._sleep_from_afk and world.idle_seconds < 2.0 and self.state == "SLEEP":
            self._sleep_from_afk = False
            self.sleeping_bed_rect = None
            self.bed_tuck_progress = 0.0
            self.attached_obj_id = None
            if self.y + self.pet_h < world.taskbar.top - 20.0:
                self.state = "FALL"
                self.travel_style = "parachute"
                self._fall_style_decided = True
                self._fall_elapsed = 0.2
                self.vx = random.uniform(40.0, 90.0)
                self.vy = 20.0
            else:
                self.state = "IDLE"
                self.state_timer = 2.0
            self.say("Ồ bạn quay lại rồi!", 3.0, important=True)
            return

        if self.state == "READING" and self.active_study_rect is not None:
            self.study_min_lock_timer = max(0.0, self.study_min_lock_timer - dt)
            self._study_refresh_timer -= dt
            if self._study_refresh_timer <= 0.0 and self.state_timer > 2.5:
                self._study_refresh_timer = 6.5
                self.study_speech_requested = True
        elif self.state != "READING" and self._hop_on_arrive != "study_at_desk":
            self.active_study_rect = None
            self.study_min_lock_timer = 0.0

        if self.state == "SNACK" and self.hunger >= 100.0 and self.state_timer > 0.3:
            self.state_timer = 0.3
        if self.state == "COFFEE" and self.thirst >= 100.0 and self.water_phase_elapsed >= 3.2 and self.state_timer > 0.3:
            self.state_timer = 0.3

        if self.state == "SLEEP":
            # Wake up naturally once Energy hits 100% (pull blanket off for 1.2s, then hop out!)
            if self._sleep_from_afk:
                self.state_timer = max(5.0, self.state_timer)
            elif self.energy >= 100.0 and self.state_timer > 1.2:
                self.state_timer = 1.2
            # Keep sleeping peacefully even if user Alt+Tabs over the Desktop!
            bed_icon = self._find_bed_icon(world)
            if bed_icon is not None and self.sleeping_bed_rect is not None:
                self.sleeping_bed_rect = bed_icon.rect
                if self.state_timer < 1.2:
                    self.bed_tuck_progress = max(0.0, self.bed_tuck_progress - dt * 1.4)
                else:
                    self.bed_tuck_progress = min(1.0, self.bed_tuck_progress + dt * 1.35)
        else:
            self.bed_tuck_progress = max(0.0, self.bed_tuck_progress - dt * 3.0)
            if self.bed_tuck_progress <= 0.01:
                self.sleeping_bed_rect = None

        if self.state_timer <= 0:
            self.expression = "normal"
            self.tilt_deg = 0.0
            if self.state == "SLEEP":
                self.sleeping_bed_rect = None
                self.bed_tuck_progress = 0.0
                self.attached_obj_id = None
                self.save_stats()
                # Hop/parachute smoothly down from the bed onto the Taskbar after waking up!
                if self.y + self.pet_h < world.taskbar.top - 20.0:
                    self.state = "FALL"
                    self.travel_style = "parachute"
                    self._fall_style_decided = True
                    self._fall_elapsed = 0.2
                    self.vx = random.uniform(40.0, 90.0)
                    self.vy = 20.0
                else:
                    self.state = "STRETCH"
                    self.state_timer = 3.2
                self.say("Ngủ đầy 100% pin rồi, dậy vươn vai chơi tiếp thôi!", 3.5)
                return
            if self.state == "COFFEE" and self.active_water_rect is not None:
                self.active_water_rect = None
                self.attached_obj_id = None
                self.save_stats()
                if self.y + self.pet_h < world.taskbar.top - 20.0:
                    self.state = "FALL"
                    self.travel_style = "parachute"
                    self._fall_style_decided = True
                    self._fall_elapsed = 0.2
                    self.vx = -random.uniform(45.0, 95.0)
                    self.vy = 20.0
                    return
            if self.state == "SNACK" and self.active_dining_rect is not None:
                self.active_dining_rect = None
                self.attached_obj_id = None
                self.save_stats()
                self.say("No căng bụng rồi, cảm ơn bữa ăn ngon!", 3.2)
                if self.y + self.pet_h < world.taskbar.top - 20.0:
                    self.state = "FALL"
                    self.travel_style = "parachute"
                    self._fall_style_decided = True
                    self._fall_elapsed = 0.2
                    self.vx = -random.uniform(45.0, 95.0)
                    self.vy = 20.0
                else:
                    self.state = "HAPPY"
                    self.expression = "happy"
                    self.state_timer = 2.4
                return
            if self.state == "READING" and self.active_study_rect is not None:
                self.active_study_rect = None
                self.attached_obj_id = None
                self.study_min_lock_timer = 0.0
                self.say("Học xong bài rồi, bung dù xuống chơi tiếp thôi!", 3.5)
                if self.y + self.pet_h < world.taskbar.top - 20.0:
                    self.state = "FALL"
                    self.travel_style = "parachute"
                    self._fall_style_decided = True
                    self._fall_elapsed = 0.2
                    self.vx = -random.uniform(55.0, 110.0)
                    self.vy = 20.0
                else:
                    self.state = "HAPPY"
                    self.expression = "happy"
                    self.state_timer = 2.4
                return
            if self._pomodoro_followup_coffee and self.state == "STRETCH":
                self._pomodoro_followup_coffee = False
                if self._find_water_icon(world) is not None:
                    self.go_to_water_icon(world, say_line=True)
                else:
                    self.state = "COFFEE"
                    self.state_timer = 11.0
                    self.say("Uống miếng nước cho tỉnh táo rồi làm tiếp nhé!", 5.0, from_ai=True, important=True)
                return
            if self._pending_ai_directive is not None:
                pending = self._pending_ai_directive
                self._pending_ai_directive = None
                self._execute_ai_directive(pending, world)
                return
            self._choose_next_autonomous_behavior(world)

    # ------------------------------------------------------------------
    # AUTONOMOUS DECISION PICKER (RICH, VARIED, NEVER REPETITIVE)
    # ------------------------------------------------------------------
    def _choose_next_autonomous_behavior(self, world: WorldSnapshot) -> None:
        self.occlusion_rect = None
        self.tilt_deg = 0.0

        # Synchronized autonomous decision picker — weights scale naturally with real Ăn / Nước / Ngủ stats!
        hour = datetime.datetime.now().hour
        choices: list[Tuple[str, float]] = [
            ("chill_rest", 0.19),
            ("walk", 0.12),
            ("coffee", 0.05),
            ("headphones", 0.06),
            ("reading", 0.06),
            ("fishing", 0.06),
            ("snack", 0.04),
            ("curious_scan", 0.05),
            ("dance", 0.04),
            ("backflip", 0.03),
            ("stretch", 0.05),
            ("gaming", 0.05),
            ("wizard", 0.04),
            ("workout", 0.04),
            ("sunglasses", 0.05),
            ("party", 0.03),
            ("rain_cloud", 0.05),
            ("skateboard", 0.05),
            ("kite_flying", 0.06),
        ]
        # Only autonomously go sleep/drink/eat when the corresponding bar actually needs topping up!
        if self.energy < 75.0 and self._find_bed_icon(world) is not None:
            nap_w = 0.28 if self.energy < 40.0 else (0.16 if (12 <= hour <= 13 or hour >= 22 or hour < 5) else 0.09)
            choices.append(("cat_nap", nap_w))
        if self.thirst < 82.0:
            choices.append(("water_break", 0.26 if self.thirst < 40.0 else 0.08))
        if self.hunger < 82.0:
            meal_w = 0.26 if self.hunger < 40.0 else (0.13 if (11 <= hour <= 13 or 18 <= hour <= 20) else 0.07)
            choices.append(("dining_meal", meal_w))
        if self.cfg.enable_hiding:
            choices.append(("peek", 0.07))
        if world.ui_elements:
            choices.append(("ui_hop", 0.12))
        if self.cfg.enable_desktop_icons and world.desktop_icons:
            # Actively parkour across Desktop icons when Desktop is visible!
            choices.append(("icon_hop", 0.34 if not world.windows else 0.14))
        if self._pick_perch_target(world):
            choices.append(("perch_or_climb", 0.08))
        if self.attached_obj_id is None:
            choices.append(("chase_mouse", 0.04))

        filtered = [(k, w) for k, w in choices if k != self._last_auto_action]
        if not filtered:
            filtered = choices
        pick = random.choices([k for k, _ in filtered], weights=[w for _, w in filtered], k=1)[0]
        self._last_auto_action = pick

        if pick == "chill_rest":
            self.state = "SIT" if self.attached_obj_id else "IDLE"
            self.state_timer = random.uniform(7.5, 13.5)
            return

        if pick == "cat_nap":
            self.go_to_sleep_bed(world, duration=None, say_line=True)
            return

        if pick == "water_break":
            self.go_to_water_icon(world, duration=random.uniform(12.0, 18.0), say_line=True)
            return

        if pick == "dining_meal":
            self.go_to_dining_icon(world, duration=random.uniform(14.0, 22.0), say_line=True)
            return

        if pick == "peek":
            obj = self._pick_hide_target(world)
            if obj:
                self._begin_peek(obj, world, side="auto", duration=random.uniform(9.0, 14.0))
            else:
                self._begin_fallback_peek(world, duration=random.uniform(8.5, 13.0))
            return

        if pick == "ui_hop" and world.ui_elements:
            ui = random.choice(world.ui_elements)
            self._jump_to_ledge(ui, world, duration=random.uniform(9.0, 15.0))
            if random.random() < 0.35 and ui.title and len(ui.title) >= 2:
                self.say(f"Ngồi lên '{ui.title[:18]}' chút nha~", 3.5, from_ai=True)
            return

        if pick == "icon_hop" and world.desktop_icons:
            perchable = [ic for ic in world.desktop_icons if ic.rect.top >= world.virtual_rect.top + self.pet_h + 2]
            icon = random.choice(perchable or world.desktop_icons)
            if icon.rect.top < world.virtual_rect.top + self.pet_h + 2 and self.cfg.enable_hiding:
                self._begin_peek(icon, world, side="right", duration=random.uniform(7.0, 11.0))
            else:
                self._jump_to_ledge(icon, world, duration=random.uniform(8.0, 14.0))
            if random.random() < 0.4 and icon.title and not icon.title.startswith("Desktop Icon"):
                self.say(f"Lên {icon.title[:20]} chơi nào!", 3.5, from_ai=True)
            return

        if pick == "perch_or_climb":
            target = self._pick_perch_target(world)
            if target:
                if random.random() < 0.4 and target.kind in ("window", "popup"):
                    self._begin_climb(target, world)
                else:
                    self._jump_to_ledge(target, world, duration=random.uniform(9.0, 15.0))
                return

        if pick == "chase_mouse":
            self.state = "CHASE_MOUSE"
            self.state_timer = random.uniform(4.5, 7.0)
            return

        if pick.upper() in ALL_TRICK_STATES:
            self.trigger_activity(pick.upper(), world)
            return

        # Default: calm stroll
        self.state = "WALK"
        self.facing = random.choice([-1, 1])
        self.state_timer = random.uniform(5.0, 9.5)

    def _pick_hide_target(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        # Only hide behind solid opaque objects: popups/menus, windows, or Desktop icons (never transparent in-app buttons!)
        pool: list[ScreenObject] = []
        if world.popups:
            pool.extend(world.popups[:3])
        if world.foreground_window:
            pool.append(world.foreground_window)
        if world.windows:
            pool.extend(world.windows[:4])
        if self.cfg.enable_desktop_icons and world.desktop_icons:
            pool.extend(random.sample(world.desktop_icons, min(4, len(world.desktop_icons))))
        valid = [
            o
            for o in pool
            if o.rect.width >= 32 and o.rect.height >= 28 and self._valid_peek_sides(o.rect, world)
        ]
        return random.choice(valid) if valid else None

    def _pick_perch_target(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        pool: list[ScreenObject] = []
        if world.popups:
            pool.extend(world.popups[:2])
        if world.ui_elements:
            pool.extend(random.sample(world.ui_elements, min(6, len(world.ui_elements))))
        if world.foreground_window:
            pool.append(world.foreground_window)
        for w in world.windows[:4]:
            if w.rect.top > self.pet_h + 15:
                pool.append(w)
        valid = [o for o in pool if o.rect.top > self.pet_h + 10 and o.rect.width > self.pet_w + 14]
        return random.choice(valid) if valid else None

    def _pick_climb_target(self, world: WorldSnapshot) -> Optional[ScreenObject]:
        for obj in world.popups + world.windows:
            if obj.rect.height > 120 and obj.rect.top > self.pet_h + 10:
                return obj
        return None
