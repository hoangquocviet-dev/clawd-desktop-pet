"""Trò thả diều."""

from __future__ import annotations

import math
import random
from typing import Optional

from clawd.system.world import ScreenObject, WorldSnapshot


class KiteMixin:
    """Trò thả diều."""

    def start_kite_flying(self, world: WorldSnapshot, speech: str = "", style: Optional[str] = None) -> None:
        """Go down to the Taskbar and play kite-flying: run to lift kite -> stand & hover -> kite drops -> run again!"""
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.attached_last_rect = None
        self.sleeping_bed_rect = None
        self.active_water_rect = None
        self.active_dining_rect = None
        self.active_study_rect = None
        self._pending_ai_directive = None
        self._pending_kite_style = style
        floor_y = float(world.taskbar.top - self.pet_h)
        if speech:
            self.say(speech, 3.8, from_ai=True)
        if self.y < floor_y - 14.0:
            taskbar_obj = ScreenObject(id="kite_ground", kind="taskbar", rect=world.taskbar)
            dest_x = max(
                world.primary_rect.left + 80.0,
                min(world.primary_rect.right - self.pet_w - 80.0, self.x),
            )
            self._jump_to_ledge(
                taskbar_obj,
                world,
                duration=random.uniform(26.0, 36.0),
                on_arrive="start_kite",
                dest_override=(dest_x, floor_y),
            )
        else:
            self._begin_kite_run(world, say_line=not bool(speech), style=style)

    def _begin_kite_run(self, world: WorldSnapshot, say_line: bool = True, style: Optional[str] = None) -> None:
        all_styles = (
            "classic", "flute", "delta", "octopus", "koi", "butterfly",
            "dragon", "phoenix", "manta", "rocket_kite", "star", "rainbow_parafoil",
        )
        pick_style = style or self._pending_kite_style
        self._pending_kite_style = None
        if pick_style in all_styles:
            self.kite_style = pick_style
        else:
            others = [s for s in all_styles if s != self.kite_style]
            self.kite_style = random.choice(others or list(all_styles))
        self.attached_obj_id = None
        self.occlusion_rect = None
        self.y = float(world.taskbar.top - self.pet_h)
        self.vx = 0.0
        self.vy = 0.0
        self.tilt_deg = 0.0
        self.facing = 1 if self.x < world.primary_rect.cx else -1
        self.kite_phase = "run_launch"
        self.kite_height = 28.0
        max_h = max(130.0, min(255.0, (world.taskbar.top - world.primary_rect.top) * 0.34))
        self.kite_target_height = random.uniform(max_h * 0.72, max_h)
        self.kite_hover_timer = 0.0
        self.kite_pos = [self.x - self.facing * 42.0, self.y - self.kite_height]
        self.kite_angle = -22.0 * self.facing
        self.state = "KITE_FLYING"
        self.expression = "happy"
        self.state_timer = random.uniform(26.0, 38.0)
        self.gain_exp(10, "kite")
        if say_line:
            self.say(
                self._pick_line("KITE_FLYING", [
                    "Gió lên rồi! Chạy lấy đà thả diều thôi!!",
                    "Chạy nhanh cho diều bay vút lên trời nào~",
                    "Đi thả diều dọc màn hình siêu vui luôn!",
                ]),
                3.6,
            )

    def _step_kite_flying(self, dt: float, world: WorldSnapshot) -> None:
        """3-phase realistic kite physics along the Taskbar:
        1) run_launch: Clawd sprints along the bottom edge so wind lifts the kite higher and higher.
        2) hover_play: Kite reaches peak altitude -> Clawd stops to stand & admire/tug the string!
        3) falling: Wind dies down -> kite sways & drops toward ground -> Clawd runs again to save it!"""
        self.state_timer -= dt
        self.y = float(world.taskbar.top - self.pet_h)
        pr = world.primary_rect
        left_lim = float(pr.left + 32)
        right_lim = float(pr.right - self.pet_w - 32)

        if self.kite_phase == "run_launch":
            # Sprint along bottom edge to generate lift!
            run_spd = self.RUN_SPEED * 1.15
            self.x += self.facing * run_spd * dt
            if self.x <= left_lim:
                self.x = left_lim
                self.facing = 1
            elif self.x >= right_lim:
                self.x = right_lim
                self.facing = -1
            self.tilt_deg = self.facing * 9.0
            self.kite_height = min(self.kite_target_height, self.kite_height + 48.0 * dt)
            # Smooth trailing kite position behind & above running Clawd
            trail_dist = 46.0 + self.kite_height * 0.42
            target_kx = self.x + self.pet_w / 2.0 - self.facing * trail_dist + math.sin(self.anim_t * 3.8) * 10.0
            target_ky = self.y - self.kite_height + math.cos(self.anim_t * 3.1) * 7.0
            self.kite_pos[0] += (target_kx - self.kite_pos[0]) * min(1.0, dt * 6.5)
            self.kite_pos[1] += (target_ky - self.kite_pos[1]) * min(1.0, dt * 6.5)
            self.kite_angle = -26.0 * self.facing + math.sin(self.anim_t * 5.0) * 8.0
            if self.kite_height >= self.kite_target_height - 1.0:
                self.kite_phase = "hover_play"
                self.kite_hover_timer = random.uniform(4.8, 7.6)
                self.tilt_deg = 0.0
                if self.speech_timer <= 0.3:
                    self.say(
                        self._pick_line("KITE_FLYING", [
                            "Diều bay cao tít rồi! Đứng đây ngắm thích quá~",
                            "Cao quá trời! Giữ dây chơi chút nha~",
                        ]),
                        3.2,
                    )

        elif self.kite_phase == "hover_play":
            # Stand happily watching & tugging the string while kite glides overhead
            self.tilt_deg = math.sin(self.anim_t * 2.8) * 4.0
            self.kite_hover_timer -= dt
            hover_x = self.x + self.pet_w / 2.0 - self.facing * (34.0 + self.kite_height * 0.25) + math.sin(self.anim_t * 2.2) * 34.0
            hover_y = self.y - self.kite_height + math.sin(self.anim_t * 3.4) * 12.0
            self.kite_pos[0] += (hover_x - self.kite_pos[0]) * min(1.0, dt * 3.8)
            self.kite_pos[1] += (hover_y - self.kite_pos[1]) * min(1.0, dt * 3.8)
            self.kite_angle = math.cos(self.anim_t * 2.2) * 16.0
            if self.kite_hover_timer <= 0.0:
                self.kite_phase = "falling"
                if self.speech_timer <= 0.3:
                    self.say(
                        self._pick_line("KITE_FLYING", [
                            "Ớ hết gió rồi! Diều đang rơi xuống kìa!",
                            "Khoan đã, gió lặng rồi diều sắp tụt!",
                        ]),
                        2.6,
                    )

        else:  # "falling"
            # Wind dies -> kite wobbles and descends until Clawd sprints again to save it!
            self.tilt_deg = math.sin(self.anim_t * 10.0) * 6.0
            self.kite_height = max(24.0, self.kite_height - 58.0 * dt)
            wobble_x = self.x + self.pet_w / 2.0 - self.facing * (28.0 + self.kite_height * 0.28) + math.sin(self.anim_t * 6.8) * 28.0
            fall_y = self.y - self.kite_height
            self.kite_pos[0] += (wobble_x - self.kite_pos[0]) * min(1.0, dt * 5.0)
            self.kite_pos[1] += (fall_y - self.kite_pos[1]) * min(1.0, dt * 6.0)
            self.kite_angle = math.sin(self.anim_t * 7.5) * 36.0
            if self.kite_height <= 56.0:
                # Sprint again to lift it back up!
                self.kite_phase = "run_launch"
                max_h = max(130.0, min(255.0, (world.taskbar.top - pr.top) * 0.34))
                self.kite_target_height = random.uniform(max_h * 0.72, max_h)
                # Pick the longer direction along the taskbar so Clawd has plenty of runway
                self.facing = 1 if (right_lim - self.x) >= (self.x - left_lim) else -1
                if self.speech_timer <= 0.3:
                    self.say(
                        self._pick_line("KITE_FLYING", [
                            "Chạy tiếp kéo diều bay lên lại nào!!",
                            "Đừng rớt nha diều ơi, tui chạy liền đây!",
                        ]),
                        2.8,
                    )

        # Keep kite cleanly inside screen bounds
        self.kite_pos[0] = max(float(pr.left + 22), min(float(pr.right - 22), self.kite_pos[0]))
        self.kite_pos[1] = max(float(pr.top + 24), min(float(world.taskbar.top - 18), self.kite_pos[1]))
        # Look up at the kite!
        self.look_target = (self.kite_pos[0], self.kite_pos[1])

        if self.state_timer <= 0.0:
            self.tilt_deg = 0.0
            self.expression = "happy"
            self.state = "HAPPY"
            self.state_timer = 2.4
            self.say("Thu dây cất diều thôi, chạy mệt mà vui quá~", 3.0)
