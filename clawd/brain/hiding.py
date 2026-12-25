"""Trốn và ló đầu sau cửa sổ, icon."""

from __future__ import annotations

import math
import random
from typing import Optional, Tuple

from clawd.system.world import Rect, ScreenObject, WorldSnapshot


class HidingMixin:
    """Trốn và ló đầu sau cửa sổ, icon."""

    # ------------------------------------------------------------------
    # STEALTH / PEEKING BEHIND WINDOWS, POPUPS, DESKTOP ICONS & BEZEL
    # ------------------------------------------------------------------
    def _valid_peek_sides(self, r: Rect, world: WorldSnapshot) -> list[str]:
        """Return sides of rect r that have enough visible room inside the screen."""
        vr = world.virtual_rect
        sides: list[str] = []
        if r.top >= vr.top + self.pet_h * 0.65:
            sides.append("top")
        if r.left >= vr.left + self.pet_w * 0.65:
            sides.append("left")
        if r.right <= vr.right - self.pet_w * 0.65:
            sides.append("right")
        return sides

    def _begin_fallback_peek(self, world: WorldSnapshot, duration: float = 9.0) -> None:
        """When windows are maximized, smoothly sink behind Taskbar or peek from screen bezel."""
        pr = world.primary_rect
        # If Clawd is already near the taskbar, smoothly sink right where it is!
        near_taskbar = abs((self.y + self.pet_h) - world.taskbar.top) < 40
        choice = "taskbar" if (near_taskbar and random.random() < 0.7) else random.choice(["taskbar", "bezel_left", "bezel_right"])

        self.attached_obj_id = None
        self.attached_last_rect = None
        self.peek_sub_timer = 0.0
        self.state = "PEEK"
        self.state_timer = max(5.0, duration)
        self.tilt_deg = 0.0

        if choice == "taskbar":
            self.peek_side = "taskbar"
            self.occlusion_rect = world.taskbar
            if not near_taskbar:
                # Smoothly fly/parachute to taskbar top first, then sink down
                dummy = ScreenObject(id="taskbar_dummy", kind="taskbar", rect=world.taskbar)
                dest_x = pr.left + random.uniform(0.15, 0.82) * max(1, pr.width - self.pet_w)
                self._hop_peek_side = "taskbar"
                self._jump_to_ledge(
                    dummy,
                    world,
                    duration=duration,
                    on_arrive="peek_taskbar",
                    dest_override=(dest_x, float(world.taskbar.top - self.pet_h)),
                )
                return
            self._peek_anchor_x = max(pr.left + 16.0, min(pr.right - self.pet_w - 16.0, self.x))
            self._peek_anchor_y = float(world.taskbar.top - self.pet_h)
            self.x = self._peek_anchor_x
            self.peek_phase = "enter_hide"
        elif choice == "bezel_left":
            self.peek_side = "bezel_left"
            self.occlusion_rect = None
            self._peek_anchor_x = float(pr.left - self.pet_w)
            self._peek_anchor_y = max(pr.top + 80.0, min(pr.bottom - 140.0, self.y))
            self.x = self._peek_anchor_x
            self.y = self._peek_anchor_y
            self.peek_phase = "enter_hide"
        else:
            self.peek_side = "bezel_right"
            self.occlusion_rect = None
            self._peek_anchor_x = float(pr.right)
            self._peek_anchor_y = max(pr.top + 80.0, min(pr.bottom - 140.0, self.y))
            self.x = self._peek_anchor_x
            self.y = self._peek_anchor_y
            self.peek_phase = "enter_hide"

    def _begin_peek(
        self,
        obj: ScreenObject,
        world: WorldSnapshot,
        side: str = "auto",
        duration: float = 9.0,
        already_at_edge: bool = False,
    ) -> None:
        # Never clip-hide behind transparent in-app UI buttons/rows (looks sliced in mid-air!)
        if obj.kind == "ui_element":
            self._begin_fallback_peek(world, duration=duration)
            return
        r = obj.rect
        valid = self._valid_peek_sides(r, world)
        if not valid:
            self._begin_fallback_peek(world, duration=duration)
            return

        # If Clawd is already standing on top of this object, prefer sinking straight down from "top"!
        on_this_top = (
            self.attached_obj_id == obj.id
            and abs((self.y + self.pet_h) - r.top) < 25
            and "top" in valid
        )
        if on_this_top and side == "auto":
            side = "top"
        elif side == "auto" or side not in valid:
            side = "top" if ("top" in valid and random.random() < 0.55) else random.choice(valid)

        # Compute natural starting edge position (outside the object) before sliding in
        if side == "top":
            edge_x = (
                max(r.left + 4.0, min(r.right - self.pet_w - 4.0, self.x))
                if on_this_top
                else r.left + random.uniform(0.15, 0.78) * max(1.0, r.width - self.pet_w)
            )
            edge_y = float(r.top - self.pet_h)
        elif side == "left":
            edge_x = float(r.left - self.pet_w)
            edge_y = r.top + random.uniform(0.18, 0.70) * max(1.0, r.height - self.pet_h)
        else:  # right
            edge_x = float(r.right)
            edge_y = r.top + random.uniform(0.18, 0.70) * max(1.0, r.height - self.pet_h)

        # If Clawd is far from the object, travel there smoothly first (rocket/run_jump/parachute)!
        if not already_at_edge and not on_this_top and math.hypot(edge_x - self.x, edge_y - self.y) > 85:
            self._hop_peek_side = side
            self._jump_to_ledge(
                obj,
                world,
                duration=duration,
                on_arrive="peek",
                dest_override=(edge_x, edge_y),
            )
            return

        # Smoothly start sinking/sliding into hiding from current edge position!
        self.attached_obj_id = obj.id
        self.attached_last_rect = r
        self.occlusion_rect = r
        self.peek_side = side
        self.peek_phase = "enter_hide"
        self.peek_sub_timer = 0.0
        self._peek_anchor_x = edge_x
        self._peek_anchor_y = edge_y
        self.state = "PEEK"
        self.state_timer = max(5.0, duration)
        self.tilt_deg = 0.0

    def _peek_hidden_pos(self, r: Rect, side: str) -> Tuple[float, float]:
        if side == "top":
            return (self._peek_anchor_x, float(r.top + 4))
        elif side == "left":
            return (float(r.left + 4), self._peek_anchor_y)
        else:  # right
            return (float(r.right - self.pet_w - 4), self._peek_anchor_y)

    def _peek_exposed_pos(self, r: Rect, side: str, world: WorldSnapshot) -> Tuple[float, float]:
        # Expose ~52% of Clawd (top of head + both black eyes) while lower/back half stays masked behind r
        pr = world.primary_rect
        if side == "taskbar":
            return (self._peek_anchor_x, float(world.taskbar.top - self.pet_h * 0.54))
        elif side == "bezel_left":
            return (float(pr.left - self.pet_w * 0.44), self._peek_anchor_y)
        elif side == "bezel_right":
            return (float(pr.right - self.pet_w * 0.56), self._peek_anchor_y)
        elif side == "top":
            return (self._peek_anchor_x, float(r.top - self.pet_h * 0.54))
        elif side == "left":
            return (float(r.left - self.pet_w * 0.52), self._peek_anchor_y)
        else:  # right
            return (float(r.right - self.pet_w * 0.48), self._peek_anchor_y)

    def _peek_emerged_pos(self, r: Rect, side: str, world: WorldSnapshot) -> Tuple[float, float]:
        pr = world.primary_rect
        if side == "taskbar":
            return (self._peek_anchor_x, float(world.taskbar.top - self.pet_h))
        elif side == "bezel_left":
            return (float(pr.left + 12.0), self._peek_anchor_y)
        elif side == "bezel_right":
            return (float(pr.right - self.pet_w - 12.0), self._peek_anchor_y)
        elif side == "top":
            return (self._peek_anchor_x, float(r.top - self.pet_h))
        elif side == "left":
            return (float(r.left - self.pet_w - 4.0), self._peek_anchor_y)
        else:  # right
            return (float(r.right + 4.0), self._peek_anchor_y)

    def _trigger_shy_dodge(self) -> None:
        self.peek_phase = "ducking"
        self.peek_sub_timer = 0.85

    def _step_peek(self, dt: float, world: WorldSnapshot, dist_to_mouse: float) -> None:
        is_fallback = self.peek_side in ("taskbar", "bezel_left", "bezel_right")
        obj: Optional[ScreenObject] = None
        if not is_fallback:
            obj = (
                self.visual_ledge_obj
                if self.attached_obj_id == "visual_ledge"
                else (world.find_by_id(self.attached_obj_id) if self.attached_obj_id else None)
            )
            if obj is None:
                self.occlusion_rect = None
                self.attached_obj_id = None
                self.state = "FALL"
                return
            r = obj.rect
            self.occlusion_rect = r
            # Keep anchor aligned if the user drags the window/icon while Clawd is hiding
            self._peek_anchor_x = max(r.left + 2.0, min(r.right - self.pet_w - 2.0, self._peek_anchor_x))
            self._peek_anchor_y = max(r.top + 2.0, min(r.bottom - self.pet_h - 2.0, self._peek_anchor_y))
        else:
            r = world.taskbar if self.peek_side == "taskbar" else world.primary_rect
            self.occlusion_rect = world.taskbar if self.peek_side == "taskbar" else None

        self.state_timer -= dt

        if self.peek_phase == "enter_hide":
            # Smoothly sink/slide behind the edge (slow, natural easing — never snaps!)
            tx, ty = self._peek_exposed_pos(r, self.peek_side, world)
            speed = 4.2  # Gentle slide-down speed so user clearly sees Clawd sinking behind icon/window
            self.x += (tx - self.x) * min(1.0, dt * speed)
            self.y += (ty - self.y) * min(1.0, dt * speed)
            target_tilt = -13.0 if self.peek_side in ("left", "bezel_right") else (13.0 if self.peek_side in ("right", "bezel_left") else 0.0)
            self.tilt_deg += (target_tilt - self.tilt_deg) * min(1.0, dt * 6.0)
            if math.hypot(tx - self.x, ty - self.y) < 1.2:
                self.x, self.y = tx, ty
                self.peek_phase = "peeking"

        elif self.peek_phase == "peeking":
            # Subtle breathing/bobbing while peeking out so Clawd feels alive!
            tx, ty = self._peek_exposed_pos(r, self.peek_side, world)
            bob = math.sin(self.anim_t * 2.6) * 2.0
            if self.peek_side in ("top", "taskbar"):
                self.x += (tx - self.x) * min(1.0, dt * 6.0)
                self.y = ty + bob
            else:
                self.x = tx + bob * (1.0 if self.peek_side in ("right", "bezel_left") else -1.0)
                self.y += (ty - self.y) * min(1.0, dt * 6.0)

            # Shy dodge if user brings mouse very close!
            if dist_to_mouse < 68:
                self._trigger_shy_dodge()
                return
            if self.state_timer <= 0:
                self.peek_phase = "emerge"

        elif self.peek_phase == "ducking":
            # Smoothly pull 100% behind the object/bezel
            pr = world.primary_rect
            if self.peek_side == "taskbar":
                self.y += (float(world.taskbar.top + 6) - self.y) * min(1.0, dt * 7.5)
            elif self.peek_side == "bezel_left":
                self.x += (float(pr.left - self.pet_w - 4) - self.x) * min(1.0, dt * 7.5)
            elif self.peek_side == "bezel_right":
                self.x += (float(pr.right + 4) - self.x) * min(1.0, dt * 7.5)
            elif self.peek_side == "top":
                self.y += (float(r.top + 6) - self.y) * min(1.0, dt * 7.5)
            elif self.peek_side == "left":
                self.x += (float(r.left + 6) - self.x) * min(1.0, dt * 7.5)
            else:
                self.x += (float(r.right - self.pet_w - 6) - self.x) * min(1.0, dt * 7.5)
            self.peek_sub_timer -= dt
            if self.peek_sub_timer <= 0:
                if is_fallback:
                    self._begin_fallback_peek(world, duration=max(self.state_timer, 5.0))
                else:
                    valid = self._valid_peek_sides(r, world)
                    other_sides = [s for s in valid if s != self.peek_side]
                    if other_sides:
                        self.peek_side = random.choice(other_sides)
                        if self.peek_side == "top":
                            self._peek_anchor_x = r.left + random.uniform(0.18, 0.78) * max(1.0, r.width - self.pet_w)
                        else:
                            self._peek_anchor_y = r.top + random.uniform(0.18, 0.72) * max(1.0, r.height - self.pet_h)
                        self.x, self.y = self._peek_hidden_pos(r, self.peek_side)
                        self.peek_phase = "enter_hide"
                        self.state_timer = max(self.state_timer, 4.5)
                    else:
                        self.peek_phase = "emerge"

        elif self.peek_phase == "emerge":
            # Slowly rise/slide back out from behind the object (keeping occlusion mask until fully emerged!)
            ex, ey = self._peek_emerged_pos(r, self.peek_side, world)
            self.x += (ex - self.x) * min(1.0, dt * 4.5)
            self.y += (ey - self.y) * min(1.0, dt * 4.5)
            self.tilt_deg *= 0.85

            if math.hypot(ex - self.x, ey - self.y) < 1.8:
                self.x, self.y = ex, ey
                self.occlusion_rect = None
                self.tilt_deg = 0.0
                if self.peek_side in ("bezel_left", "bezel_right", "left", "right"):
                    # Emerged from a side edge -> gently fall/parachute down or walk
                    self.attached_obj_id = None
                    self.state = "FALL"
                    self.vy = -40.0
                elif is_fallback:
                    self.state = "WALK"
                    self.facing = random.choice([-1, 1])
                    self.state_timer = random.uniform(3.0, 5.5)
                else:
                    self.state = "SIT"
                    self.state_timer = random.uniform(2.5, 5.0)
