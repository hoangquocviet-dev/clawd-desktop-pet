"""Vẽ xương, bóng và sân bóng chuyền."""

from __future__ import annotations

import math
from typing import List, Tuple

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from clawd.system.world import Rect


class ToysArt:
    """Vẽ xương, bóng và sân bóng chuyền."""

    def get_bone_tray_rect(
        self,
        primary_rect: Rect,
        taskbar_rect: Rect,
        work_desk_rect: Rect,
        overlay_origin: Tuple[int, int] = (0, 0),
    ) -> QRect:
        """Compact wooden dog-bone treat holder docked flush on the bottom-left edge above Taskbar."""
        ox, oy = overlay_origin
        tray_w, tray_h = 46, 30
        lx = primary_rect.left - ox + 8
        ly = taskbar_rect.top - oy - tray_h - 4
        # Avoid overlapping work_desk if Start button happens to sit at far-left (Windows 10)
        desk_local_left = work_desk_rect.left - ox
        if desk_local_left < lx + tray_w + 6:
            ly = work_desk_rect.top - oy - tray_h - 8
        return QRect(int(lx), int(ly), tray_w, tray_h)

    def get_ball_tray_rect(
        self,
        primary_rect: Rect,
        taskbar_rect: Rect,
        work_desk_rect: Rect,
        overlay_origin: Tuple[int, int] = (0, 0),
    ) -> QRect:
        """Compact mini soccer-ball holder docked right beside the dog-bone tray on the Desktop."""
        bone_r = self.get_bone_tray_rect(primary_rect, taskbar_rect, work_desk_rect, overlay_origin)
        return QRect(bone_r.right() + 6, bone_r.top(), 38, bone_r.height())

    def _draw_soccer_ball(
        self, painter: QPainter, cx: float, cy: float, radius: float = 10.5, angle_deg: float = 0.0
    ) -> None:
        """Draw a crisp classic black-and-white soccer ball with glossy highlight."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(cx, cy)
        if angle_deg:
            painter.rotate(angle_deg)
        # White spherical base with dark outline
        painter.setPen(QPen(QColor("#0F172A"), 1.35))
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawEllipse(QPointF(0.0, 0.0), radius, radius)
        # Subtle shading crescent
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(203, 213, 225, 130))
        painter.drawEllipse(QPointF(radius * 0.16, radius * 0.18), radius * 0.72, radius * 0.72)
        # Classic center dark pentagon + 5 surrounding edge patches
        painter.setBrush(QColor("#1E293B"))
        pent = []
        pr = radius * 0.36
        for i in range(5):
            a = math.radians(-90 + i * 72)
            pent.append(QPointF(math.cos(a) * pr, math.sin(a) * pr))
        painter.drawPolygon(pent)
        for i in range(5):
            a = math.radians(-90 + i * 72)
            px = math.cos(a) * (radius * 0.80)
            py = math.sin(a) * (radius * 0.80)
            painter.drawEllipse(QPointF(px, py), radius * 0.22, radius * 0.22)
        # Glossy top-left shine dot
        painter.setBrush(QColor(255, 255, 255, 200))
        painter.drawEllipse(QPointF(-radius * 0.34, -radius * 0.36), radius * 0.18, radius * 0.14)
        painter.restore()

    def draw_ball_tray(
        self,
        painter: QPainter,
        tray_rect: QRect,
        *,
        has_ball: bool,
        anim_t: float,
    ) -> None:
        """Draw the mini grass-turf soccer ball holder right next to the dog-bone tray."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(tray_rect), 8.0, 8.0)
        painter.setBrush(QColor(18, 32, 24, 215))
        if has_ball:
            border_col = QColor("#22C55E")
        else:
            pulse = int(175 + 75 * math.sin(anim_t * 5.0))
            border_col = QColor(74, 222, 128, pulse)
        painter.setPen(QPen(border_col, 1.4))
        painter.drawPath(bg)

        inner = QRectF(tray_rect.left() + 4, tray_rect.top() + 5, tray_rect.width() - 8, tray_rect.height() - 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(22, 101, 52, 160))
        painter.drawRoundedRect(inner, 5.0, 5.0)

        if has_ball:
            self._draw_soccer_ball(
                painter,
                tray_rect.center().x(),
                tray_rect.center().y() + 0.5,
                radius=8.8,
                angle_deg=math.sin(anim_t * 2.0) * 14.0,
            )
        else:
            pen = QPen(QColor(134, 239, 172, 180), 1.1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(tray_rect.center().x(), tray_rect.center().y() + 0.5), 6.8, 6.8)
        painter.restore()

    def draw_ball_world(
        self,
        painter: QPainter,
        bx: float,
        by: float,
        angle_deg: float = 0.0,
        overlay_origin: Tuple[int, int] = (0, 0),
        radius: float = 10.5,
    ) -> None:
        ox, oy = overlay_origin
        self._draw_soccer_ball(painter, bx - ox, by - oy, radius=radius, angle_deg=angle_deg)

    def draw_ball_popups(
        self,
        painter: QPainter,
        popups: List[dict],
        overlay_origin: Tuple[int, int] = (0, 0),
    ) -> None:
        """Draw floating combo badges (x1, x3, x5!, KỶ LỤC!) rising above Clawd on each header!"""
        ox, oy = overlay_origin
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for pop in popups:
            age = pop.get("age", 0.0)
            if age >= 1.1:
                continue
            alpha = max(0.0, 1.0 - age / 1.1)
            px = pop["x"] - ox
            py = pop["y"] - oy - age * 42.0
            txt = str(pop.get("text", ""))
            is_big = bool(pop.get("big", False))
            painter.setFont(self._font_combo_lg if is_big else self._font_combo_sm)
            painter.setOpacity(alpha)
            # Crisp dark outline shadow for readability on any wallpaper
            painter.setPen(QColor("#0F172A"))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                painter.drawText(QRectF(px - 60 + dx, py - 14 + dy, 120, 28), Qt.AlignmentFlag.AlignCenter, txt)
            col = QColor("#FDE047") if is_big else QColor("#38BDF8")
            painter.setPen(col)
            painter.drawText(QRectF(px - 60, py - 14, 120, 28), Qt.AlignmentFlag.AlignCenter, txt)
        painter.restore()

    def _draw_pixel_bone(
        self, painter: QPainter, cx: float, cy: float, scale: float = 1.0, angle_deg: float = 0.0
    ) -> None:
        """Draw a cute crisp pixel-art dog bone centered at (cx, cy)."""
        painter.save()
        painter.translate(cx, cy)
        if angle_deg:
            painter.rotate(angle_deg)
        u = 2.0 * scale
        outline = QColor("#78350F")
        fill = QColor("#FFFBEB")
        shade = QColor("#FDE68A")
        # Dark outline silhouette
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(outline)
        painter.drawRoundedRect(QRectF(-5.6 * u, -2.0 * u, 11.2 * u, 4.0 * u), 1.2 * u, 1.2 * u)
        for bx in (-5.4 * u, 5.4 * u):
            for by in (-2.0 * u, 2.0 * u):
                painter.drawEllipse(QPointF(bx, by), 2.3 * u, 2.3 * u)
        # Creamy white bone body
        painter.setBrush(fill)
        painter.drawRoundedRect(QRectF(-4.8 * u, -1.2 * u, 9.6 * u, 2.4 * u), 0.8 * u, 0.8 * u)
        for bx in (-5.4 * u, 5.4 * u):
            for by in (-1.9 * u, 1.9 * u):
                painter.drawEllipse(QPointF(bx, by), 1.55 * u, 1.55 * u)
        # Subtle warm bottom shading
        painter.setBrush(shade)
        painter.drawRect(QRectF(-4.2 * u, 0.4 * u, 8.4 * u, 0.7 * u))
        painter.restore()

    def draw_bone_tray(
        self,
        painter: QPainter,
        tray_rect: QRect,
        *,
        has_bone: bool,
        anim_t: float,
    ) -> None:
        """Draw the dog-bone treat dish at the far-left edge above Taskbar."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Warm wooden / terracotta bowl holder
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(tray_rect), 8.0, 8.0)
        painter.setBrush(QColor(30, 24, 20, 215))
        if has_bone:
            border_col = QColor("#D97757")
        else:
            # Gentle pulsing amber border when empty so user knows they can click here to put the bone back!
            pulse = int(175 + 75 * math.sin(anim_t * 5.0))
            border_col = QColor(251, 191, 36, pulse)
        painter.setPen(QPen(border_col, 1.4))
        painter.drawPath(bg)

        # Inner wooden tray rim
        inner = QRectF(tray_rect.left() + 4, tray_rect.top() + 5, tray_rect.width() - 8, tray_rect.height() - 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(82, 54, 36, 170))
        painter.drawRoundedRect(inner, 5.0, 5.0)

        if has_bone:
            self._draw_pixel_bone(
                painter,
                tray_rect.center().x(),
                tray_rect.center().y() + 0.5,
                scale=1.15,
                angle_deg=-8.0 + math.sin(anim_t * 2.2) * 3.0,
            )
        else:
            # Dashed outline slot hinting "put bone back here"
            pen = QPen(QColor(253, 224, 71, 170), 1.1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(inner.adjusted(4, 3, -4, -3), 4.0, 4.0)

        painter.restore()

    def draw_held_bone(
        self,
        painter: QPainter,
        mouse_pos: Tuple[int, int],
        overlay_origin: Tuple[int, int] = (0, 0),
        anim_t: float = 0.0,
    ) -> None:
        """Draw the dog bone dangling beside the mouse cursor with tasty aroma waves!"""
        ox, oy = overlay_origin
        bx = mouse_pos[0] - ox + 16.0
        by = mouse_pos[1] - oy + 12.0
        wiggle = math.sin(anim_t * 7.5) * 12.0
        self._draw_pixel_bone(painter, bx, by, scale=1.35, angle_deg=-18.0 + wiggle)

        # Tiny rising aroma wisps so Clawd can sniff it from across the screen!
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for i in range(2):
            ph = (anim_t * 1.4 + i * 0.5) % 1.0
            sx = bx - 5.0 + i * 10.0 + math.sin(ph * 6.28) * 3.0
            sy = by - 9.0 - ph * 14.0
            c = QColor("#FEF08A")
            c.setAlphaF(max(0.0, (1.0 - ph) * 0.85))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(c)
            painter.drawEllipse(QPointF(sx, sy), 2.1, 2.1)
        painter.restore()

    def draw_world_bone(
        self,
        painter: QPainter,
        bx: float,
        by: float,
        angle_deg: float = 0.0,
        overlay_origin: Tuple[int, int] = (0, 0),
        scale: float = 1.25,
    ) -> None:
        """Draw the dog bone flying/resting in world space or held in Clawd's mouth!"""
        ox, oy = overlay_origin
        self._draw_pixel_bone(painter, bx - ox, by - oy, scale=scale, angle_deg=angle_deg)

    def draw_volleyball_court(
        self,
        painter: QPainter,
        primary_rect: Rect,
        taskbar_rect: Rect,
        net_x: float,
        net_h: float,
        progress: float,
        score_pet: int,
        score_user: int,
        overlay_origin: Tuple[int, int],
    ) -> None:
        """Draw a crisp, solid center Volleyball net pole + scoreboard rising from the Taskbar (no full-width lines!)."""
        p = max(0.0, min(1.0, progress))
        if p <= 0.02:
            return
        ox, oy = overlay_origin
        nx = net_x - ox
        gy = taskbar_rect.top - oy
        cur_h = net_h * p
        top_y = gy - cur_h

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Sturdy dark-steel base stand resting cleanly on Taskbar
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1E293B"))
        painter.drawRoundedRect(QRectF(nx - 14.0, gy - 6.0, 28.0, 6.0), 2.5, 2.5)
        painter.setBrush(QColor("#64748B"))
        painter.drawRect(QRectF(nx - 9.0, gy - 9.0, 18.0, 3.5))

        # Thick metallic center pole + red-white volleyball antenna tip
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#334155"))
        painter.drawRect(QRectF(nx - 3.0, top_y, 6.0, cur_h - 6.0))
        painter.setBrush(QColor("#94A3B8"))
        painter.drawRect(QRectF(nx - 2.0, top_y, 2.0, cur_h - 6.0))
        # Red-white striped top antenna
        painter.setBrush(QColor("#EF4444"))
        painter.drawRect(QRectF(nx - 2.0, top_y - 12.0 * p, 4.0, 6.0 * p))
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawRect(QRectF(nx - 2.0, top_y - 6.0 * p, 4.0, 6.0 * p))

        # Side net mesh strips fluttering gently on both sides of the pole
        painter.setBrush(QColor(248, 250, 252, int(235 * p)))
        painter.drawRoundedRect(QRectF(nx - 9.0, top_y + 1.0, 18.0, 4.0), 2.0, 2.0)
        mesh_col = QColor(226, 232, 240, int(205 * p))
        painter.setPen(QPen(mesh_col, 1.2))
        yy = top_y + 10.0
        while yy < gy - 12.0:
            painter.drawLine(QPointF(nx - 8.0, yy), QPointF(nx + 8.0, yy))
            yy += 9.0
        painter.drawLine(QPointF(nx - 7.5, top_y + 4.0), QPointF(nx - 7.5, gy - 10.0))
        painter.drawLine(QPointF(nx + 7.5, top_y + 4.0), QPointF(nx + 7.5, gy - 10.0))

        # Compact live scoreboard badge right above the pole
        if p >= 0.45:
            sb_w, sb_h = 132.0, 22.0
            sb_rect = QRectF(nx - sb_w / 2.0, top_y - 38.0, sb_w, sb_h)
            painter.setBrush(QColor(15, 23, 42, 228))
            painter.setPen(QPen(QColor("#FACC15"), 1.3))
            painter.drawRoundedRect(sb_rect, 7.0, 7.0)
            painter.setFont(self._font_hud)
            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(
                sb_rect,
                Qt.AlignmentFlag.AlignCenter,
                f"Clawd {score_pet}  -  {score_user} Bạn",
            )

        painter.restore()
