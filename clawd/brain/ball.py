"""Bóng và bóng chuyền."""

from __future__ import annotations

import math
import random
from typing import Tuple

from clawd.system.world import WorldSnapshot


class BallMixin:
    """Bóng và bóng chuyền."""

    def _predict_ball_landing_x(self, world: WorldSnapshot, target_y: float) -> float:
        """Predict where the active ball will descend to target_y for crisp 2-pet volleyball passes."""
        pr = world.primary_rect
        bx, by = self.ball_pos
        bvx, bvy = self.ball_vel
        g = self.GRAVITY * 0.62
        # Solve 0.5*g*t^2 + bvy*t + (by - target_y) = 0 for the future descent root
        c = by - target_y
        disc = bvy * bvy - 2.0 * g * c
        if disc >= 0.0 and g > 1.0:
            t_hit = (-bvy + math.sqrt(disc)) / g
            t_hit = max(0.0, min(1.35, t_hit))
        else:
            t_hit = 0.22
        px = bx + bvx * t_hit
        # Reflect once off screen edges so pets anticipate wall bounces cleanly
        left_b = float(pr.left + 28.0)
        right_b = float(pr.right - 28.0)
        if px < left_b:
            px = left_b + (left_b - px) * 0.80
        elif px > right_b:
            px = right_b - (px - right_b) * 0.80
        return max(left_b, min(right_b, px))

    def _compute_pass_velocity(
        self, src_x: float, src_y: float, dst_x: float, dst_y: float, flight_t: float
    ) -> Tuple[float, float]:
        """Exact ballistic volleyball arc velocity from (src_x, src_y) to (dst_x, dst_y)."""
        ft = max(0.65, min(1.35, flight_t))
        g = self.GRAVITY * 0.62
        vx = (dst_x - src_x) / ft
        vy = (dst_y - src_y - 0.5 * g * ft * ft) / ft
        vx = max(-520.0, min(520.0, vx))
        vy = max(-680.0, min(-300.0, vy))
        return vx, vy

    def start_volleyball_rally(self, world: WorldSnapshot) -> None:
        """Instantly launch a 2-pet volleyball rally between Clawd and the pixel puppy!"""
        if self._too_focused_to_play():
            return
        pr = world.primary_rect
        floor_y = float(world.taskbar.top - self.pet_h)
        self.bone_mode = "in_tray"
        self.bone_hovering = False
        self.ball_mode = "active"
        self.vb_court_progress = 0.0
        self.ball_combo = 0
        self.ball_store_after_catch = False
        self._ball_pending_need = None
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.sleeping_bed_rect = None
        self.active_water_rect = None
        self.active_dining_rect = None
        self.active_study_rect = None
        self.mortar_hovering = False
        self.y = floor_y
        self.vx = 0.0
        self.vy = 0.0
        self.state = "BALL_PLAY"
        self.expression = "happy"

        pet_cx = self.x + self.pet_w / 2.0
        self.ball_pos = [pet_cx, self.y - 6.0]
        if self.cfg.enable_mini_cat:
            # Pick a comfortable side for the puppy (~280px away) and serve right toward it!
            dir_dog = 1.0 if pet_cx < pr.cx else -1.0
            dog_target_x = max(float(pr.left + 80.0), min(float(pr.right - 80.0), pet_cx + dir_dog * 290.0))
            dst_y = float(world.taskbar.top - 24.0)
            vx, vy = self._compute_pass_velocity(pet_cx, self.y - 6.0, dog_target_x, dst_y, 1.02)
            self.ball_vel = [vx, vy]
            self._ball_next_hitter = "dog"
            self._ball_kick_cooldown = 0.35
            self._dog_kick_cooldown = 0.15
            self.facing = 1 if dir_dog > 0 else -1
            self.say("Chơi bóng chuyền với cún con đây! Bắt lấy nè cún ơi!!", 3.2, from_ai=True)
        else:
            inward = 1.0 if pet_cx < pr.cx else -1.0
            self.ball_vel = [inward * 180.0, -520.0]
            self._ball_next_hitter = "clawd"
            self._ball_kick_cooldown = 0.25
            self.say("Lên bóng! Xem tui tâng bóng nè!!", 3.0, from_ai=True)

    def set_ball_active(self, active: bool, world: WorldSnapshot) -> None:
        """Pick up the mini soccer ball from the left-edge tray onto cursor, or put it back cleanly."""
        if active and self._too_focused_to_play():
            return
        if active:
            self.bone_mode = "in_tray"
            self.bone_hovering = False
            self.ball_mode = "held"
            self.vb_court_progress = 0.0
            self.ball_combo = 0
            self.ball_store_after_catch = False
            self._ball_pending_need = None
            mx, my = world.mouse_pos
            self.ball_pos = [float(mx), float(my)]
            self.ball_vel = [0.0, 0.0]
            self.say("Ồ bóng đá kìa!! Quăng ra đây để tui tâng bóng cho xem!!", 3.2, from_ai=True)
        else:
            self.ball_mode = "in_tray"
            self.vb_court_progress = 0.0
            self.ball_store_after_catch = False
            self._ball_pending_need = None
            self.ball_combo = 0
            if self.state == "BALL_PLAY":
                self.state = "HAPPY"
                self.expression = "happy"
                self.state_timer = 2.6
                self.tilt_deg = 0.0
                self.say("Cất bóng gọn rồi! Lúc nào rảnh ra tâng tiếp nha~", 3.0, from_ai=True)

    def command_store_ball(self, world: WorldSnapshot) -> None:
        """User clicked the empty ball tray -> Clawd catches the ball on the next juggle & returns it to tray!"""
        if self.ball_mode == "in_tray":
            return
        if self.ball_mode == "held":
            self.set_ball_active(False, world)
            return
        self.ball_store_after_catch = True
        self._ball_pending_need = None
        self.state = "BALL_PLAY"
        self.say("Ok để tui bắt bóng rồi mang về khay cất gọn nha!", 3.0, from_ai=True)

    def throw_ball(self, mx: float, my: float, vx: float, vy: float, world: WorldSnapshot) -> None:
        """Toss the mini soccer ball so Clawd sprints & juggles it along the Taskbar!"""
        self.ball_mode = "active"
        self.vb_court_progress = 0.0
        self.ball_combo = 0
        self.ball_store_after_catch = False
        self._ball_pending_need = None
        self.ball_pos = [float(mx), float(my)]
        tvx = max(-520.0, min(520.0, vx * 0.42))
        tvy = max(-520.0, min(180.0, vy * 0.36 - 140.0))
        if abs(tvx) < 60.0:
            tvx = 160.0 if mx < world.primary_rect.cx else -160.0
        self.ball_vel = [tvx, tvy]
        self._ball_kick_cooldown = 0.12
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.sleeping_bed_rect = None
        self.active_water_rect = None
        self.active_dining_rect = None
        self.active_study_rect = None
        self.mortar_hovering = False
        self.y = float(world.taskbar.top - self.pet_h)
        self.vx = 0.0
        self.vy = 0.0
        self.state = "BALL_PLAY"
        self.expression = "happy"
        if self.cfg.enable_mini_cat:
            pet_cx = self.x + self.pet_w / 2.0
            dog_cx = self.cat_x + 11.0
            self._ball_next_hitter = "dog" if abs(mx - dog_cx) < abs(mx - pet_cx) else "clawd"
            self.say("Chuyền đẹp quá! Để tui với cún con chuyền bóng chuyền nha!!", 3.0, from_ai=True)
        else:
            self._ball_next_hitter = "clawd"
            self.say("Chuyền đẹp quá! Xem tui tâng bóng nè!!", 2.8, from_ai=True)

    def _step_ball_physics(self, dt: float, world: WorldSnapshot, cursor_vel: Tuple[float, float] = (0.0, 0.0)) -> None:
        if self.ball_popups:
            self.ball_popups = [p for p in self.ball_popups if p["age"] + dt < 1.15]
            for p in self.ball_popups:
                p["age"] += dt
        if self._ball_kick_cooldown > 0.0:
            self._ball_kick_cooldown = max(0.0, self._ball_kick_cooldown - dt)
        if self._ball_cursor_hit_cd > 0.0:
            self._ball_cursor_hit_cd = max(0.0, self._ball_cursor_hit_cd - dt)

        if self.ball_mode == "held":
            mx, my = world.mouse_pos
            self.ball_pos = [float(mx), float(my)]
            return
        if self.ball_mode != "active":
            return

        # Smooth bouncy soccer ball physics
        self.ball_vel[1] += self.GRAVITY * 0.62 * dt
        self.ball_pos[0] += self.ball_vel[0] * dt
        self.ball_pos[1] += self.ball_vel[1] * dt
        self.ball_angle += self.ball_vel[0] * 1.25 * dt

        pr = world.primary_rect
        rad = 11.0
        floor_y = float(world.taskbar.top - rad)

        # User's mouse can flick / juggle the ball too!
        mx, my = world.mouse_pos
        if self._ball_cursor_hit_cd <= 0.0:
            d_cur = math.hypot(self.ball_pos[0] - mx, self.ball_pos[1] - my)
            c_spd = math.hypot(cursor_vel[0], cursor_vel[1])
            if d_cur <= 26.0 and c_spd > 90.0:
                self._ball_cursor_hit_cd = 0.22
                self.ball_vel[0] = max(-540.0, min(540.0, cursor_vel[0] * 0.45 + (120.0 if self.ball_pos[0] >= mx else -120.0)))
                self.ball_vel[1] = -max(360.0, min(620.0, abs(cursor_vel[1]) * 0.35 + 380.0))
                if self.cfg.enable_mini_cat and not self.ball_store_after_catch:
                    pred_x = self._predict_ball_landing_x(world, float(world.taskbar.top - 24.0))
                    d_clawd = abs(pred_x - (self.x + self.pet_w / 2.0))
                    d_dog = abs(pred_x - (self.cat_x + 11.0))
                    self._ball_next_hitter = "dog" if d_dog < d_clawd else "clawd"
                self.ball_popups.append({"x": self.ball_pos[0], "y": self.ball_pos[1] - 14.0, "text": "CHUYỀN ĐẸP!", "age": 0.0, "big": False})

        # Side walls & ceiling
        if self.ball_pos[0] < pr.left + rad:
            self.ball_pos[0] = float(pr.left + rad)
            self.ball_vel[0] = abs(self.ball_vel[0]) * 0.80
        elif self.ball_pos[0] > pr.right - rad:
            self.ball_pos[0] = float(pr.right - rad)
            self.ball_vel[0] = -abs(self.ball_vel[0]) * 0.80
        if self.ball_pos[1] < pr.top + rad:
            self.ball_pos[1] = float(pr.top + rad)
            self.ball_vel[1] = abs(self.ball_vel[1]) * 0.72

        # Floor bounce -> resets combo if ball touches ground, and assigns closer pet to resume rally
        if self.ball_pos[1] >= floor_y:
            self.ball_pos[1] = floor_y
            if self.ball_combo > self.ball_best_combo:
                self.ball_best_combo = self.ball_combo
            self.ball_combo = 0
            if self.cfg.enable_mini_cat and not self.ball_store_after_catch:
                d_clawd = abs(self.ball_pos[0] - (self.x + self.pet_w / 2.0))
                d_dog = abs(self.ball_pos[0] - (self.cat_x + 11.0))
                self._ball_next_hitter = "dog" if d_dog < d_clawd else "clawd"
            else:
                self._ball_next_hitter = "clawd"
            if abs(self.ball_vel[1]) > 120.0:
                self.ball_vel[1] = -abs(self.ball_vel[1]) * 0.68
                self.ball_vel[0] *= 0.90
            else:
                self.ball_vel[1] = 0.0
                self.ball_vel[0] *= 0.88

    def _step_ball_play(self, dt: float, world: WorldSnapshot) -> None:
        """Classic soccer ball juggling along the Taskbar + smart catch & return to tray!"""
        if self.ball_mode == "in_tray":
            self.state = "IDLE"
            self.state_timer = 2.0
            return

        floor_y = float(world.taskbar.top - self.pet_h)
        self.y = floor_y
        pr = world.primary_rect
        bx, by = self.ball_pos

        if self.ball_mode == "held":
            dx = bx - (self.x + self.pet_w / 2.0)
            self.facing = 1 if dx >= 0 else -1
            self.tilt_deg = math.sin(self.anim_t * 10.0) * 6.0
            self.look_target = (bx, by)
            return

        if self.ball_mode == "returning_to_tray":
            tx, _ = self.ball_tray_center
            cx = self.x + self.pet_w / 2.0
            dx = tx - cx
            if abs(dx) > 6.0:
                self.facing = 1 if dx > 0 else -1
                spd = self.RUN_SPEED * 1.75
                self.x += (1.0 if dx >= 0 else -1.0) * min(abs(dx), spd * dt)
                self.tilt_deg = self.facing * 9.0
            self.x = max(float(pr.left + 6), min(float(pr.right - self.pet_w - 6), self.x))
            self.ball_pos = [self.x + (self.pet_w + 5.0 if self.facing >= 0 else -5.0), self.y + self.pet_h * 0.45]
            self.ball_angle += 180.0 * self.facing * dt
            if abs(tx - (self.x + self.pet_w / 2.0)) <= 40.0:
                pending = self._ball_pending_need
                self.ball_mode = "in_tray"
                self.ball_store_after_catch = False
                self._ball_pending_need = None
                self.ball_combo = 0
                self.tilt_deg = 0.0
                if pending == "sleep":
                    self.go_to_sleep_bed(world, duration=None, say_line=True)
                elif pending == "eat":
                    self.go_to_dining_icon(world, say_line=True)
                elif pending == "water":
                    self.go_to_water_icon(world, say_line=True)
                else:
                    self.state = "HAPPY"
                    self.expression = "happy"
                    self.state_timer = 2.6
                    self.say("Cất bóng gọn gàng vào khay rồi nha!", 3.0, from_ai=True)
            return

        # "active": 2-pet volleyball rally (Clawd <-> Puppy) or solo juggle if puppy is disabled!
        two_pet = bool(self.cfg.enable_mini_cat and not self.ball_store_after_catch)
        cx = self.x + self.pet_w / 2.0
        dog_cx = self.cat_x + 11.0

        if two_pet and self._ball_next_hitter == "dog":
            # Puppy's turn: Clawd moves to a ready receiving position ~270px away & watches the rally!
            side = 1.0 if (cx >= dog_cx if abs(cx - dog_cx) > 60.0 else (dog_cx < pr.cx)) else -1.0
            ready_x = dog_cx + side * 270.0
            if ready_x < pr.left + 70.0:
                ready_x = dog_cx + 270.0
            elif ready_x > pr.right - 70.0:
                ready_x = dog_cx - 270.0
            dx_r = ready_x - cx
            if abs(dx_r) > 16.0:
                self.facing = 1 if dx_r > 0 else -1
                spd = self.RUN_SPEED * 1.45
                self.x += (1.0 if dx_r > 0 else -1.0) * min(abs(dx_r), spd * dt)
                self.tilt_deg = self.facing * 7.0
            else:
                self.facing = 1 if bx >= cx else -1
                self.tilt_deg *= 0.82
            self.x = max(float(pr.left + 6), min(float(pr.right - self.pet_w - 6), self.x))
            self.look_target = (bx, by)
            return

        predict_x = self._predict_ball_landing_x(world, self.y + self.pet_h * 0.25)
        dx = predict_x - cx
        if abs(dx) > 10.0:
            self.facing = 1 if dx > 0 else -1
            spd = self.RUN_SPEED * 2.35
            self.x += (1.0 if dx > 0 else -1.0) * min(abs(dx), spd * dt)
            self.tilt_deg = self.facing * 11.0
        else:
            self.tilt_deg *= 0.80

        self.x = max(float(pr.left + 6), min(float(pr.right - self.pet_w - 6), self.x))
        self.look_target = (bx, by)

        pet_cx = self.x + self.pet_w / 2.0
        pet_head_y = self.y + self.pet_h * 0.25
        dist = math.hypot(bx - pet_cx, by - pet_head_y)
        if self._ball_kick_cooldown <= 0.0 and dist <= 46.0 and (self.ball_vel[1] >= -40.0 or by >= world.taskbar.top - 22.0):
            urgent = self._pick_urgent_need()
            if self.ball_store_after_catch or urgent is not None:
                self._ball_pending_need = urgent
                self.ball_mode = "returning_to_tray"
                self.ball_vel = [0.0, 0.0]
                if urgent == "sleep":
                    self.say("Bắt bóng rồi! Tui cất bóng xong đi ngủ nha~", 3.0, from_ai=True)
                elif urgent == "eat":
                    self.say("Bắt bóng rồi! Đói quá, tui cất bóng rồi đi ăn cơm nha~", 3.0, from_ai=True)
                elif urgent == "water":
                    self.say("Bắt bóng rồi! Khát quá, tui cất bóng rồi đi uống nước nha~", 3.0, from_ai=True)
                else:
                    self.say("Bắt được bóng rồi! Mang về khay cất gọn đây!", 2.6, from_ai=True)
                return

            self._ball_kick_cooldown = 0.34
            self.ball_combo += 1
            self.gain_exp(5, "ball_juggle")
            if self.ball_combo > self.ball_best_combo:
                self.ball_best_combo = self.ball_combo

            if two_pet:
                # Pass cleanly in a high volleyball arc right over to the pixel puppy!
                dir_to_dog = 1.0 if (dog_cx >= pet_cx if abs(dog_cx - pet_cx) > 45.0 else (pet_cx < pr.cx)) else -1.0
                pass_dist = random.uniform(240.0, 370.0)
                dst_x = pet_cx + dir_to_dog * pass_dist
                if 170.0 <= abs(dog_cx - pet_cx) <= 440.0:
                    dst_x = dog_cx + random.uniform(-45.0, 45.0)
                dst_x = max(float(pr.left + 72.0), min(float(pr.right - 72.0), dst_x))
                dst_y = float(world.taskbar.top - 24.0)
                ft = random.uniform(0.95, 1.15)
                new_vx, new_vy = self._compute_pass_velocity(bx, min(by, self.y - 6.0), dst_x, dst_y, ft)
                self._ball_next_hitter = "dog"
                self._dog_kick_cooldown = 0.16
            else:
                inward = 1.0 if pet_cx < pr.cx else -1.0
                new_vx = inward * random.uniform(110.0, 290.0) + random.uniform(-90.0, 90.0)
                new_vy = -random.uniform(470.0, 600.0)

            self.ball_vel = [new_vx, new_vy]
            self.ball_pos[1] = min(self.ball_pos[1], self.y - 6.0)
            self.facing = 1 if new_vx >= 0 else -1
            self.tilt_deg = -18.0 if new_vx >= 0 else 18.0
            self.stubborn = max(0.0, self.stubborn - 2.0)

            big = self.ball_combo in (5, 10, 15, 20) or self.ball_combo >= 12
            lbl = (
                f"SIÊU ĐỈNH x{self.ball_combo}!"
                if big
                else (f"CHUYỀN x{self.ball_combo}!" if two_pet else f"TÂNG x{self.ball_combo}!")
            )
            self.ball_popups.append({"x": pet_cx, "y": self.y - 12.0, "text": lbl, "age": 0.0, "big": big})
            self.trail_points.append((bx, by, 0.0))
