"""Thanh trạng thái Lv/Ăn/Nước/Ngủ."""

from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from clawd.system.win32_api import assert_topmost

if TYPE_CHECKING:
    from clawd.ui.overlay import PetOverlayWindow


class StatusHudWindow(QWidget):
    """Dedicated lightweight frameless translucent Desktop Status HUD window.
    Always crisp, draggable, 0% DWM overhead on PetOverlayWindow, and 100% immune to QRegion clipping!"""

    def __init__(self, owner: "PetOverlayWindow") -> None:
        super().__init__(None)
        self._owner = owner
        self._dragging = False
        self._drag_off: Tuple[int, int] = (0, 0)
        self.setWindowTitle("ClawdStatusHUD")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    def sync_and_refresh(self, visible: bool) -> None:
        if not visible:
            if self.isVisible():
                self.hide()
            return
        o = self._owner
        has_timer = bool(o.brain.reminders)
        r = o.renderer.get_status_hud_rect(
            o.world.primary_rect,
            (0, 0),
            custom_pos=(o.cfg.hud_x, o.cfg.hud_y),
            has_timer=has_timer,
        )
        target_geo = QRect(r.left() - 2, r.top() - 2, r.width() + 4, r.height() + 4)
        if self.geometry() != target_geo:
            self.setGeometry(target_geo)
        if not self.isVisible():
            self.show()
            assert_topmost(int(self.winId()))
        self.update()

    def paintEvent(self, event) -> None:
        o = self._owner
        p = QPainter(self)
        g = self.geometry()
        o.renderer.draw_status_hud(
            p,
            o.world.primary_rect,
            overlay_origin=(g.left(), g.top()),
            hunger=o.brain.hunger,
            thirst=o.brain.thirst,
            energy=o.brain.energy,
            stubborn=o.brain.stubborn,
            custom_pos=(o.cfg.hud_x, o.cfg.hud_y),
            level=o.brain.level,
            exp=o.brain.exp,
            exp_need=o.brain.exp_for_next_level(),
            next_timer_text=o._next_reminder_text(),
        )
        p.end()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            self._dragging = True
            self._drag_off = (self.x() + 2 - gpos.x(), self.y() + 2 - gpos.y())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.RightButton:
            self._owner._tray_menu.popup(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:
        if not self._dragging:
            return
        gpos = event.globalPosition().toPoint()
        pr = self._owner.world.primary_rect
        nx = max(pr.left + 6, min(pr.right - 168, gpos.x() + self._drag_off[0]))
        ny = max(pr.top + 6, min(pr.bottom - 126, gpos.y() + self._drag_off[1]))
        self._owner.cfg.hud_x = int(nx)
        self._owner.cfg.hud_y = int(ny)
        self.sync_and_refresh(True)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.unsetCursor()
            self._owner.cfg.save()
