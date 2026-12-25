"""Bấm, kéo và nhấp đúp chuột."""

from __future__ import annotations

from PySide6.QtCore import Qt


class MouseMixin:
    """Bấm, kéo và nhấp đúp chuột."""

    # ------------------------------------------------------------------
    # MOUSE INTERACTION ON PET & DRAGGABLE STATUS HUD
    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            self._pressed_on_pet = False
            # 1) Check if user clicked the Desktop-only left-edge dog-bone or soccer-ball tray
            if self._is_bone_tray_visible_on_desktop():
                if self._bone_tray_world_rect().contains(gpos.x(), gpos.y()):
                    if self.brain.bone_mode == "in_tray":
                        self.brain.ball_mode = "in_tray"
                        self.brain.set_bone_lure(True, self.world)
                        self._bone_wait_release = True
                        self._bone_drag_from_tray = True
                    else:
                        self.brain.command_store_bone(self.world)
                    return
                if self._ball_tray_world_rect().contains(gpos.x(), gpos.y()):
                    if self.brain.ball_mode == "in_tray":
                        self.brain.set_ball_active(True, self.world)
                        self._ball_wait_release = True
                        self._ball_drag_from_tray = True
                    else:
                        self.brain.command_store_ball(self.world)
                    return
            # 1b) Check Desktop Sticky Notes ([✓] complete button or drag card!)
            if self._is_desktop_clear() and self.brain.sticky_notes and not self.brain.hitbox().contains(gpos.x(), gpos.y()):
                vr_n = self.world.virtual_rect
                lx_g, ly_g = gpos.x() - vr_n.left, gpos.y() - vr_n.top
                for nid, nrect, done_btn in reversed(self.renderer.get_sticky_note_rects(self.brain.sticky_notes, (vr_n.left, vr_n.top))):
                    if done_btn.contains(lx_g, ly_g):
                        self.brain.complete_sticky_note(nid)
                        return
                    if nrect.contains(lx_g, ly_g):
                        self._dragging_note_id = nid
                        self._note_drag_offset = (vr_n.left + nrect.left() - gpos.x(), vr_n.top + nrect.top() - gpos.y())
                        self.setCursor(Qt.CursorShape.ClosedHandCursor)
                        return
            # Check if user grabbed the Desktop Status HUD card (and not Clawd itself)
            if (
                not self.brain.hitbox().contains(gpos.x(), gpos.y())
                and self._is_hud_visible_on_desktop()
                and self._hud_world_rect().contains(gpos.x(), gpos.y())
            ):
                hr = self._hud_world_rect()
                self._dragging_hud = True
                self._hud_drag_offset = (hr.left - gpos.x(), hr.top - gpos.y())
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                return
            self._mouse_down = True
            self._pressed_on_pet = True
            self._press_pos = gpos
            self._did_drag = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._tray_menu.popup(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:
        if self._dragging_note_id is not None:
            gpos = event.globalPosition().toPoint()
            pr = self.world.primary_rect
            nx = max(pr.left + 8, min(pr.right - 174, gpos.x() + self._note_drag_offset[0]))
            ny = max(pr.top + 8, min(self.world.taskbar.top - 96, gpos.y() + self._note_drag_offset[1]))
            for n in self.brain.sticky_notes:
                if str(n.get("id")) == self._dragging_note_id:
                    n["x"] = int(nx)
                    n["y"] = int(ny)
                    break
            return
        if self._dragging_hud:
            gpos = event.globalPosition().toPoint()
            pr = self.world.primary_rect
            nx = max(pr.left + 6, min(pr.right - 142, gpos.x() + self._hud_drag_offset[0]))
            ny = max(pr.top + 6, min(pr.bottom - 120, gpos.y() + self._hud_drag_offset[1]))
            self.cfg.hud_x = int(nx)
            self.cfg.hud_y = int(ny)
            return
        if not self._mouse_down:
            return
        gpos = event.globalPosition()
        if not self._did_drag and self._press_pos is not None:
            delta = gpos.toPoint() - self._press_pos
            if delta.manhattanLength() > 6:
                self._did_drag = True
                self.brain.start_drag(self._press_pos.x(), self._press_pos.y())
        if self._did_drag and self.brain.is_dragging:
            self.brain.update_drag(gpos.x(), gpos.y())

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            if (
                not self._pressed_on_pet
                or self._dragging_hud
                or self.brain.bone_mode == "held"
                or self.brain.ball_mode == "held"
                or (
                    self._is_bone_tray_visible_on_desktop()
                    and (
                        self._bone_tray_world_rect().contains(gpos.x(), gpos.y())
                        or self._ball_tray_world_rect().contains(gpos.x(), gpos.y())
                    )
                )
            ):
                return
            self._mouse_down = False
            self._did_drag = False
            self._open_quick_chat()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging_note_id is not None:
                self._dragging_note_id = None
                self.unsetCursor()
                self.brain.save_sticky_notes()
                return
            if self._dragging_hud:
                self._dragging_hud = False
                self.unsetCursor()
                self.cfg.save()
                return
            if self._mouse_down:
                self._mouse_down = False
                if self._did_drag and self.brain.is_dragging:
                    self.brain.end_drag(self.world)
                else:
                    self.brain.on_click(self.world)
                self._press_pos = None
                self._did_drag = False
