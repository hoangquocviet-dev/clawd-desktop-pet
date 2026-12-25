"""Vẽ bàn làm việc, giường, cây nước, bàn ăn, bàn học, góc nhạc."""

from __future__ import annotations

import math
from typing import Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from clawd.render.palette import COFFEE_CUP
from clawd.system.world import Rect


class FurnitureArt:
    """Vẽ bàn làm việc, giường, cây nước, bàn ăn, bàn học, góc nhạc."""

    def draw_work_desk(
        self,
        painter: QPainter,
        desk_rect: Rect,
        overlay_origin: Tuple[int, int],
        is_working: bool,
        anim_t: float,
        is_night: bool = False,
    ) -> None:
        """Draw Clawd's cozy pixel wooden work desk sitting right above the Windows Start button."""
        ox, oy = overlay_origin
        dx = desk_rect.left - ox
        dy = desk_rect.top - oy
        dw = desk_rect.width
        dh = desk_rect.height

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        top_y = dy + dh - 13

        # Cozy warm pixel desk lamp glow during late-night sessions (22:00 - 05:00)!
        if is_night:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            lamp_x = dx + dw - 9
            lamp_y = top_y - 13
            glow = QColor(253, 224, 71, 42 if is_working else 24)
            painter.setBrush(glow)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(lamp_x - 3, lamp_y + 4), 22, 16)
            painter.restore()
            # Tiny pixel desk lamp silhouette on right corner
            painter.fillRect(QRectF(dx + dw - 8, top_y - 12, 2, 12), QColor("#94A3B8"))
            painter.fillRect(QRectF(dx + dw - 13, top_y - 14, 7, 3), QColor("#FACC15"))
            painter.fillRect(QRectF(dx + dw - 12, top_y - 11, 5, 1.5), QColor("#FEF08A"))

        # Desk surface (warm pixel wood) + 2 legs resting flush on Taskbar
        painter.fillRect(QRectF(dx + 2, top_y, dw - 4, 4), QColor("#A6714B"))
        painter.fillRect(QRectF(dx + 2, top_y, dw - 4, 1.5), QColor("#C48F65"))
        painter.fillRect(QRectF(dx + 2, top_y + 3.5, dw - 4, 1.5), QColor("#6E472B"))
        # Desk legs
        painter.fillRect(QRectF(dx + 7, top_y + 4, 4, 9), QColor("#7C5134"))
        painter.fillRect(QRectF(dx + dw - 11, top_y + 4, 4, 9), QColor("#7C5134"))

        # Tiny potted pixel plant on left corner of desk
        px_plant = dx + 8
        painter.fillRect(QRectF(px_plant, top_y - 5, 6, 5), QColor("#C26D4A"))  # pot
        painter.fillRect(QRectF(px_plant - 1, top_y - 9, 8, 4), QColor("#22C55E"))  # leaves
        painter.fillRect(QRectF(px_plant + 1, top_y - 11, 4, 3), QColor("#4ADE80"))  # sprout

        # Mini desktop monitor / laptop in center-right of desk
        mx = dx + dw // 2 - 8
        painter.fillRect(QRectF(mx, top_y - 12, 18, 10), QColor("#475569"))  # bezel
        painter.fillRect(QRectF(mx + 2, top_y - 10, 14, 7), QColor("#0F172A"))  # screen
        painter.fillRect(QRectF(mx + 7, top_y - 2, 4, 2), QColor("#64748B"))  # stand
        if is_working:
            # Active glowing code lines while Clawd is coding at the desk!
            bar_w = 4.0 + (math.sin(anim_t * 14.0) + 1.0) * 3.5
            painter.fillRect(QRectF(mx + 3, top_y - 9, min(11.0, bar_w), 1.5), QColor("#38BDF8"))
            painter.fillRect(QRectF(mx + 3, top_y - 6.5, 9.0, 1.5), QColor("#4ADE80"))
        else:
            # Subtle standby dot when Clawd is away
            painter.fillRect(QRectF(mx + 13, top_y - 4.5, 1.5, 1.5), QColor("#64748B"))

        # Tiny coffee mug on right side of desk
        cx_mug = dx + dw - 16
        painter.fillRect(QRectF(cx_mug, top_y - 5, 5, 5), COFFEE_CUP)
        painter.fillRect(QRectF(cx_mug + 5, top_y - 4, 1.5, 3), COFFEE_CUP)
        if is_working:
            sw = math.sin(anim_t * 4.5) * 1.0
            painter.fillRect(QRectF(cx_mug + 1 + sw, top_y - 8, 1.2, 2.2), QColor(240, 244, 248, 150))

        painter.restore()

    def draw_music_spot(
        self,
        painter: QPainter,
        spot_rect: Rect,
        overlay_origin: Tuple[int, int],
        is_playing: bool,
        anim_t: float,
        music_peak: float = 0.0,
    ) -> None:
        """Draw Clawd's cozy pixel Lo-Fi Music Chill Spot (cushion + mini speaker) right above the '^' tray button!"""
        ox, oy = overlay_origin
        dx = spot_rect.left - ox
        dy = spot_rect.top - oy
        dh = spot_rect.height
        base_y = dy + dh

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # 1) Cozy soft indigo-plum pixel beanbag cushion on the left side for Clawd to sit on
        cx = dx + 4
        painter.fillRect(QRectF(cx, base_y - 7, 38, 7), QColor("#4C1D95"))       # deep cushion base
        painter.fillRect(QRectF(cx + 2, base_y - 9, 34, 4), QColor("#7C3AED"))   # plush top
        painter.fillRect(QRectF(cx + 5, base_y - 9, 28, 1.5), QColor("#A78BFA")) # soft highlight
        painter.fillRect(QRectF(cx + 1, base_y - 2, 36, 2), QColor("#2E1065"))   # bottom shadow

        # 2) Cute retro pixel speaker / mini boombox standing on the right side
        sx = dx + 46
        sy = base_y - 20
        pulse = (0.6 + music_peak * 2.2) * abs(math.sin(anim_t * 14.0)) if is_playing else 0.0
        # Speaker wooden/slate cabinet
        painter.fillRect(QRectF(sx, sy, 20, 20), QColor("#1E293B"))
        painter.fillRect(QRectF(sx + 1, sy + 1, 18, 18), QColor("#334155"))
        painter.fillRect(QRectF(sx, sy, 20, 2), QColor("#64748B"))  # top metallic bevel
        # Glowing cyan/pink status LED bar
        led_col = QColor("#38BDF8") if (is_playing and int(anim_t * 6) % 2 == 0) else (QColor("#F472B6") if is_playing else QColor("#475569"))
        painter.fillRect(QRectF(sx + 3, sy + 3, 14, 2), led_col)
        # Upper tweeter + lower bass woofer (pulses with live music!)
        painter.fillRect(QRectF(sx + 6, sy + 6, 8, 4), QColor("#0F172A"))
        painter.fillRect(QRectF(sx + 8, sy + 7, 4, 2), QColor("#94A3B8"))
        # Bass woofer ring + pulsing center cone
        painter.fillRect(QRectF(sx + 4, sy + 11, 12, 8), QColor("#0F172A"))
        wc = max(0.0, min(1.5, pulse * 0.6))
        painter.fillRect(
            QRectF(sx + 6 - wc * 0.5, sy + 13 - wc * 0.5, 8 + wc, 4 + wc),
            QColor("#FACC15") if is_playing else QColor("#64748B"),
        )
        painter.fillRect(QRectF(sx + 8, sy + 14, 4, 2), QColor("#1E293B"))

        # Tiny glowing music wave sparks above speaker while music is playing
        if is_playing:
            for i in range(2):
                ph = (anim_t * 1.4 + i * 0.5) % 1.0
                nx = sx + 8 + math.sin(ph * 6.0 + i) * 5.0
                ny = sy - 3 - ph * 12.0
                c = QColor("#38BDF8" if i == 0 else "#F472B6")
                c.setAlphaF(max(0.0, 1.0 - ph))
                painter.fillRect(QRectF(nx, ny, 2.5, 2.5), c)

        painter.restore()

    def draw_sleep_bed(
        self,
        painter: QPainter,
        bed_rect: Rect,
        overlay_origin: Tuple[int, int],
        has_sleeper: bool,
    ) -> None:
        """Draw Clawd's cozy pixel cat-bed / sleeping cushion on the Taskbar next to the work desk."""
        ox, oy = overlay_origin
        bx = bed_rect.left - ox
        by = bed_rect.top - oy
        bw = bed_rect.width
        bh = bed_rect.height

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Outer plush pastel-blue cushion rim resting flush on Taskbar
        painter.fillRect(QRectF(bx + 2, by + 3, bw - 4, bh - 3), QColor("#60A5FA"))
        painter.fillRect(QRectF(bx, by + 5, bw, bh - 6), QColor("#3B82F6"))
        painter.fillRect(QRectF(bx + 4, by + 1, bw - 8, 3), QColor("#93C5FD"))
        # Warm cream inner cushion pad
        painter.fillRect(QRectF(bx + 6, by + 4, bw - 12, bh - 6), QColor("#FEF3C7"))
        # Cute little pillow on the left side of the bed
        painter.fillRect(QRectF(bx + 6, by + 1, 13, 5), QColor("#E0F2FE"))
        painter.fillRect(QRectF(bx + 8, by, 9, 2), QColor("#F8FAFC"))

        # When Clawd is curled up asleep inside, tuck a soft blanket over its lower half!
        if has_sleeper:
            painter.fillRect(QRectF(bx + 15, by + 1, bw - 22, bh - 4), QColor("#93C5FD"))
            painter.fillRect(QRectF(bx + 15, by + 1, bw - 22, 2), QColor("#BFDBFE"))

        painter.restore()

    def draw_bed_blanket_tuck(
        self,
        painter: QPainter,
        bed_icon_rect: Rect,
        overlay_origin: Tuple[int, int],
        tuck_progress: float,
        anim_t: float,
    ) -> None:
        """Draw the matching sky-blue blanket pulled up from the foot of the 'Clawd Bed' icon
        over Clawd's body while Clawd sleeps right inside the Desktop icon!"""
        if tuck_progress <= 0.02:
            return
        ox, oy = overlay_origin
        bx = bed_icon_rect.left - ox
        by = bed_icon_rect.top - oy
        bw = bed_icon_rect.width
        bh = bed_icon_rect.height

        # Smooth ease-out pull from foot (right) toward Clawd's chin (left-center)
        p = max(0.0, min(1.0, tuck_progress))
        ease = 1.0 - (1.0 - p) ** 3
        breath = math.sin(anim_t * 2.2) * 1.0 if p > 0.9 else 0.0

        # Blanket sits snugly INSIDE the wooden bed frame, stopping neatly below BOTH sleepy eyes!
        right_edge = bx + bw * 0.77
        min_left = bx + bw * 0.46
        start_left = bx + bw * 0.63
        cur_left = start_left - (start_left - min_left) * ease
        top_y = by + bh * 0.49 + breath
        blanket_h = max(8.0, bh * 0.21 - breath * 0.4)
        blanket_w = max(7.0, right_edge - cur_left)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Main sky-blue blanket matching clawd_bed.ico
        path = QPainterPath()
        path.addRoundedRect(QRectF(cur_left, top_y, blanket_w, blanket_h), 5.0, 5.0)
        painter.setBrush(QColor("#3B82F6"))
        painter.setPen(QPen(QColor("#2563EB"), 1.3))
        painter.drawPath(path)

        # Soft folded cuff along the pulled-up left edge (right under Clawd's chin!)
        cuff_path = QPainterPath()
        cuff_path.addRoundedRect(QRectF(cur_left - 1.5, top_y - 0.5, 6.5, blanket_h + 1.0), 3.0, 3.0)
        painter.setBrush(QColor("#DBEAFE"))
        painter.setPen(QPen(QColor("#2563EB"), 1.0))
        painter.drawPath(cuff_path)

        painter.restore()

    def draw_water_pour(
        self,
        painter: QPainter,
        water_icon_rect: Rect,
        overlay_origin: Tuple[int, int],
        anim_t: float,
        water_elapsed: float = 0.0,
    ) -> None:
        """Pour 1 single cup (0..2.4s) with crisp BLACK glass outline so the rising water level
        is super clear against the white dispenser bay!"""
        if water_elapsed >= 2.4:
            return
        ox, oy = overlay_origin
        wx = water_icon_rect.left - ox
        wy = water_icon_rect.top - oy
        ww = water_icon_rect.width
        wh = water_icon_rect.height

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        fill_ratio = max(0.05, min(1.0, water_elapsed / 2.2))
        spout_x = wx + ww * 0.43
        spout_y = wy + wh * 0.54
        cup_w = 6.0
        cup_h = 8.0
        cup_top = wy + wh * 0.60
        cup_left = spout_x - cup_w / 2.0

        # Sparkling blue water stream pouring straight from the blue tap into the slim glass!
        wobble = math.sin(anim_t * 28.0) * 0.35
        painter.setPen(QPen(QColor(14, 165, 233, 245), 1.8))
        painter.drawLine(QPointF(spout_x, spout_y), QPointF(spout_x + wobble, cup_top + cup_h - 1.5))

        # Slim glass background + rising sky-blue water + crisp thin black outline!
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 130))
        painter.drawRoundedRect(QRectF(cup_left, cup_top, cup_w, cup_h), 1.2, 1.2)
        water_h = max(1.2, (cup_h - 1.5) * fill_ratio)
        painter.setBrush(QColor(56, 189, 248, 245))
        painter.drawRect(QRectF(cup_left + 0.8, cup_top + cup_h - 0.8 - water_h, cup_w - 1.6, water_h))
        # Crisp slim black rim outline
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#0F172A"), 1.1))
        painter.drawRoundedRect(QRectF(cup_left, cup_top, cup_w, cup_h), 1.2, 1.2)

        # Tiny splash droplets
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(125, 211, 252, 230))
        for i in range(2):
            ph = (anim_t * 4.0 + i * 0.5) % 1.0
            dx = (-1 if i == 0 else 1) * (2.0 + ph * 5.0)
            dy = -math.sin(ph * math.pi) * 4.5
            painter.drawEllipse(QPointF(spout_x + dx, cup_top + dy), 1.3, 1.3)
        painter.restore()

    def draw_dining_feast(
        self,
        painter: QPainter,
        dining_icon_rect: Rect,
        overlay_origin: Tuple[int, int],
        anim_t: float,
    ) -> None:
        """Spawn a steaming hot meal (red ramen bowl + golden egg + side bun + animated chopsticks
        lifting noodles) directly onto the empty 'Clawd Dining' table icon while Clawd eats!"""
        ox, oy = overlay_origin
        dx = dining_icon_rect.left - ox
        dy = dining_icon_rect.top - oy
        dw = dining_icon_rect.width
        dh = dining_icon_rect.height

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        table_y = dy + dh * 0.45
        bowl_cx = dx + dw * 0.50
        bowl_w = max(14.0, dw * 0.28)
        bowl_h = max(8.0, dh * 0.14)

        # 1. Cute side plate + golden bun on left of table
        plate_x = dx + dw * 0.22
        painter.setBrush(QColor("#F8FAFC"))
        painter.setPen(QPen(QColor("#94A3B8"), 0.9))
        painter.drawRoundedRect(QRectF(plate_x, table_y - 2.0, 9.5, 3.0), 1.5, 1.5)
        painter.setBrush(QColor("#D99A4E"))
        painter.setPen(QPen(QColor("#925822"), 0.9))
        painter.drawEllipse(QRectF(plate_x + 1.5, table_y - 5.5, 6.5, 4.5))

        # 2. Steaming red ramen bowl in center of the empty table!
        bowl_left = bowl_cx - bowl_w / 2.0
        bowl_top = table_y - bowl_h * 0.85
        painter.setBrush(QColor("#EF4444"))
        painter.setPen(QPen(QColor("#991B1B"), 1.1))
        painter.drawChord(QRectF(bowl_left, bowl_top - bowl_h * 0.4, bowl_w, bowl_h * 1.45), 180 * 16, 180 * 16)
        # Cream bowl rim & golden noodles + sunny egg inside
        painter.setBrush(QColor("#FEF3C7"))
        painter.drawEllipse(QRectF(bowl_left, bowl_top, bowl_w, bowl_h * 0.55))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FDE047"))
        painter.drawEllipse(QRectF(bowl_left + 2.0, bowl_top + 0.5, bowl_w - 4.0, bowl_h * 0.42))
        painter.setBrush(QColor("#F97316"))
        painter.drawEllipse(QRectF(bowl_cx - 2.2, bowl_top + 1.0, 4.4, 3.0))

        # 3. Animated chopstick lift cycle (dip into red bowl -> lift golden noodles up to Clawd!)
        lift = (math.sin(anim_t * 3.8) + 1.0) * 0.5
        bowl_y = bowl_top + 2.0
        tip_y = bowl_y - lift * (dh * 0.22)

        if lift > 0.15:
            painter.setPen(QPen(QColor("#FDE047"), 1.8))
            for off in (-2.0, 0.0, 2.0):
                wiggle = math.sin(anim_t * 14.0 + off) * 0.8
                painter.drawLine(
                    QPointF(bowl_cx + off, tip_y + 1.0),
                    QPointF(bowl_cx + off * 0.7 + wiggle, bowl_y + 1.5),
                )

        # Pair of wooden chopsticks moving up and down with the noodles
        painter.setPen(QPen(QColor("#78350F"), 1.6))
        painter.drawLine(QPointF(bowl_cx + 12.0, tip_y - 4.0), QPointF(bowl_cx - 2.0, tip_y + 1.0))
        painter.drawLine(QPointF(bowl_cx + 12.0, tip_y - 1.5), QPointF(bowl_cx - 2.0, tip_y + 2.8))

        # 4. Warm steam wisps rising from the hot bowl
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(2):
            ph = (anim_t * 0.9 + i * 0.5) % 1.0
            sx = dx + dw * (0.40 + i * 0.20) + math.sin(ph * 5.0 + i) * 2.5
            sy = bowl_top - 2.0 - ph * 14.0
            c = QColor("#F8FAFC")
            c.setAlphaF(max(0.0, (1.0 - ph) * 0.8))
            painter.setBrush(c)
            painter.drawEllipse(QPointF(sx, sy), 1.8, 1.8)
        painter.restore()

    def draw_study_desk_glow(
        self,
        painter: QPainter,
        study_icon_rect: Rect,
        overlay_origin: Tuple[int, int],
        anim_t: float,
    ) -> None:
        """Draw a warm study-lamp glow & tiny floating knowledge sparkles on 'Clawd Study' while studying."""
        ox, oy = overlay_origin
        dx = study_icon_rect.left - ox
        dy = study_icon_rect.top - oy
        dw = study_icon_rect.width
        dh = study_icon_rect.height

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Warm lamp glow on the study desk
        lamp_cx = dx + dw * 0.25
        lamp_cy = dy + dh * 0.26
        pulse = 0.85 + 0.15 * math.sin(anim_t * 3.2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(250, 204, 21, int(58 * pulse)))
        painter.drawEllipse(QPointF(lamp_cx + 8.0, lamp_cy + 12.0), dw * 0.38, dh * 0.26)

        # Open glowing notebook on desk center + animated pen writing!
        table_y = dy + dh * 0.48
        book_cx = dx + dw * 0.50
        painter.setBrush(QColor("#FFFBEB"))
        painter.setPen(QPen(QColor("#94A3B8"), 0.9))
        painter.drawRoundedRect(QRectF(book_cx - 10.0, table_y - 4.0, 20.0, 7.0), 1.5, 1.5)
        painter.setPen(QPen(QColor("#64748B"), 0.8))
        painter.drawLine(QPointF(book_cx, table_y - 4.0), QPointF(book_cx, table_y + 3.0))

        pen_x = book_cx + math.sin(anim_t * 6.5) * 5.0
        pen_y = table_y - 2.0 + math.cos(anim_t * 13.0) * 1.2
        painter.setPen(QPen(QColor("#F59E0B"), 1.8))
        painter.drawLine(QPointF(pen_x, pen_y), QPointF(pen_x + 5.5, pen_y - 8.0))

        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            phase = (anim_t * 0.9 + i * 0.33) % 1.0
            sx = dx + dw * (0.28 + i * 0.22) + math.sin(anim_t * 2.4 + i) * 3.0
            sy = dy + dh * 0.18 - phase * 18.0
            alpha = int(200 * (1.0 - phase))
            painter.setBrush(QColor(125, 211, 252, max(0, alpha)))
            painter.drawEllipse(QPointF(sx, sy), 2.2, 2.2)

        painter.restore()
