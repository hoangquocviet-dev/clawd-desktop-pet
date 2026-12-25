"""Thực hiện lệnh từ AI."""

from __future__ import annotations

import random

from clawd.brain.directive import AIDirective, ALL_TRICK_STATES, IN_MOTION_STATES
from clawd.system.world import WorldSnapshot


class AIActionsMixin:
    """Thực hiện lệnh từ AI."""

    def apply_ai_directive(
        self, directive: AIDirective, world: WorldSnapshot, force: bool = False
    ) -> None:
        if self.is_dragging or (self.cfg.focus_mode and not force):
            return

        if not force:
            # Going to eat/drink/sleep at 100% counts as a refusal (+12% stubborn), which only the user should cause
            stat = {"SLEEP": self.energy, "GO_WATER": self.thirst, "GO_DINING": self.hunger}.get(directive.action.upper())
            if stat is not None and stat >= 99.0:
                return
            # While user is actively typing OR chilling to music, no random AI distractions!
            if self._typing_focus_timer > 0 or self.state == "MUSIC_DANCE":
                return
            # NEVER interrupt throws, falls, hops, backflips, dizzy, squish, peek, climb, or ongoing tricks!
            if self._is_hard_locked():
                return
            if self._is_animation_locked():
                self._pending_ai_directive = directive
                return

        self._autonomous = not force
        try:
            self._execute_ai_directive(directive, world)
        finally:
            self._autonomous = False

    def _execute_ai_directive(self, directive: AIDirective, world: WorldSnapshot) -> None:
        # If AI returned while sitting at the study desk, only refresh scholar speech without leaving desk
        chat_only = directive.action.upper() in ("HAPPY", "WALK")
        if self.state == "READING" and self.active_study_rect is not None and (self._autonomous or chat_only):
            if directive.speech_bubble:
                self.say(directive.speech_bubble, 5.5, from_ai=True)
            return

        if directive.speech_bubble:
            self.say(directive.speech_bubble, max(4.0, min(9.0, directive.duration_sec)), from_ai=True)

        if self.cfg.focus_mode or world.is_fullscreen_app:
            return

        self.expression = directive.expression or "normal"
        act = directive.action.upper()
        target = world.find_by_id(directive.target_id) if directive.target_id else None

        if chat_only and self.state in IN_MOTION_STATES:
            return

        if act in ALL_TRICK_STATES:
            # Rule: CODE_LAPTOP is ONLY allowed at the work desk when the user is typing!
            if act == "CODE_LAPTOP":
                if self._typing_focus_timer > 0:
                    self.go_to_work_desk(world, say_line=False)
                else:
                    self.trigger_activity(random.choice(["COFFEE", "CURIOUS_SCAN"]), world, speech=directive.speech_bubble)
                return
            if act == "READING":
                if self._find_study_icon(world) is not None:
                    self.go_to_study_icon(world, say_line=False)
                else:
                    self.trigger_activity("CURIOUS_SCAN", world, speech=directive.speech_bubble)
                return
            self.trigger_activity(act, world, speech=directive.speech_bubble)
            if act != "BACKFLIP":
                self.state_timer = max(4.5, min(14.0, directive.duration_sec))
            return

        if act == "PEEK_BEHIND" and self.cfg.enable_hiding:
            obj = target or self._pick_hide_target(world)
            if obj and self._valid_peek_sides(obj.rect, world):
                self._begin_peek(obj, world, side=directive.side, duration=directive.duration_sec)
            else:
                self._begin_fallback_peek(world, duration=directive.duration_sec)
            return

        if act == "SIT_ON":
            obj = target if (target and target.rect.top >= world.virtual_rect.top + self.pet_h + 16) else self._pick_perch_target(world)
            if obj:
                self._jump_to_ledge(obj, world, duration=directive.duration_sec)
                return
            # If current window is maximized (no top ledge), sit peacefully where we are
            self.occlusion_rect = None
            if self._is_off_the_ground(world):
                self._start_parachute()
                return
            self.state = "SIT"
            self.vx = 0.0
            self.state_timer = max(4.0, min(8.0, directive.duration_sec))
            return

        if act == "CLIMB":
            obj = target or self._pick_climb_target(world)
            if obj:
                self._begin_climb(obj, world)
                return

        if act == "ICON_HOP" and world.desktop_icons:
            icon = target if (target and target.kind == "icon") else None
            if icon is None:
                perchable = [ic for ic in world.desktop_icons if ic.rect.top >= world.virtual_rect.top + self.pet_h + 2]
                icon = random.choice(perchable or world.desktop_icons)
            if icon.rect.top < world.virtual_rect.top + self.pet_h + 2 and self.cfg.enable_hiding:
                # Top-row icon has no headroom above it -> peek playfully from its right side instead of overlapping!
                self._begin_peek(icon, world, side="right", duration=directive.duration_sec)
            else:
                self._jump_to_ledge(icon, world, duration=directive.duration_sec)
            return

        if act == "CHASE_MOUSE":
            self.occlusion_rect = None
            self.attached_obj_id = None
            self.state = "CHASE_MOUSE"
            self.state_timer = min(7.0, directive.duration_sec)
            return

        if act == "SLEEP":
            self.go_to_sleep_bed(world, duration=None, say_line=not bool(directive.speech_bubble))
            return

        if act == "GO_WATER":
            self.gain_exp(10, "water")
            self.go_to_water_icon(world, say_line=not bool(directive.speech_bubble))
            return

        if act == "GO_DINING":
            self.gain_exp(12, "dining")
            self.go_to_dining_icon(world, say_line=not bool(directive.speech_bubble))
            return

        if act == "GO_STUDY":
            self.gain_exp(20, "study")
            self.go_to_study_icon(world, say_line=not bool(directive.speech_bubble))
            return

        if act == "GO_DESK":
            self.go_to_work_desk(world, say_line=not bool(directive.speech_bubble))
            return

        if act == "MORTAR":
            self.stubborn = 100.0
            self.mortar_rage_active = True
            self.occlusion_rect = None
            self.attached_obj_id = None
            self._typing_focus_timer = 0.0
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "MORTAR"
            self.expression = "angry"
            self._mortar_fire_cooldown = 0.35
            self.save_stats()
            if not directive.speech_bubble:
                self.say(self._pick_line("MORTAR", ["Bướng 100% kích hoạt! Chuột bạn chạy đâu cho thoát!"]), 4.0)
            return

        if act == "CALM":
            was_hovering = self.mortar_hovering or (
                self.attached_obj_id is None and self.y + self.pet_h < world.taskbar.top - 8.0
            )
            self.stubborn = 0.0
            self.mortar_rage_active = False
            self.mortar_hovering = False
            self.save_stats()
            if was_hovering:
                self.state = "FALL"
                self.travel_style = "parachute"
                self._fall_style_decided = True
                self._fall_elapsed = 0.2
                self.vx = 0.0
                self.vy = 20.0
            else:
                self.travel_style = "none"
                self.state = "HAPPY"
                self.expression = "happy"
                self.state_timer = 3.0
            return

        if act == "PLAY_VOLLEYBALL":
            self.start_volleyball_rally(world)
            return

        if act == "HAPPY":
            self.occlusion_rect = None
            self.state = "HAPPY"
            self.expression = "happy"
            self.state_timer = 3.0
            return

        # Default: WALK
        self.occlusion_rect = None
        self.state = "WALK"
        self.facing = random.choice([-1, 1])
        self.state_timer = max(3.0, min(8.0, directive.duration_sec))
