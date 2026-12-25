"""Cún con đi cùng Clawd (trong code gọi là mini cat)."""

from __future__ import annotations

import math
import random

from clawd.system.world import WorldSnapshot


class PuppyMixin:
    """Cún con đi cùng Clawd (trong code gọi là mini cat)."""

    def _step_mini_cat(self, dt: float, world: WorldSnapshot) -> None:
        """Cute tiny pixel puppy trotting with Clawd, playing 2-pet volleyball, vibing to music, or sleeping in its bed!"""
        pr = world.primary_rect
        floor_y = float(world.taskbar.top - 15.0)
        if self._dog_kick_cooldown > 0.0:
            self._dog_kick_cooldown = max(0.0, self._dog_kick_cooldown - dt)

        is_bedtime = (
            self.state == "SLEEP"
            or (self.state == "HOP" and self._hop_on_arrive in ("sleep_at_bed", "sleep_step"))
        )

        if is_bedtime:
            self.cat_vy = 0.0
            # Trot smoothly along Taskbar to the cozy far-right bed, then hop onto the pink cushion & sleep!
            bed_x = float(pr.right - 38.0)
            dx = bed_x - self.cat_x
            if abs(dx) > 6.0:
                self.cat_y = floor_y
                self.cat_facing = 1 if dx > 0 else -1
                spd = min(195.0, max(75.0, abs(dx) * 2.2))
                self.cat_x += (1.0 if dx > 0 else -1.0) * min(abs(dx), spd * dt)
                self.cat_state = "WALK"
            else:
                self.cat_x = bed_x
                puppy_px = max(1.8, self.pet_w / 14.0 * 0.68)
                self.cat_y = float(world.taskbar.top) - 19.0 - 3.7 * puppy_px  # Belly rests on the cushion, clear of the wooden rim
                self.cat_facing = -1
                self.cat_state = "SLEEP"
            return

        # 2-Pet Volleyball Rally! Puppy sprints under passes, jumps to bump the ball back to Clawd!
        if self.ball_mode == "active" and not self.ball_store_after_catch:
            # Apply snappy mini-jump physics for the puppy
            if self.cat_y < floor_y or self.cat_vy < 0.0:
                self.cat_vy += 920.0 * dt
                self.cat_y += self.cat_vy * dt
                if self.cat_y >= floor_y:
                    self.cat_y = floor_y
                    self.cat_vy = 0.0
            else:
                self.cat_y = floor_y

            bx, by = self.ball_pos
            pet_cx = self.x + self.pet_w / 2.0
            dog_cx = self.cat_x + 11.0
            dog_head_y = self.cat_y + 4.0

            if self._ball_next_hitter == "dog":
                pred_x = self._predict_ball_landing_x(world, float(world.taskbar.top - 24.0))
                target_x = max(float(pr.left + 20.0), min(float(pr.right - 46.0), pred_x - 11.0))
                dx = target_x - self.cat_x
                if abs(dx) > 6.0:
                    self.cat_facing = 1 if dx > 0 else -1
                    spd = 365.0
                    self.cat_x += (1.0 if dx > 0 else -1.0) * min(abs(dx), spd * dt)
                    self.cat_state = "JUMP" if self.cat_y < floor_y - 1.5 else "WALK"
                else:
                    self.cat_facing = 1 if pet_cx >= dog_cx else -1
                    self.cat_state = "JUMP" if self.cat_y < floor_y - 1.5 else "PLAY"

                dist = math.hypot(bx - (self.cat_x + 11.0), by - dog_head_y)
                if (
                    self._dog_kick_cooldown <= 0.0
                    and dist <= 44.0
                    and (self.ball_vel[1] >= -45.0 or by >= world.taskbar.top - 24.0)
                ):
                    self._dog_kick_cooldown = 0.36
                    self._ball_kick_cooldown = 0.16
                    self.cat_vy = -205.0
                    self.cat_state = "JUMP"
                    self.ball_combo += 1
                    self.gain_exp(5, "ball_juggle")
                    if self.ball_combo > self.ball_best_combo:
                        self.ball_best_combo = self.ball_combo

                    # Aim a crisp high volleyball pass right back to Clawd!
                    dir_to_clawd = 1.0 if pet_cx >= dog_cx else -1.0
                    pass_dist = random.uniform(230.0, 360.0)
                    dst_x = dog_cx + dir_to_clawd * pass_dist
                    # Blend toward Clawd's current side if Clawd is already nicely spaced
                    if 170.0 <= abs(pet_cx - dog_cx) <= 440.0:
                        dst_x = pet_cx + random.uniform(-45.0, 45.0)
                    dst_x = max(float(pr.left + 72.0), min(float(pr.right - 72.0), dst_x))
                    dst_y = float(world.taskbar.top - self.pet_h * 0.72)
                    ft = random.uniform(0.95, 1.15)
                    vx, vy = self._compute_pass_velocity(bx, min(by, self.cat_y - 4.0), dst_x, dst_y, ft)
                    self.ball_vel = [vx, vy]
                    self.ball_pos[1] = min(self.ball_pos[1], self.cat_y - 4.0)
                    self._ball_next_hitter = "clawd"
                    self.cat_facing = 1 if vx >= 0 else -1

                    big = self.ball_combo in (5, 10, 15, 20) or self.ball_combo >= 12
                    lbl = f"SIÊU ĐỈNH x{self.ball_combo}!" if big else f"GÂU CHUYỀN x{self.ball_combo}!"
                    self.ball_popups.append({"x": dog_cx, "y": self.cat_y - 14.0, "text": lbl, "age": 0.0, "big": big})
                    self.trail_points.append((bx, by, 0.0))
            else:
                # Clawd's turn: puppy moves to a comfortable receiving spot ~270px away & watches eagerly!
                side = 1.0 if (dog_cx >= pet_cx if abs(dog_cx - pet_cx) > 60.0 else (pet_cx < pr.cx)) else -1.0
                ready_x = pet_cx + side * 270.0
                if ready_x < pr.left + 70.0:
                    ready_x = pet_cx + 270.0
                elif ready_x > pr.right - 70.0:
                    ready_x = pet_cx - 270.0
                ready_x = max(float(pr.left + 24.0), min(float(pr.right - 52.0), ready_x - 11.0))
                dx = ready_x - self.cat_x
                if abs(dx) > 12.0:
                    self.cat_facing = 1 if dx > 0 else -1
                    spd = min(260.0, max(95.0, abs(dx) * 2.4))
                    self.cat_x += (1.0 if dx > 0 else -1.0) * min(abs(dx), spd * dt)
                    self.cat_state = "JUMP" if self.cat_y < floor_y - 1.5 else "WALK"
                else:
                    self.cat_facing = 1 if bx >= dog_cx else -1
                    self.cat_state = "JUMP" if self.cat_y < floor_y - 1.5 else "PLAY"
            return

        self.cat_vy = 0.0
        self.cat_y = floor_y
        target_x = self.x + (-34.0 if self.facing >= 0 else self.pet_w + 18.0)
        target_x = max(float(pr.left + 8), min(float(pr.right - 52), target_x))
        dx = target_x - self.cat_x
        if abs(dx) > 10.0:
            self.cat_facing = 1 if dx > 0 else -1
            spd = min(195.0, max(65.0, abs(dx) * 2.2))
            self.cat_x += (1.0 if dx > 0 else -1.0) * min(abs(dx), spd * dt)
            self.cat_state = "WALK"
        else:
            self.cat_facing = self.facing
            self.cat_state = "MUSIC" if self.state == "MUSIC_DANCE" else "SIT"
