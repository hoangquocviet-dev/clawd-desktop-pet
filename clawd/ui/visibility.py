"""Vật nào đang bị cửa sổ che, vật nào đang hiện."""

from __future__ import annotations

from typing import Optional

from clawd.system.world import Rect


class VisibilityMixin:
    """Vật nào đang bị cửa sổ che, vật nào đang hiện."""

    def _is_desktop_clear(self) -> bool:
        """True when Desktop is clearly visible (not covered by a foreground app or fullscreen app)."""
        return (not self.world.is_fullscreen_app) and (self.world.foreground_window is None)

    def _hud_world_rect(self) -> Rect:
        vr = self.world.virtual_rect
        hr = self.renderer.get_status_hud_rect(
            self.world.primary_rect,
            (vr.left, vr.top),
            custom_pos=(self.cfg.hud_x, self.cfg.hud_y),
            has_timer=bool(self.brain.reminders),
        )
        return Rect(vr.left + hr.left(), vr.top + hr.top(), vr.left + hr.right(), vr.top + hr.bottom())

    def _bone_tray_world_rect(self) -> Rect:
        vr = self.world.virtual_rect
        br = self.renderer.get_bone_tray_rect(
            self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
        )
        return Rect(vr.left + br.left(), vr.top + br.top(), vr.left + br.right(), vr.top + br.bottom())

    def _ball_tray_world_rect(self) -> Rect:
        vr = self.world.virtual_rect
        br = self.renderer.get_ball_tray_rect(
            self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
        )
        return Rect(vr.left + br.left(), vr.top + br.top(), vr.left + br.right(), vr.top + br.bottom())

    def _is_bone_tray_visible_on_desktop(self) -> bool:
        """Show the dog-bone tray ONLY on the Desktop (hide whenever any app window covers it)."""
        if self.world.is_fullscreen_app:
            return False
        br_w = self._bone_tray_world_rect()
        for obj in self.world.windows + self.world.popups:
            if obj.id == "status_hud":
                continue
            if obj.rect.contains(br_w.cx, br_w.cy):
                return False
        return True

    def _is_point_on_empty_desktop(self, px: int, py: int) -> bool:
        if self.world.is_fullscreen_app:
            return False
        if py >= self.world.taskbar.top:
            return False
        for obj in self.world.windows + self.world.popups:
            if obj.id == "status_hud":
                continue
            if obj.rect.contains(px, py):
                return False
        return True

    def _is_hud_visible_on_desktop(self) -> bool:
        """Show the Status HUD ONLY on the Desktop (hide whenever a real app window covers it,
        ignoring thin floating banners like 'Control computer' or tiny overlays)."""
        if not self.cfg.show_status_hud or self.world.is_fullscreen_app:
            return False
        if self.hud_win._dragging:
            return True
        hr_w = self._hud_world_rect()
        for obj in self.world.windows + self.world.popups:
            if obj.id == "status_hud":
                continue
            # Ignore thin floating top-bars (e.g. 'Control computer', Voice Access, share bars)
            if obj.rect.height < 180 or obj.rect.width < 220:
                continue
            low_t = (obj.title or "").lower()
            if "control computer" in low_t or "voice access" in low_t:
                continue
            if obj.rect.contains(hr_w.cx, hr_w.cy):
                return False
        return True

    def _is_rect_covered_by_window(self, rect: Optional[Rect]) -> bool:
        """Instant 0ms check: is any real app window currently covering a Desktop icon rect?"""
        if rect is None:
            return False
        fg_list = [self.world.foreground_window] if self.world.foreground_window is not None else []
        for obj in self.world.windows + self.world.popups + fg_list:
            if obj.id == "status_hud":
                continue
            if obj.rect.contains(rect.cx, rect.cy):
                return True
        return False

    def _is_bed_covered_by_window(self) -> bool:
        return self._is_rect_covered_by_window(self.brain.sleeping_bed_rect)

    def _is_hidden_at_desktop_furniture(self) -> bool:
        """Hide Clawd & Desktop furniture overlays whenever a real app window covers the Desktop icon."""
        if self.brain.reminder_ringing:
            return False
        if self.brain.state == "SLEEP":
            return self._is_rect_covered_by_window(self.brain.sleeping_bed_rect)
        if self.brain.state == "COFFEE" and self.brain.active_water_rect is not None:
            return self._is_rect_covered_by_window(self.brain.active_water_rect)
        if self.brain.state == "SNACK" and self.brain.active_dining_rect is not None:
            return self._is_rect_covered_by_window(self.brain.active_dining_rect)
        if self.brain.state == "READING" and self.brain.active_study_rect is not None:
            return self._is_rect_covered_by_window(self.brain.active_study_rect)
        return False
