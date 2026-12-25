"""Cơn bướng: súng cối và tên lửa."""

from __future__ import annotations

import math
import random

from clawd.system.world import ScreenObject, WorldSnapshot


class MortarMixin:
    """Cơn bướng: súng cối và tên lửa."""

    def _step_mortar_state(self, dt: float, world: WorldSnapshot) -> None:
        """Stubborn >= 80%: Clawd MUST move within firing range (<= 380px) of your cursor
        (jetpack-hovering in mid-air if off the ground!), then launches homing rockets until HIT!"""
        mx, my = world.mouse_pos
        cx = self.x + self.pet_w / 2.0
        cy = self.y + self.pet_h / 2.0
        self.facing = 1 if mx >= cx else -1
        self.expression = "angry"
        self.tilt_deg *= 0.82

        is_airborne = (self.attached_obj_id is None and self.y + self.pet_h < world.taskbar.top - 6.0)
        self.mortar_hovering = is_airborne

        # Calm down once stubbornness drops below 65% (via clicking Clawd or time cooldown)
        if self.stubborn < 65.0:
            self.mortar_rage_active = False
            self.mortar_hovering = False
            self.expression = "normal"
            if is_airborne:
                self.state = "FALL"
                self.travel_style = "parachute"
                self._fall_style_decided = True
                self._fall_elapsed = 0.2
                self.vx = 0.0
                self.vy = 20.0
                self.say("Hừ... tạm tha cho chuột bạn, tui hạ cánh đây!", 3.2)
            else:
                self.travel_style = "none"
                self.state = "IDLE"
                self.state_timer = 3.0
                self.say("Hừ... tạm tha cho chuột bạn đó nha!", 3.0)
            return

        # Keep jetpack thruster smoke active while hovering in mid-air!
        if is_airborne:
            self.travel_style = "rocket"
            self._emit_trail(dt, interval=0.075)
        else:
            self.travel_style = "none"

        # Firing range check: if mouse is too far (> 380px), fly with jetpack closer first!
        dist_to_mouse = math.hypot(mx - cx, my - cy)
        MORTAR_RANGE = 380.0
        if dist_to_mouse > MORTAR_RANGE:
            # Close the gap smoothly: jetpack-fly to a vantage point ~220px away from the cursor!
            ang = math.atan2(cy - my, cx - mx)
            target_x = mx + math.cos(ang) * 220.0 - self.pet_w / 2.0
            target_y = my + math.sin(ang) * 200.0 - self.pet_h / 2.0
            pr = world.primary_rect
            target_x = max(pr.left + 20.0, min(pr.right - self.pet_w - 20.0, target_x))
            target_y = max(pr.top + 60.0, min(float(world.taskbar.top - self.pet_h), target_y))
            chase_dummy = ScreenObject(id="mortar_chase", kind="taskbar", rect=world.taskbar)
            use_rocket = is_airborne or (target_y < float(world.taskbar.top - self.pet_h - 10.0))
            self._jump_to_ledge(
                chase_dummy,
                world,
                duration=4.0,
                on_arrive="mortar_resume",
                dest_override=(target_x, target_y),
                force_style="rocket" if use_rocket else None,
            )
            if self.speech_timer <= 0.2:
                self.say(random.choice(["Xa quá, bay lại gần bắn mới tới!", "Đừng chạy! Tui bật phản lực đuổi theo đây!"]), 2.5)
            return

        # In range! Fire a homing missile (up to 5 active homing rockets at once!)
        self._mortar_fire_cooldown -= dt
        if self._mortar_fire_cooldown <= 0 and len(self.mortar_shells) < 5:
            self._mortar_fire_cooldown = random.uniform(1.3, 1.9)
            sx = cx + (12.0 * self.facing)
            sy = self.y + 1.0
            # Initial upward launch burst before homing seeker curves sharply toward cursor!
            self.mortar_shells.append(
                {
                    "x": sx,
                    "y": sy,
                    "vx": 140.0 * self.facing,
                    "vy": -340.0,
                    "speed": 430.0,
                    "age": 0.0,
                }
            )
            self.tilt_deg = -16.0 * self.facing
            self.trail_points.append((sx, sy, 0.0))

    def _step_mortar_projectiles(self, dt: float, world: WorldSnapshot) -> None:
        mx, my = world.mouse_pos
        kept_shells: list[dict] = []
        for sh in self.mortar_shells:
            sh["age"] += dt
            # Homing missile guidance: after 0.14s upward launch, relentlessly steer toward live mouse cursor!
            if sh["age"] > 0.14:
                dx = mx - sh["x"]
                dy = my - sh["y"]
                dist = math.hypot(dx, dy) or 1.0
                # Accelerate slightly over time so even fast mouse dodging eventually gets caught!
                cur_spd = min(640.0, sh["speed"] + sh["age"] * 45.0)
                desired_vx = (dx / dist) * cur_spd
                desired_vy = (dy / dist) * cur_spd
                turn_rate = min(1.0, dt * 7.5)
                sh["vx"] += (desired_vx - sh["vx"]) * turn_rate
                sh["vy"] += (desired_vy - sh["vy"]) * turn_rate
                # Normalize speed cleanly
                v_mag = math.hypot(sh["vx"], sh["vy"]) or 1.0
                sh["vx"] = (sh["vx"] / v_mag) * cur_spd
                sh["vy"] = (sh["vy"] / v_mag) * cur_spd

            sh["x"] += sh["vx"] * dt
            sh["y"] += sh["vy"] * dt

            # Dense smoke trail behind homing rocket
            if random.random() < 0.72:
                self.trail_points.append((sh["x"], sh["y"], 0.10))
                if len(self.trail_points) > 64:
                    self.trail_points.pop(0)

            pet_cx = self.x + self.pet_w / 2.0
            pet_cy = self.y + self.pet_h / 2.0
            dist_pet = math.hypot(sh["x"] - pet_cx, sh["y"] - pet_cy)
            hit_pet = (sh["age"] >= 0.42 and not self.is_dragging and dist_pet <= 25.0)

            dist_mouse = math.hypot(sh["x"] - mx, sh["y"] - my)
            hit_mouse = (not hit_pet and sh["age"] > 0.16 and dist_mouse <= 26.0)
            timed_out = (sh["age"] >= 18.0)

            if hit_pet:
                # BOOM! User lured Clawd's own homing rocket right back into Clawd!
                self.explosions.append(
                    {
                        "x": pet_cx,
                        "y": pet_cy,
                        "age": 0.0,
                        "hit_mouse": True,
                        "seed": random.uniform(0.0, 6.28),
                    }
                )
                self.stubborn = min(100.0, self.stubborn + 15.0)
                self.save_stats()
                was_airborne = (self.y + self.pet_h < world.taskbar.top - 18.0)
                self.mortar_hovering = False
                self.attached_obj_id = None
                self.attached_last_rect = None
                self.occlusion_rect = None
                dir_x = 1.0 if sh["vx"] >= 0 else -1.0
                if was_airborne:
                    # Knocked out of the sky: blasted sideways & tumbling down!
                    self.vx = max(-520.0, min(520.0, sh["vx"] * 0.72))
                    if abs(self.vx) < 180.0:
                        self.vx = dir_x * 240.0
                    self.vy = max(140.0, min(320.0, sh["vy"] * 0.45 + 160.0))
                else:
                    # Standing on ground: blasted upward & flung across to another spot!
                    self.vx = dir_x * random.uniform(380.0, 540.0)
                    self.vy = -440.0
                self.state = "THROWN"
                self.travel_style = "rocket"
                self.expression = "dizzy"
                self._throw_bounces = 0
                self._throw_elapsed = 0.0
                self._throw_hit_wall = True  # stunned by blast -> cannot parachute, crashes down dizzy!
                self.say(
                    random.choice([
                        "Á á á!! Dụ tên lửa nổ trúng chính tui rồi!!",
                        "Bùm!! Gậy ông đập lưng ông đau quá trời!!",
                        "Ơ kìa sao bạn lừa tên lửa quay lại đâm tui thế!!",
                    ]),
                    3.2,
                )
            elif hit_mouse or timed_out:
                # BOOM! Big colorful firework explosion right on the cursor!
                self.explosions.append(
                    {
                        "x": sh["x"],
                        "y": sh["y"],
                        "age": 0.0,
                        "hit_mouse": hit_mouse,
                        "seed": random.uniform(0.0, 6.28),
                    }
                )
                if hit_mouse:
                    self.stubborn = max(0.0, self.stubborn - 8.0)
                    self.save_stats()
                if hit_mouse and self.speech_timer <= 0.3:
                    self.say(
                        random.choice([
                            "Bùm! Tên lửa trúng ngay chuột rồi nha!",
                            "Pháo hoa nổ trúng chuột nè!",
                            "Chừa cái tội hay ném tui đi!",
                        ]),
                        2.6,
                    )
            else:
                kept_shells.append(sh)
        self.mortar_shells = kept_shells

        # Advance & prune explosions
        self.explosions = [ex for ex in self.explosions if ex["age"] + dt < 0.72]
        for ex in self.explosions:
            ex["age"] += dt
