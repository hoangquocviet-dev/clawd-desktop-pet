"""Trò ném xương."""

from __future__ import annotations

import math
import random
from typing import Optional

from clawd.system.world import WorldSnapshot


class BoneMixin:
    """Trò ném xương."""

    @property
    def bone_active(self) -> bool:
        return self.bone_mode != "in_tray"

    def _too_focused_to_play(self) -> bool:
        if not self.cfg.focus_mode:
            return False
        self.say("Đang ở Chế độ Tập trung, bạn tắt đi rồi mình chơi nha!", 3.5, from_ai=True)
        return True

    def _put_toys_away(self) -> None:
        """Drop the bone or ball game when Clawd sits in the corner, so nothing floats over a full-screen app."""
        if self.bone_mode == "in_tray" and self.ball_mode == "in_tray":
            return
        self.bone_mode = "in_tray"
        self.bone_store_after_fetch = False
        self._bone_pending_need = None
        self.bone_hovering = False
        self.ball_mode = "in_tray"
        self.ball_store_after_catch = False
        self._ball_pending_need = None
        self.ball_combo = 0
        self.vb_court_progress = 0.0

    def _step_unattended_toy(self, dt: float, world: WorldSnapshot) -> None:
        """Go back to a ball or bone left in play after a short interruption, or return it to its tray."""
        if self.ball_mode in ("active", "returning_to_tray"):
            play_state = "BALL_PLAY"
        elif self.bone_mode in ("thrown", "carried_to_mouse", "returning_to_tray"):
            play_state = "CHASE_BONE"
        else:
            return
        if self.state in (play_state, "DRAGGED", "THROWN", "FALL"):
            return
        if self.state in ("DIZZY", "SQUISH") and self.state_timer > dt:
            return
        on_floor = self.attached_obj_id is None and self.y + self.pet_h >= world.taskbar.top - 10.0
        if on_floor and self.state in ("IDLE", "SIT", "WALK", "HAPPY", "DIZZY", "SQUISH"):
            self.state = play_state
            self.expression = "happy"
            self.occlusion_rect = None
            self.vx = 0.0
            self.vy = 0.0
            return
        self._put_toys_away()

    def set_bone_lure(self, active: bool, world: WorldSnapshot) -> None:
        """Take out or put away the dog bone from the left-edge tray to summon Clawd immediately!"""
        if active and self._too_focused_to_play():
            return
        if active:
            self.bone_mode = "held"
            self.bone_store_after_fetch = False
            self._bone_pending_need = None
            mx, my = world.mouse_pos
            self.bone_pos = [float(mx + 16), float(my + 12)]
            self.bone_vel = [0.0, 0.0]
            self.occlusion_rect = None
            self.attached_obj_id = None
            self.attached_last_rect = None
            self.sleeping_bed_rect = None
            self.bed_tuck_progress = 0.0
            self.active_water_rect = None
            self.active_dining_rect = None
            self._typing_focus_timer = 0.0
            self.mortar_hovering = False
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "CHASE_BONE"
            self.expression = "happy"
            self._bone_bark_cooldown = 1.8
            self.say(
                random.choice([
                    "Hít hà... mùi xương thơm quá! Click quăng ra cho tui nhặt đi!!",
                    "Á có xương kìa!! Ném đi tui chạy đi nhặt cho!!",
                    "Thấy xương là tui phóng ra ngay!",
                ]),
                3.5,
            )
        else:
            self.bone_mode = "in_tray"
            self.bone_store_after_fetch = False
            self._bone_pending_need = None
            was_air = self.bone_hovering or (self.y + self.pet_h < world.taskbar.top - 10.0)
            self.bone_hovering = False
            if self.state == "CHASE_BONE":
                if was_air:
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
                    self.state_timer = 2.6
                self.say(
                    random.choice([
                        "Ơ cất xương mất tiêu rồi~ Lát cho tui gặm nha!",
                        "Cất xương kỹ ghê, lúc nào cần cứ lấy ra gọi tui nha!",
                    ]),
                    3.2,
                )

    def throw_bone(self, mx: float, my: float, vx: float, vy: float, world: WorldSnapshot) -> None:
        """Toss the dog bone across the Desktop so Clawd races off to fetch it!"""
        self.bone_mode = "thrown"
        self.bone_store_after_fetch = False
        self.bone_pos = [float(mx), float(my)]
        # If cursor is moving slowly when clicked, give a lively arc toss toward center/right!
        if math.hypot(vx, vy) < 180.0:
            dir_x = 1.0 if mx < world.primary_rect.cx else -1.0
            vx = dir_x * random.uniform(420.0, 680.0)
            vy = -random.uniform(320.0, 520.0)
        else:
            vx = max(-1100.0, min(1100.0, vx * 0.9))
            vy = max(-850.0, min(500.0, vy * 0.75 - 180.0))
        self.bone_vel = [float(vx), float(vy)]
        self.bone_angle = 0.0
        self.occlusion_rect = None
        self.attached_obj_id = None
        self.state = "CHASE_BONE"
        self.expression = "happy"
        self.say(
            random.choice([
                "Vèooo! Để tui chạy đi nhặt xương về cho bạn!",
                "Á quăng xa thế, tui phóng đi lượm liền!!",
                "Đợi xíu tui nhặt về liền nha!!",
            ]),
            2.8,
        )

    def command_store_bone(self, world: WorldSnapshot) -> None:
        """User clicked the empty bone tray:
        - If bone is still in user's hand -> store immediately.
        - If bone is thrown on screen or carried by Clawd -> send Clawd to pick it up & put it back in the tray!"""
        if self.bone_mode == "in_tray":
            return
        if self.bone_mode == "held":
            self.set_bone_lure(False, world)
            return
        self.bone_store_after_fetch = True
        self._bone_pending_need = None
        if self.bone_mode == "carried_to_mouse":
            self.bone_mode = "returning_to_tray"
        self.state = "CHASE_BONE"
        self.say("Ok để tui đi nhặt xương mang về khay cất gọn nha!", 3.0)

    def _step_bone_physics(self, dt: float, world: WorldSnapshot) -> None:
        """Simulate gravity, wall bounces & taskbar sliding for the thrown dog bone."""
        if self.bone_mode != "thrown":
            return
        self.bone_vel[1] += self.GRAVITY * 0.85 * dt
        self.bone_pos[0] += self.bone_vel[0] * dt
        self.bone_pos[1] += self.bone_vel[1] * dt
        speed = math.hypot(self.bone_vel[0], self.bone_vel[1])
        if speed > 25.0:
            self.bone_angle += (520.0 if self.bone_vel[0] >= 0 else -520.0) * dt

        pr = world.primary_rect
        floor_y = float(world.taskbar.top - 10)
        if self.bone_pos[0] < pr.left + 16:
            self.bone_pos[0] = float(pr.left + 16)
            self.bone_vel[0] = abs(self.bone_vel[0]) * 0.62
        elif self.bone_pos[0] > pr.right - 16:
            self.bone_pos[0] = float(pr.right - 16)
            self.bone_vel[0] = -abs(self.bone_vel[0]) * 0.62
        if self.bone_pos[1] < pr.top + 16:
            self.bone_pos[1] = float(pr.top + 16)
            self.bone_vel[1] = abs(self.bone_vel[1]) * 0.55
        elif self.bone_pos[1] >= floor_y:
            self.bone_pos[1] = floor_y
            if abs(self.bone_vel[1]) > 140.0:
                self.bone_vel[1] = -abs(self.bone_vel[1]) * 0.45
                self.bone_vel[0] *= 0.72
            else:
                self.bone_vel[1] = 0.0
                self.bone_vel[0] *= 0.84
                if abs(self.bone_vel[0]) < 12.0:
                    self.bone_vel[0] = 0.0

    def _pick_urgent_need(self) -> Optional[str]:
        """What Clawd must stop playing for, or None."""
        if self.thirst < 32.0:
            return "water"
        if self.hunger < 32.0:
            return "eat"
        if self.energy < 28.0:
            return "sleep"
        return None

    def _move_toward_bone_target(self, tx: float, ty: float, dt: float, world: WorldSnapshot, speed_mult: float = 1.0) -> float:
        floor_y = float(world.taskbar.top - self.pet_h)
        target_x = tx - self.pet_w / 2.0
        target_y = max(float(world.primary_rect.top + 8), min(floor_y, ty - self.pet_h / 2.0))
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.hypot(dx, dy)
        if abs(dx) > 4.0:
            self.facing = 1 if dx > 0 else -1
        need_fly = (target_y < floor_y - 16.0) or (self.y < floor_y - 10.0)
        self.bone_hovering = need_fly

        if dist > 6.0:
            if need_fly:
                max_spd = 195.0 * speed_mult
                if dist > 140.0:
                    # Taking off / cruising: gradually accelerate up to cruise speed!
                    self._bone_fly_speed = min(max_spd, self._bone_fly_speed + 230.0 * dt)
                else:
                    # Approaching target: smoothly decelerate toward gentle stop!
                    desired_spd = max(36.0, (dist / 140.0) * max_spd)
                    if self._bone_fly_speed > desired_spd:
                        self._bone_fly_speed = max(desired_spd, self._bone_fly_speed - 320.0 * dt)
                    else:
                        self._bone_fly_speed = min(desired_spd, self._bone_fly_speed + 180.0 * dt)
                step = min(dist, max(32.0, self._bone_fly_speed) * dt)
                self.x += (dx / dist) * step
                self.y += (dy / dist) * step
                self.tilt_deg = max(-26.0, min(26.0, (dx / dist) * 22.0 * min(1.0, self._bone_fly_speed / max(1.0, max_spd))))
                self.travel_style = "rocket"
                self._emit_trail(dt, interval=0.065)
            else:
                self._bone_fly_speed = 0.0
                self.y = floor_y
                spd = self.RUN_SPEED * 1.32 * speed_mult
                step = min(abs(dx), spd * dt)
                self.x += (1.0 if dx >= 0 else -1.0) * step
                self.tilt_deg = self.facing * 8.0
                self.travel_style = "none"
        else:
            self._bone_fly_speed = 0.0

        vr = world.virtual_rect
        self.x = max(float(vr.left + 4), min(float(vr.right - self.pet_w - 4), self.x))
        return dist

    def _step_chase_bone(self, dt: float, world: WorldSnapshot) -> None:
        """Full dog-bone fetch loop:
        - held: chase the bone on user's cursor
        - thrown: race after the tossed bone, pick it up in mouth!
        - carried_to_mouse: carry bone back to user's cursor (or to tray if tired/hungry/thirsty!)
        - returning_to_tray: carry bone back to left-edge tray, store it cleanly, then tend to needs!"""
        if self.bone_mode == "in_tray":
            self.bone_hovering = False
            if self._is_off_the_ground(world):
                self._start_parachute()
                return
            self.state = "IDLE"
            self.state_timer = 2.0
            return

        self._step_bone_physics(dt, world)
        mx, my = world.mouse_pos

        if self.bone_mode == "held":
            self.bone_pos = [float(mx + 16), float(my + 12)]
            dist = self._move_toward_bone_target(mx + 16.0, my + 12.0, dt, world, speed_mult=0.95)
            if dist <= 46.0:
                urgent = self._pick_urgent_need()
                if urgent is not None and not self.mortar_rage_active:
                    self._bone_pending_need = urgent
                    self.bone_mode = "returning_to_tray"
                    self.say(
                        {
                            "water": "Khát quá, tui cất xương rồi đi uống nước nha~",
                            "eat": "Đói quá, tui cất xương rồi đi ăn cơm nha~",
                            "sleep": "Buồn ngủ quá, tui cất xương rồi đi ngủ nha~",
                        }[urgent],
                        3.2,
                        from_ai=True,
                    )
                    return
                self.tilt_deg = math.sin(self.anim_t * 14.0) * 10.0
                if self.mortar_rage_active:
                    self.stubborn = max(68.0, self.stubborn - 2.0 * dt)
                else:
                    self.stubborn = max(0.0, self.stubborn - 6.0 * dt)
                self._bone_bark_cooldown -= dt
                if self._bone_bark_cooldown <= 0 and self.speech_timer <= 0.2:
                    self._bone_bark_cooldown = 4.2
                    self.say(
                        random.choice([
                            "Quăng xương ra cho tui đi nhặt đi mà~",
                            "Thơm quá trời ơi! Click Desktop ném đi bạn!",
                            "Hehe đuổi kịp cục xương rồi nè!",
                        ]),
                        2.6,
                    )
            return

        if self.bone_mode == "thrown":
            dist = self._move_toward_bone_target(self.bone_pos[0], self.bone_pos[1], dt, world, speed_mult=1.18)
            if dist <= 36.0:
                # Caught the bone in mouth!
                if self.mortar_rage_active:
                    self.stubborn = max(68.0, self.stubborn - 3.0)
                else:
                    self.stubborn = max(0.0, self.stubborn - 5.0)
                urgent = self._pick_urgent_need()
                if self.bone_store_after_fetch or urgent is not None or self.mortar_rage_active:
                    self._bone_pending_need = None if self.mortar_rage_active else urgent
                    self.bone_mode = "returning_to_tray"
                    if self.mortar_rage_active:
                        self.say("Nhặt được rồi! Tui cất xương vô khay rồi quay lại bắn bạn tiếp đây!!", 3.2)
                    elif urgent == "sleep":
                        self.say("Nhặt được rồi! Để tui cất xương vô khay rồi đi ngủ nha~", 3.2)
                    elif urgent == "eat":
                        self.say("Nhặt được rồi! Tui cất xương rồi qua bàn ăn cơm nha~", 3.2)
                    elif urgent == "water":
                        self.say("Nhặt được rồi! Khát quá, tui cất xương rồi đi uống nước nha~", 3.2)
                    else:
                        self.say("Nhặt được rồi! Mang về khay cất gọn đây!", 2.8)
                else:
                    self.bone_mode = "carried_to_mouse"
                    self.say(
                        random.choice([
                            "Bắt được rồi!! Mang về cho bạn nè!",
                            "Tui nhặt được xương rồi, chạy về chỗ bạn đây!",
                        ]),
                        2.6,
                    )
            return

        if self.bone_mode == "carried_to_mouse":
            # Bone stays tucked in Clawd's mouth!
            self.bone_pos = [self.x + (self.pet_w + 4.0 if self.facing >= 0 else -4.0), self.y + self.pet_h * 0.48]
            self.bone_angle = 12.0 * self.facing
            if self.bone_store_after_fetch:
                self.bone_mode = "returning_to_tray"
                return
            dist = self._move_toward_bone_target(float(mx), float(my), dt, world, speed_mult=1.08)
            if dist <= 44.0:
                self.bone_mode = "held"
                self.say(
                    random.choice([
                        "Nè xương của bạn đây! Ném tiếp đi~",
                        "Trả xương tận tay rồi nha, quăng nữa đi!",
                    ]),
                    2.8,
                )
            return

        if self.bone_mode == "returning_to_tray":
            self.bone_pos = [self.x + (self.pet_w + 4.0 if self.facing >= 0 else -4.0), self.y + self.pet_h * 0.48]
            self.bone_angle = 12.0 * self.facing
            tx, ty = self.bone_tray_center
            dist = self._move_toward_bone_target(tx, ty, dt, world, speed_mult=1.05)
            if dist <= 40.0:
                pending = self._bone_pending_need
                self.bone_mode = "in_tray"
                self.bone_store_after_fetch = False
                self._bone_pending_need = None
                self.bone_hovering = False
                self.travel_style = "none"
                self.tilt_deg = 0.0
                if self.mortar_rage_active and pending is None:
                    self.state = "MORTAR"
                    self.expression = "angry"
                    self.state_timer = 12.0
                    self._mortar_fire_cooldown = 0.45
                    self.say("Cất xương xong rồi! Chuẩn bị ăn tên lửa tầm nhiệt tiếp nè!!", 3.0)
                elif pending == "sleep":
                    self.go_to_sleep_bed(world, duration=None, say_line=True)
                elif pending == "eat":
                    self.go_to_dining_icon(world, say_line=True)
                elif pending == "water":
                    self.go_to_water_icon(world, say_line=True)
                else:
                    self.state = "HAPPY"
                    self.expression = "happy"
                    self.state_timer = 2.6
                    self.say("Cất xương gọn gàng vào khay rồi nha!", 3.0)
