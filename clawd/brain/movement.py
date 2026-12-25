"""Đi, rơi, bị ném, nhảy, bay và leo trèo."""

from __future__ import annotations

import math
import random
from typing import Optional, Tuple

from clawd.system.world import Rect, ScreenObject, WorldSnapshot


class MovementMixin:
    """Đi, rơi, bị ném, nhảy, bay và leo trèo."""

    def _step_thrown(self, dt: float, world: WorldSnapshot) -> None:
        """Physics for tossing Clawd across the screen:
        - Spins through the air for a stretch; if it did NOT hit any wall and still has altitude,
          it recovers balance mid-air and pops a parachute / Iron-Man rocket brake!
        - If it slams into a screen wall/ceiling, it loses balance completely and crashes down DIZZY!"""
        self._throw_elapsed += dt
        prev_bottom = self.y + self.pet_h
        self.vy += self.GRAVITY * 0.92 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.992
        self.tilt_deg += (680.0 if self.vx >= 0 else -680.0) * dt
        self._emit_trail(dt, interval=0.03)

        vr = world.virtual_rect
        # Bounce off Left / Right / Top screen walls!
        bounced = False
        if self.x <= vr.left:
            self.x = float(vr.left)
            self.vx = abs(self.vx) * 0.68
            bounced = True
        elif self.x + self.pet_w >= vr.right:
            self.x = float(vr.right - self.pet_w)
            self.vx = -abs(self.vx) * 0.68
            bounced = True
        if self.y <= vr.top:
            self.y = float(vr.top)
            self.vy = abs(self.vy) * 0.55
            bounced = True

        if bounced:
            self._throw_hit_wall = True
            self._throw_bounces += 1
            self.stubborn = min(100.0, self.stubborn + 4.0)
            # Impact dust burst
            for _ in range(3):
                self.trail_points.append(
                    (self.x + self.pet_w / 2.0 + random.uniform(-10, 10), self.y + self.pet_h / 2.0 + random.uniform(-10, 10), 0.0)
                )
            if self._throw_bounces == 1:
                self.say(
                    random.choice([
                        "Bốp! Đập tường mất thăng bằng rồi!!",
                        "Á! Nảy tường chóng mặt quá, rơi luôn rồi!!",
                    ]),
                    2.5,
                )

        # Mid-air balance recovery: ONLY if Clawd has NOT hit a wall, flew for a bit, is descending, and still high enough!
        height_above_floor = (world.taskbar.top - self.pet_h) - self.y
        if (
            not self._throw_hit_wall
            and self._throw_elapsed >= 0.48
            and self.vy >= 40.0
            and height_above_floor > 125.0
        ):
            stunt = random.choices(["parachute", "rocket"], weights=[0.72, 0.28], k=1)[0]
            self.state = "FALL"
            self.travel_style = stunt
            self._fall_style_decided = True
            self._fall_elapsed = 0.22
            self.vx *= 0.35
            self.vy = min(self.vy, 160.0)
            self.tilt_deg = 0.0
            if stunt == "parachute":
                self.say(
                    random.choice([
                        "Hú hồn! Kịp lấy thăng bằng bung dù!",
                        "Ổn định rồi, lượn dù hạ cánh đây~",
                    ]),
                    2.8,
                )
            else:
                self.say(
                    random.choice([
                        "Kịp bật phản lực phanh kiểu Iron Man!",
                        "Lấy lại thăng bằng rồi, phanh phản lực!",
                    ]),
                    2.8,
                )
            return

        # Check landing on ledges or taskbar
        # Keep Clawd cleanly inside screen horizontal bounds while gliding
        vr = world.virtual_rect
        self.x = max(float(vr.left + 4), min(float(vr.right - self.pet_w - 4), self.x))

        new_bottom = self.y + self.pet_h
        floor_y = world.taskbar.top - self.pet_h
        landed_obj: Optional[ScreenObject] = None
        land_y: Optional[float] = None
        if self.vy > 0:
            found = self._find_landing_surface(prev_bottom, new_bottom, world)
            if found is not None:
                land_y = found[0] - self.pet_h
                landed_obj = found[1]
            elif self.y >= floor_y:
                land_y = float(floor_y)

        if land_y is not None:
            self.y = land_y
            # First hit bounces once if still fast!
            if abs(self.vy) > 360 and self._throw_bounces < 2:
                self.vy = -abs(self.vy) * 0.42
                self.vx *= 0.62
                self._throw_bounces += 1
                self.trail_points.append((self.x + self.pet_w * 0.25, self.y + self.pet_h, 0.0))
                self.trail_points.append((self.x + self.pet_w * 0.75, self.y + self.pet_h, 0.0))
                return

            # Final stop -> DIZZY with orbiting stars!
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.travel_style = "none"
            if landed_obj is not None:
                self.attached_obj_id = landed_obj.id
                self.attached_last_rect = landed_obj.rect
            else:
                self.attached_obj_id = None
            self.state = "DIZZY"
            self.state_timer = 1.45
            self.say(random.choice(["Ui da... thấy cả sao trời!", "Chóng mặt quá đi mất..."]), 2.2)

    def _step_fall(self, dt: float, world: WorldSnapshot) -> None:
        self._fall_elapsed += dt
        prev_bottom = self.y + self.pet_h
        height_above_floor = (world.taskbar.top - self.pet_h) - self.y

        # After 0.16s of drop from high up, pull a swoopy stunt (mostly wide S-curve parachute glide!)
        if not self._fall_style_decided and self._fall_elapsed >= 0.16:
            self._fall_style_decided = True
            if height_above_floor > 120:
                stunt = random.choices(["parachute", "rocket_brake", "squash"], weights=[0.68, 0.22, 0.10], k=1)[0]
                if stunt == "parachute":
                    self.travel_style = "parachute"
                    self.say(random.choice(["May quá có mang dù!", "Hạ cánh lượn gió đây~"]), 2.6)
                elif stunt == "rocket_brake":
                    self.travel_style = "rocket"
                    self.say(random.choice(["Bật phản lực phanh gấp!", "Hạ cánh kiểu Iron Man!"]), 2.6)
                else:
                    self.travel_style = "none"
                    self.say("Á á á lượn vòng vòng rồi!", 2.0)

        if self.travel_style == "parachute":
            # Realistic air-drag parachute: starts with drop momentum, then progressively decelerates
            # slower and slower as the canopy fills and nears the ground!
            floor_ratio = max(0.0, min(1.0, height_above_floor / 420.0))
            target_vy = 26.0 + 78.0 * floor_ratio  # ~104 px/s high up -> smoothly slows down to ~26 px/s at touchdown
            if self.vy > target_vy:
                self.vy = max(target_vy, self.vy - (self.vy - target_vy) * min(1.0, dt * 3.2) - 45.0 * dt)
            else:
                self.vy = min(target_vy, self.vy + 60.0 * dt)
            sway_amp = 42.0 + 48.0 * floor_ratio
            sway_vx = math.sin(self.anim_t * 2.0) * sway_amp
            self.x += (self.vx * 0.14 + sway_vx) * dt
            self.y += self.vy * dt
            self.vx *= 0.94
            self.tilt_deg = math.cos(self.anim_t * 2.0) * (10.0 + 10.0 * floor_ratio)
        elif self.travel_style == "rocket":
            # Jetpack Iron-Man braking: accelerates briefly high up, then progressively decelerates as it nears landing!
            if height_above_floor < 280.0:
                target_vy = 32.0 + 130.0 * max(0.0, height_above_floor / 280.0)
                self.vy += (target_vy - self.vy) * min(1.0, dt * 4.5)
            else:
                self.vy = min(190.0, self.vy + self.GRAVITY * 0.18 * dt)
            sway_vx = math.sin(self.anim_t * 2.6) * 45.0
            self.x += (self.vx * 0.6 + sway_vx) * dt
            self.y += self.vy * dt
            self.vx *= 0.94
            self.tilt_deg = max(-20.0, min(20.0, -(self.vx * 0.02 + sway_vx * 0.14)))
            self._emit_trail(dt, interval=0.04)
        else:
            # Leaf-like fluttering glide instead of a rigid vertical line!
            self.vy = min(480.0, self.vy + self.GRAVITY * 0.65 * dt)
            flutter_vx = math.sin(self.anim_t * 4.6) * 95.0
            self.x += (self.vx * 0.7 + flutter_vx) * dt
            self.y += self.vy * dt
            self.vx *= 0.97
            self.tilt_deg = math.cos(self.anim_t * 4.6) * 18.0

        # Keep Clawd cleanly inside screen horizontal bounds while gliding
        vr = world.virtual_rect
        self.x = max(float(vr.left + 4), min(float(vr.right - self.pet_w - 4), self.x))

        new_bottom = self.y + self.pet_h

        # Check landing on any visible ledge (popups -> ui_elements -> windows -> desktop icons -> taskbar)
        if self.vy >= 0:
            landed = self._find_landing_surface(prev_bottom, new_bottom, world)
            if landed is not None:
                ledge_y, obj = landed
                self._finish_fall_landing(ledge_y - self.pet_h, obj, world)
                return

        # Fallback floor: taskbar top
        floor_y = world.taskbar.top - self.pet_h
        if self.y >= floor_y:
            self._finish_fall_landing(float(floor_y), None, world)

    def _finish_fall_landing(
        self, land_y: float, obj: Optional[ScreenObject], world: WorldSnapshot
    ) -> None:
        hard_impact = (self.travel_style == "none") and (self.vy > 480 or self._fall_elapsed > 0.45)
        used_stunt = self.travel_style in ("parachute", "rocket")

        # Clamp y so Clawd's head is NEVER clipped above the top edge of the monitor (e.g. top-row Desktop icons!)
        self.y = max(float(world.virtual_rect.top + 4), land_y)
        self.vy = 0.0
        self.vx = 0.0
        self.tilt_deg = 0.0
        self.travel_style = "none"
        self._fall_elapsed = 0.0
        self._fall_style_decided = False

        if obj is not None:
            self.attached_obj_id = obj.id
            self.attached_last_rect = obj.rect
        else:
            self.attached_obj_id = None
            self.attached_last_rect = None

        # Landing dust puff
        self.trail_points.append((self.x + self.pet_w * 0.25, self.y + self.pet_h, 0.0))
        self.trail_points.append((self.x + self.pet_w * 0.75, self.y + self.pet_h, 0.0))

        if hard_impact:
            self.state = "SQUISH"
            self.state_timer = 0.85
            self.say(random.choice(["Ui da bẹp dí rồi!", "Đau mông quá trời!"]), 2.6)
        elif used_stunt:
            self.state = "HAPPY"
            self.expression = "happy"
            self.state_timer = 1.6
        else:
            self.state = "SIT" if (obj is not None and random.random() < 0.6) else "IDLE"
            self.state_timer = random.uniform(2.0, 4.0)

        activity, self._activity_after_landing = self._activity_after_landing, None
        if activity is not None:
            text, timer = self.speech_text, self.speech_timer
            self.trigger_activity(activity, world)
            if timer > 0.5:
                self.speech_text, self.speech_timer = text, timer

    def _is_off_the_ground(self, world: WorldSnapshot) -> bool:
        if self.state in ("HOP", "FALL", "THROWN", "CLIMB"):
            return True
        if self.state == "PEEK" and self.peek_side in ("left", "right"):
            return True
        return self.attached_obj_id is None and self.y + self.pet_h < world.taskbar.top - 10.0

    def _start_parachute(self) -> None:
        self.attached_obj_id = None
        self.attached_last_rect = None
        self.occlusion_rect = None
        self.state = "FALL"
        self.travel_style = "parachute"
        self._fall_style_decided = True
        self._fall_elapsed = 0.2
        self.vx = 0.0
        self.vy = 20.0

    def _find_landing_surface(
        self, prev_bottom: float, new_bottom: float, world: WorldSnapshot
    ) -> Optional[Tuple[float, Optional[ScreenObject]]]:
        cx = self.x + self.pet_w / 2.0
        candidates: list[Tuple[float, ScreenObject]] = []
        pool = world.popups + world.ui_elements + world.windows + world.desktop_icons
        if self.visual_ledge_obj is not None:
            pool = [self.visual_ledge_obj] + pool
        for obj in pool:
            r = obj.rect
            if r.left + 6 <= cx <= r.right - 6:
                if prev_bottom <= r.top + 8 and new_bottom >= r.top:
                    candidates.append((float(r.top), obj))
        if candidates:
            candidates.sort(key=lambda item: item[0])
            return candidates[0]
        return None

    def _step_walk(self, dt: float, world: WorldSnapshot, speed: float) -> None:
        self.state_timer -= dt
        self.x += self.facing * speed * dt

        # Check if walking on an attached object's ledge
        if self.attached_obj_id:
            obj = self.visual_ledge_obj if self.attached_obj_id == "visual_ledge" else world.find_by_id(self.attached_obj_id)
            if obj:
                r = obj.rect
                if self.x < r.left + 2:
                    self.x = r.left + 2
                    if self.cfg.enable_hiding and "left" in self._valid_peek_sides(r, world) and random.random() < 0.4:
                        self._begin_peek(obj, world, side="left", duration=random.uniform(6.0, 11.0))
                        return
                    self.facing = 1
                elif self.x + self.pet_w > r.right - 2:
                    self.x = r.right - self.pet_w - 2
                    if self.cfg.enable_hiding and "right" in self._valid_peek_sides(r, world) and random.random() < 0.4:
                        self._begin_peek(obj, world, side="right", duration=random.uniform(6.0, 11.0))
                        return
                    self.facing = -1
                self.y = float(max(world.virtual_rect.top + 4, r.top - self.pet_h))
            else:
                self.attached_obj_id = None
                self.state = "FALL"
                return
        else:
            # Walking on taskbar
            self.y = world.taskbar.top - self.pet_h
            if self.x <= world.primary_rect.left + 8:
                self.facing = 1
            elif self.x + self.pet_w >= world.primary_rect.right - 8:
                self.facing = -1

        if self.state_timer <= 0:
            self._choose_next_autonomous_behavior(world)

    def _step_climb(self, dt: float, world: WorldSnapshot) -> None:
        obj = world.find_by_id(self.attached_obj_id) if self.attached_obj_id else None
        if obj is None:
            self.attached_obj_id = None
            self.state = "FALL"
            return

        r = obj.rect
        self.y -= self.CLIMB_SPEED * dt
        if self.climb_side == "left":
            self.x = r.left - self.pet_w + 6
            self.tilt_deg = 12.0
        else:
            self.x = r.right - 6
            self.tilt_deg = -12.0

        # Reached the top of the window!
        if self.y <= r.top - self.pet_h:
            self.y = r.top - self.pet_h
            self.x = max(r.left + 8, min(r.right - self.pet_w - 8, self.x + (18 if self.climb_side == "left" else -18)))
            self.tilt_deg = 0.0
            self.state = "SIT"
            self.state_timer = random.uniform(4.0, 8.0)

    def _step_chase_mouse(self, dt: float, world: WorldSnapshot) -> None:
        self.state_timer -= dt
        mx, _ = world.mouse_pos
        dx = mx - (self.x + self.pet_w / 2.0)
        if abs(dx) > 58:
            self.facing = 1 if dx > 0 else -1
            self.x += self.facing * self.RUN_SPEED * 0.85 * dt
        self.y = world.taskbar.top - self.pet_h
        if self.state_timer <= 0:
            self.state = "IDLE"
            self.state_timer = 2.0

    def _step_backflip(self, dt: float) -> None:
        self._flip_elapsed += dt
        t = min(1.0, self._flip_elapsed / self._flip_duration)
        # Parabolic vertical jump + full 360 degree spin!
        self.y = self._flip_base_y - math.sin(t * math.pi) * 82.0
        self.tilt_deg = t * 360.0 * self.facing
        if t >= 1.0:
            self.y = self._flip_base_y
            self.tilt_deg = 0.0
            self.state = "HAPPY"
            self.state_timer = 1.4

    def _jump_to_ledge(
        self,
        obj: ScreenObject,
        world: WorldSnapshot,
        duration: float = 6.0,
        on_arrive: str = "sit",
        dest_override: Optional[Tuple[float, float]] = None,
        force_style: Optional[str] = None,
    ) -> None:
        r = obj.rect
        if dest_override is None and obj.kind != "icon" and r.top < world.virtual_rect.top + self.pet_h + 16:
            # Maximized window is flush with top of screen; don't jump to ceiling (but ALWAYS allow top-row Desktop icons!)
            self.state = "WALK"
            self.facing = random.choice([-1, 1])
            self.state_timer = 3.5
            return

        self.occlusion_rect = None
        self.attached_obj_id = None
        if dest_override is not None:
            dest_x, dest_y = dest_override
        else:
            span = max(0.0, r.width - self.pet_w - 8)
            dest_x = r.left + 4 + random.uniform(0.0, span)
            dest_y = float(max(world.virtual_rect.top + 2, r.top - self.pet_h))

        dx = dest_x - self.x
        dy = dest_y - self.y  # negative = going UP, positive = going DOWN
        dist = math.hypot(dx, dy)

        # Pick varied, natural traversal animation (running, bouncy jumping, parachute, or jetpack — NOT always jetpack!)
        if force_style == "rocket":
            self.travel_style = "rocket"
            self._hop_windup_time = 0.22
            self._hop_duration = max(1.45, min(3.50, dist / 185.0))
        elif force_style == "run_jump":
            self.travel_style = "run_jump"
            self._hop_windup_time = 0.16
            self._hop_duration = max(0.55, min(1.05, dist / 300.0))
        elif force_style == "run_to":
            self.travel_style = "run_to"
            self._hop_windup_time = 0.06
            self._hop_duration = max(0.45, min(3.80, dist / 285.0))
        elif dy > 95:
            # Going DOWN from high up -> open colorful parachute / kite and glide down slowly!
            self.travel_style = "parachute"
            self._hop_windup_time = 0.24
            self._hop_duration = max(2.90, min(6.00, dist / 85.0))
        elif abs(dy) <= 48 and abs(self.y + self.pet_h - world.taskbar.top) <= 18:
            # Horizontal travel along the Taskbar (Music Spot, Work Desk, etc.) -> mostly RUN or HOP!
            roll = random.random()
            if roll < 0.55:
                self.travel_style = "run_to"
                self._hop_windup_time = 0.06
                self._hop_duration = max(0.45, min(3.80, dist / 285.0))
            elif roll < 0.85:
                self.travel_style = "run_jump"
                self._hop_windup_time = 0.20
                self._hop_duration = max(0.75, min(1.65, dist / 340.0))
            else:
                self.travel_style = "rocket"
                self._hop_windup_time = 0.30
                self._hop_duration = max(1.80, min(3.60, dist / 185.0))
        elif dy < -140 or dist > 460:
            # Going UP or FAR (Dining, Water, Study, upper icons) -> 55% energetic jump, 45% jetpack!
            if random.random() < 0.55:
                self.travel_style = "run_jump"
                self._hop_windup_time = 0.24
                self._hop_duration = max(0.85, min(1.85, dist / 320.0))
            else:
                self.travel_style = "rocket"
                self._hop_windup_time = 0.34
                self._hop_duration = max(2.10, min(4.20, dist / 175.0))
        else:
            # Short / medium hop -> crouch windup + smooth parabolic jump!
            self.travel_style = "run_jump"
            self._hop_windup_time = 0.24
            self._hop_duration = max(0.70, min(1.35, dist / 290.0))

        self.travel_phase = "windup"
        self._hop_start = (self.x, self.y)
        self._hop_end = (dest_x, dest_y)
        self._hop_elapsed = 0.0
        self._hop_land_time = 0.02 if on_arrive == "mortar_resume" else 0.14
        self._hop_target_obj_id = obj.id
        self._hop_after_duration = duration
        self._hop_on_arrive = on_arrive
        self.facing = 1 if dx >= 0 else -1
        self.vx = 0.0
        self.vy = 0.0
        self.state = "HOP"

    def _step_hop(self, dt: float, world: WorldSnapshot) -> None:
        self._hop_elapsed += dt

        # Phase 1: Windup (crouch / ignite rocket / open parachute)
        if self.travel_phase == "windup":
            if self.travel_style == "rocket":
                # Slight vibration & ignition sparks/smoke
                self.tilt_deg = math.sin(self.anim_t * 60.0) * 5.0
                self._emit_trail(dt, interval=0.05)
            elif self.travel_style == "run_jump":
                # Little running-start step back before jumping
                self.x -= self.facing * 26.0 * dt
                self._hop_start = (self.x, self.y)
                self._emit_trail(dt, interval=0.09)
            if self._hop_elapsed >= self._hop_windup_time:
                self._hop_elapsed = 0.0
                self.travel_phase = "air"
                self.tilt_deg = 0.0
            return

        # Phase 2: In-air traversal
        if self.travel_phase == "air":
            t = min(1.0, self._hop_elapsed / self._hop_duration)
            sx, sy = self._hop_start
            ex, ey = self._hop_end

            if self.travel_style == "rocket":
                # Quintic smootherstep S-curve: smoothly ACCELERATES from 0 at takeoff,
                # cruises through the middle, then smoothly DECELERATES to 0 approaching landing!
                ease = t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
                arc = math.sin(t * math.pi) * min(90.0, max(30.0, abs(ex - sx) * 0.12))
                nx = sx + (ex - sx) * ease
                ny = sy + (ey - sy) * ease - arc
                # Smoothly level out tilt as jetpack slows down near destination
                speed_factor = 30.0 * (t * t) * ((1.0 - t) ** 2)
                angle = math.degrees(math.atan2(ny - self.y, nx - self.x)) + 90.0
                self.tilt_deg = max(-38.0, min(38.0, angle * 0.42 * min(1.0, speed_factor)))
                self.x, self.y = nx, ny
                self._emit_trail(dt, interval=0.038)
            elif self.travel_style == "parachute":
                # Cubic ease-out deceleration: starts faster when opening canopy,
                # then progressively slows down and sways more gently as it nears touchdown!
                ease_out = 1.0 - (1.0 - t) ** 3
                sway = math.sin(t * math.pi * 3.0) * 32.0 * (1.0 - t * 0.72)
                self.x = sx + (ex - sx) * ease_out + sway
                self.y = sy + (ey - sy) * ease_out
                self.tilt_deg = math.cos(t * math.pi * 3.0) * (16.0 * (1.0 - t * 0.55))
            elif self.travel_style == "run_to":
                # Energetic ground sprint along the Taskbar with cute dust puffs!
                ease = t * t * (3.0 - 2.0 * t)
                self.x = sx + (ex - sx) * ease
                self.y = sy + (ey - sy) * ease
                self.facing = 1 if ex >= sx else -1
                self.tilt_deg = self.facing * 9.5
                self._emit_trail(dt, interval=0.14)
            else:
                # Classic energetic parabolic jump!
                arc_h = min(155.0, max(55.0, abs(ex - sx) * 0.28 + abs(ey - sy) * 0.18))
                self.x = sx + (ex - sx) * t
                self.y = sy + (ey - sy) * t - math.sin(t * math.pi) * arc_h
                self.tilt_deg = (1.0 - 2.0 * t) * (-16.0 if ex >= sx else 16.0)

            if t >= 1.0:
                self.x, self.y = ex, ey
                self.tilt_deg = 0.0
                self.travel_phase = "land"
                self._hop_elapsed = 0.0
                # Landing dust puff
                self.trail_points.append((self.x + self.pet_w * 0.3, self.y + self.pet_h, 0.0))
                self.trail_points.append((self.x + self.pet_w * 0.7, self.y + self.pet_h, 0.0))
            return

        # Phase 3: Landing squash recovery
        if self._hop_elapsed >= self._hop_land_time:
            self.travel_style = "none"
            self.travel_phase = "air"
            if self._hop_on_arrive == "mortar_resume":
                self.attached_obj_id = None
                self.occlusion_rect = None
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.mortar_hovering = (self.y + self.pet_h < world.taskbar.top - 6.0)
                self.travel_style = "rocket" if self.mortar_hovering else "none"
                self.state = "MORTAR"
                self._mortar_fire_cooldown = 0.25
                return
            if self._hop_on_arrive == "arrive_play":
                self.attached_obj_id = None
                self.occlusion_rect = None
                self.y = float(world.taskbar.top - self.pet_h)
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "HAPPY"
                self.expression = "happy"
                self.state_timer = 2.4
                return
            if self._hop_on_arrive == "start_kite":
                self._begin_kite_run(world, say_line=True)
                return
            if self._hop_on_arrive == "drink_at_water":
                water_ic = self._find_water_icon(world)
                if water_ic is not None:
                    self.attached_obj_id = water_ic.id
                    self.attached_last_rect = water_ic.rect
                    self.active_water_rect = water_ic.rect
                    self.water_phase_elapsed = 0.0
                    self.x = water_ic.rect.left + water_ic.rect.width * 0.68
                    self.y = float(max(world.virtual_rect.top + 4, water_ic.rect.bottom - self.pet_h - 3))
                    self.facing = -1
                else:
                    self.attached_obj_id = None
                    self.active_water_rect = None
                self.occlusion_rect = None
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "COFFEE"
                self.state_timer = 6.2
                return
            if self._hop_on_arrive == "eat_at_dining":
                dining_ic = self._find_dining_icon(world)
                if dining_ic is not None:
                    self.attached_obj_id = dining_ic.id
                    self.attached_last_rect = dining_ic.rect
                    self.active_dining_rect = dining_ic.rect
                    self.x = dining_ic.rect.cx - self.pet_w / 2.0
                    self.y = float(max(world.virtual_rect.top + 4, dining_ic.rect.top - self.pet_h * 0.08))
                else:
                    self.attached_obj_id = None
                    self.active_dining_rect = None
                self.occlusion_rect = None
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "SNACK"
                self.state_timer = 12.0
                return
            if self._hop_on_arrive == "study_at_desk":
                study_ic = self._find_study_icon(world)
                if study_ic is not None:
                    self.attached_obj_id = study_ic.id
                    self.attached_last_rect = study_ic.rect
                    self.active_study_rect = study_ic.rect
                    self.x = study_ic.rect.cx - self.pet_w / 2.0
                    self.y = float(max(world.virtual_rect.top + 4, study_ic.rect.top - self.pet_h * 0.08))
                else:
                    self.attached_obj_id = None
                    self.active_study_rect = None
                self.occlusion_rect = None
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "READING"
                self.expression = "curious"
                self.state_timer = max(5.0, float(self._hop_after_duration or 16.0))
                self.study_min_lock_timer = 5.0
                self._study_refresh_timer = 6.5
                self.study_speech_requested = True
                return
            if self._hop_on_arrive == "sleep_step":
                bed_icon = self._find_bed_icon(world)
                nap_dur = self._sleep_climb_nap_dur
                if self._sleep_climb_queue:
                    nx, ny = self._sleep_climb_queue.pop(0)
                    dummy = bed_icon or ScreenObject(id="sleep_step_pt", kind="icon", rect=Rect(int(nx), int(ny), int(nx + 40), int(ny + 40)))
                    self._jump_to_ledge(
                        dummy,
                        world,
                        duration=nap_dur,
                        on_arrive="sleep_step",
                        dest_override=(nx, ny),
                        force_style="run_jump",
                    )
                    return
                if bed_icon is not None:
                    dest_x = bed_icon.rect.left + bed_icon.rect.width * 0.22
                    dest_y = float(max(world.virtual_rect.top + 4, bed_icon.rect.top + bed_icon.rect.height * 0.24))
                    self._jump_to_ledge(
                        bed_icon,
                        world,
                        duration=nap_dur,
                        on_arrive="sleep_at_bed",
                        dest_override=(dest_x, dest_y),
                        force_style="run_jump",
                    )
                    return
            if self._hop_on_arrive == "sleep_at_bed":
                bed_icon = self._find_bed_icon(world)
                if bed_icon is not None:
                    self.attached_obj_id = bed_icon.id
                    self.attached_last_rect = bed_icon.rect
                    self.sleeping_bed_rect = bed_icon.rect
                    self.bed_tuck_progress = 0.0
                    self.x = bed_icon.rect.left + bed_icon.rect.width * 0.22
                    self.y = float(max(world.virtual_rect.top + 4, bed_icon.rect.top + bed_icon.rect.height * 0.24))
                elif self._last_known_bed_rect is not None:
                    r = self._last_known_bed_rect
                    self.attached_obj_id = None
                    self.sleeping_bed_rect = r
                    self.bed_tuck_progress = 1.0
                    self.x = r.left + r.width * 0.22
                    self.y = float(max(world.virtual_rect.top + 4, r.top + r.height * 0.24))
                else:
                    # Never fall asleep floating on top of an app window without a real Desktop bed!
                    self.attached_obj_id = None
                    self.sleeping_bed_rect = None
                    self.state = "SIT"
                    self.state_timer = 6.0
                    return
                self.occlusion_rect = None
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "SLEEP"
                self.state_timer = max(300.0, self._hop_after_duration)
                return
            if self._hop_on_arrive == "music_chill":
                self.attached_obj_id = None
                self.occlusion_rect = None
                self.x, self.y = self._music_spot_seat_pos(world)
                self.facing = 1
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "MUSIC_DANCE"
                self.expression = "happy"
                self.state_timer = 6.0
                return
            if self._hop_on_arrive == "work_at_desk":
                self.attached_obj_id = None
                self.occlusion_rect = None
                self.x, self.y = self._work_desk_seat_pos(world)
                self.vx = 0.0
                self.vy = 0.0
                self.tilt_deg = 0.0
                self.state = "CODE_LAPTOP"
                self.state_timer = 14.0
                return
            if self._hop_on_arrive == "peek_taskbar":
                self.attached_obj_id = None
                self.occlusion_rect = world.taskbar
                self.peek_side = "taskbar"
                self.peek_phase = "enter_hide"
                self._peek_anchor_x = self.x
                self._peek_anchor_y = float(world.taskbar.top - self.pet_h)
                self.state = "PEEK"
                self.state_timer = self._hop_after_duration
                return

            obj = world.find_by_id(self._hop_target_obj_id) if self._hop_target_obj_id else None
            if obj is not None:
                self.attached_obj_id = obj.id
                self.attached_last_rect = obj.rect
                if self._hop_on_arrive == "climb":
                    self.state = "CLIMB"
                    self.state_timer = 8.0
                elif self._hop_on_arrive == "peek":
                    self._begin_peek(
                        obj,
                        world,
                        side=self._hop_peek_side,
                        duration=self._hop_after_duration,
                        already_at_edge=True,
                    )
                else:
                    self.y = float(max(world.virtual_rect.top + 4, obj.rect.top - self.pet_h))
                    self.state = "SIT" if random.random() < 0.65 else "WALK"
                    self.state_timer = self._hop_after_duration
            else:
                self.state = "FALL"

    def _emit_trail(self, dt: float, interval: float = 0.04) -> None:
        self._trail_emit_accum += dt
        if self._trail_emit_accum >= interval:
            self._trail_emit_accum = 0.0
            self.trail_points.append(
                (
                    self.x + self.pet_w / 2.0 + random.uniform(-3.0, 3.0),
                    self.y + self.pet_h + 2.0,
                    0.0,
                )
            )
            if len(self.trail_points) > 16:
                self.trail_points.pop(0)

    def _begin_climb(self, obj: ScreenObject, world: WorldSnapshot) -> None:
        r = obj.rect
        self.climb_side = "left" if (r.left > self.pet_w + 10 and random.random() < 0.5) else "right"
        dest_y = min(r.bottom - self.pet_h, r.top + min(r.height * 0.7, 260))
        dest_x = (r.left - self.pet_w + 6) if self.climb_side == "left" else (r.right - 6)
        self._jump_to_ledge(obj, world, duration=8.0, on_arrive="climb", dest_override=(dest_x, dest_y))
