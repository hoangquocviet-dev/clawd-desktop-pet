"""Vẽ hiệu ứng: tim, nốt nhạc, lửa, pháo, thời tiết."""

from __future__ import annotations

import math
from typing import List, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from clawd.render.palette import (
    CLAWD_EXCLAIM,
    CLAWD_HEART,
    KITE_CANOPY_1,
    KITE_CANOPY_2,
    KITE_CANOPY_3,
    KITE_STRING,
    ROCKET_FLAME_INNER,
    ROCKET_FLAME_OUTER,
    SMOKE_COLOR,
)


class EffectsArt:
    """Vẽ hiệu ứng: tim, nốt nhạc, lửa, pháo, thời tiết."""

    def _draw_rocket_thruster(
        self, painter: QPainter, s: float, anim_t: float, phase: str
    ) -> None:
        """Sleek twin-thruster Sci-Fi pixel jetpack strapped behind Clawd with dual flames & wings!"""
        # Mini swept stabilizer wings poking out on both sides
        painter.fillRect(QRectF(-0.8 * s, 2.2 * s, 2.2 * s, 1.4 * s), QColor("#EF4444"))
        painter.fillRect(QRectF(-0.2 * s, 3.4 * s, 1.8 * s, 1.0 * s), QColor("#94A3B8"))
        painter.fillRect(QRectF(12.6 * s, 2.2 * s, 2.2 * s, 1.4 * s), QColor("#EF4444"))
        painter.fillRect(QRectF(12.4 * s, 3.4 * s, 1.8 * s, 1.0 * s), QColor("#94A3B8"))

        # Center bridge & glowing cyan energy core peeking above/behind body
        painter.fillRect(QRectF(4.0 * s, 0.8 * s, 6.0 * s, 5.6 * s), QColor("#334155"))
        painter.fillRect(QRectF(5.5 * s, -0.5 * s, 3.0 * s, 1.4 * s), QColor("#475569"))
        painter.fillRect(QRectF(6.2 * s, -0.2 * s, 1.6 * s, 0.8 * s), QColor("#38BDF8"))

        # Left & right titanium thruster pods protruding past the bottom/sides of Clawd
        for tx in (1.2, 10.0):
            # Cylindrical metallic tank body + top cap + highlight + red stripe
            painter.fillRect(QRectF(tx * s, 0.8 * s, 2.8 * s, 6.4 * s), QColor("#64748B"))
            painter.fillRect(QRectF((tx + 0.3) * s, 0.8 * s, 0.8 * s, 6.4 * s), QColor("#CBD5E1"))
            painter.fillRect(QRectF((tx + 0.3) * s, 0.0 * s, 2.2 * s, 1.0 * s), QColor("#94A3B8"))
            painter.fillRect(QRectF(tx * s, 4.6 * s, 2.8 * s, 0.9 * s), QColor("#EF4444"))
            # Flared exhaust nozzle
            painter.fillRect(QRectF((tx - 0.2) * s, 7.0 * s, 3.2 * s, 1.5 * s), QColor("#1E293B"))
            painter.fillRect(QRectF((tx + 0.2) * s, 8.2 * s, 2.4 * s, 0.7 * s), QColor("#475569"))

        # Dual flickering plasma/jet flames (slightly offset phase so both jets feel alive!)
        for idx, fx in enumerate((1.5, 10.3)):
            flicker = 1.0 + 0.42 * math.sin(anim_t * 52.0 + idx * 2.1)
            flame_h = (2.4 if phase == "windup" else 5.2) * flicker
            # Outer fiery orange-red plume
            painter.fillRect(QRectF(fx * s, 8.8 * s, 2.2 * s, flame_h * s), ROCKET_FLAME_OUTER)
            # Mid bright yellow flame
            painter.fillRect(QRectF((fx + 0.35) * s, 8.8 * s, 1.5 * s, (flame_h * 0.72) * s), ROCKET_FLAME_INNER)
            # Hot white-cyan plasma core right at the nozzle exit
            painter.fillRect(QRectF((fx + 0.65) * s, 8.8 * s, 0.9 * s, (flame_h * 0.34) * s), QColor("#E0F2FE"))

    def _draw_parachute(self, painter: QPainter, s: float) -> None:
        # Strings connecting Clawd's raised hands to the canopy
        painter.save()
        painter.setPen(QPen(KITE_STRING, max(1.2, s * 0.45)))
        painter.drawLine(QPointF(1.0 * s, 0.5 * s), QPointF(-1.5 * s, -6.5 * s))
        painter.drawLine(QPointF(13.0 * s, 0.5 * s), QPointF(15.5 * s, -6.5 * s))
        painter.drawLine(QPointF(5.0 * s, 0.2 * s), QPointF(4.5 * s, -7.2 * s))
        painter.drawLine(QPointF(9.0 * s, 0.2 * s), QPointF(9.5 * s, -7.2 * s))
        painter.restore()
        # Colorful pixel parachute / kite canopy above Clawd
        painter.fillRect(QRectF(-2.0 * s, -8.8 * s, 4.5 * s, 2.4 * s), KITE_CANOPY_1)
        painter.fillRect(QRectF(2.5 * s, -10.0 * s, 4.5 * s, 3.2 * s), KITE_CANOPY_2)
        painter.fillRect(QRectF(7.0 * s, -10.0 * s, 4.5 * s, 3.2 * s), KITE_CANOPY_3)
        painter.fillRect(QRectF(11.5 * s, -8.8 * s, 4.5 * s, 2.4 * s), KITE_CANOPY_1)
        # Top cap
        painter.fillRect(QRectF(1.0 * s, -11.2 * s, 12.0 * s, 1.3 * s), KITE_CANOPY_2)

    def _draw_trail(
        self,
        painter: QPainter,
        trail_points: List[Tuple[float, float, float]],
        ox: int,
        oy: int,
        travel_style: str,
    ) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for px_x, px_y, age in trail_points:
            alpha = max(0.0, 1.0 - age / 0.55)
            if alpha <= 0.02:
                continue
            rad = self.scale * (1.2 + age * 3.8)
            color = QColor(SMOKE_COLOR)
            if travel_style == "rocket" and age < 0.12:
                color = QColor(ROCKET_FLAME_INNER)
            color.setAlphaF(alpha * 0.72)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(px_x - ox, px_y - oy), rad, rad)
        painter.restore()

    def _draw_hearts(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for i in range(2):
            phase = (anim_t * 1.6 + i * 0.5) % 1.0
            hx = cx + (i * 14 - 7) + math.sin(phase * 6.0) * 3.0
            hy = cy - phase * 22.0
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, hx, hy, "♥", self._font_emoji_10, CLAWD_HEART)
        painter.restore()

    def _draw_music_notes(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        notes = [("♪", QColor("#38BDF8")), ("♫", QColor("#F472B6")), ("♪", QColor("#FACC15"))]
        for i, (ch, col) in enumerate(notes):
            phase = (anim_t * 1.2 + i * 0.33) % 1.0
            nx = cx + (i - 1) * 16.0 + math.sin(phase * 6.2) * 5.0
            ny = cy - phase * 28.0
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, nx, ny, ch, self._font_sym_11, col)
        painter.restore()

    def _draw_code_sparks(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        tokens = ["</>", "{ }", "01"]
        for i, tok in enumerate(tokens):
            phase = (anim_t * 0.9 + i * 0.33) % 1.0
            tx = cx + (i - 1) * 18.0
            ty = cy - phase * 24.0
            col = QColor("#38BDF8") if i % 2 == 0 else QColor("#4ADE80")
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, tx - 8, ty, tok, self._font_cons_8, col)
        painter.restore()

    def _draw_sparkles(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        col = QColor("#FDE047")
        for i in range(4):
            ang = anim_t * 6.0 + i * (math.pi / 2.0)
            sx = cx + math.cos(ang) * 26.0
            sy = cy + math.sin(ang) * 20.0
            self._draw_glyph(painter, sx - 4, sy + 4, "✦", self._font_sym_11, col)
        painter.restore()

    def _draw_gaming_sparks(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        for i, (txt, col) in enumerate([("+100", QColor("#FACC15")), ("GG!", QColor("#4ADE80")), ("⚡", QColor("#38BDF8"))]):
            phase = (anim_t * 1.1 + i * 0.33) % 1.0
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, cx + (i - 1) * 18.0 - 8, cy - phase * 24.0, txt, self._font_cons_8, col)
        painter.restore()

    def _draw_magic_stars(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        cols = [QColor("#C084FC"), QColor("#FDE047"), QColor("#38BDF8")]
        for i in range(4):
            phase = (anim_t * 1.5 + i * 0.25) % 1.0
            ang = i * 1.3 + anim_t * 2.0
            mx = cx + math.cos(ang) * (8.0 + phase * 24.0)
            my = cy + math.sin(ang) * (6.0 + phase * 18.0) - phase * 12.0
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, mx, my, "★" if i % 2 == 0 else "✧", self._font_sym_10, cols[i % len(cols)])
        painter.restore()

    def _draw_confetti(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        cols = [QColor("#EC4899"), QColor("#FACC15"), QColor("#38BDF8"), QColor("#4ADE80"), QColor("#FB923C")]
        for i in range(8):
            phase = (anim_t * 1.1 + i * 0.17) % 1.0
            spread = (i - 3.5) * 9.0
            x_pos = cx + spread * (0.4 + phase * 0.9) + math.sin(phase * 8.0 + i) * 4.0
            y_pos = cy - 18.0 * (1.0 - (phase * 2.0 - 0.6) ** 2) + phase * 28.0
            c = QColor(cols[i % len(cols)])
            c.setAlphaF(max(0.0, 1.0 - phase))
            painter.fillRect(QRectF(x_pos, y_pos, 4.5, 4.5), c)
        painter.restore()

    def _draw_sweat(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        for side in (-1, 1):
            phase = (anim_t * 1.8 + (0.0 if side < 0 else 0.45)) % 1.0
            sx = cx + side * (16.0 + phase * 12.0)
            sy = cy + 2.0 - math.sin(phase * math.pi) * 10.0 + phase * 8.0
            c = QColor("#60A5FA")
            c.setAlphaF(max(0.0, 1.0 - phase))
            painter.fillRect(QRectF(sx, sy, 3.5, 5.0), c)
        painter.restore()

    def _draw_dizzy_stars(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        for i in range(3):
            ang = anim_t * 5.2 + i * (2.0 * math.pi / 3.0)
            sx = cx + math.cos(ang) * 20.0
            sy = cy + math.sin(ang) * 6.5
            col = QColor("#FACC15") if i % 2 == 0 else QColor("#38BDF8")
            self._draw_glyph(painter, sx - 4, sy + 4, "★" if i % 2 == 0 else "✦", self._font_sym_10, col)
        painter.restore()

    def _draw_zzz(self, painter: QPainter, cx: float, cy: float, anim_t: float) -> None:
        painter.save()
        col = QColor("#E2E8F0")
        for i, ch in enumerate(("z", "Z", "Z")):
            phase = (anim_t * 0.6 + i * 0.33) % 1.0
            zx = cx + phase * 14.0
            zy = cy - phase * 24.0
            painter.setOpacity(1.0 - phase)
            self._draw_glyph(painter, zx, zy, ch, self._font_cons_9, col)
        painter.restore()

    def _draw_exclamation(self, painter: QPainter, cx: float, cy: float) -> None:
        painter.save()
        painter.setFont(self._font_cons_13)
        painter.setPen(CLAWD_EXCLAIM)
        painter.drawText(QPointF(cx - 4, cy), "!")
        painter.restore()

    def draw_mortar_effects(
        self,
        painter: QPainter,
        shells: List[dict],
        explosions: List[dict],
        overlay_origin: Tuple[int, int],
    ) -> None:
        """Draw flying glowing mortar shells & colorful firework bursts when they hit the cursor!"""
        if not shells and not explosions:
            return
        ox, oy = overlay_origin
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Flying homing mini-rockets rotated along their velocity vector!
        for sh in shells:
            sx = sh["x"] - ox
            sy = sh["y"] - oy
            ang_deg = math.degrees(math.atan2(sh["vy"], sh["vx"]))
            painter.save()
            painter.translate(sx, sy)
            painter.rotate(ang_deg)
            painter.setPen(Qt.PenStyle.NoPen)
            # Flickering thruster flame at tail
            painter.setBrush(QColor("#F97316"))
            painter.drawEllipse(QPointF(-10.0, 0.0), 4.5, 2.8)
            painter.setBrush(QColor("#FEF08A"))
            painter.drawEllipse(QPointF(-8.0, 0.0), 2.6, 1.6)
            # Sleek pixel rocket body + red warhead nose cone + fins
            painter.setBrush(QColor("#E2E8F0"))
            painter.drawRoundedRect(QRectF(-6.0, -3.0, 10.0, 6.0), 2.0, 2.0)
            painter.setBrush(QColor("#EF4444"))
            painter.drawEllipse(QPointF(4.5, 0.0), 3.6, 3.0)
            painter.drawRect(QRectF(-6.5, -5.0, 3.0, 2.2))
            painter.drawRect(QRectF(-6.5, 2.8, 3.0, 2.2))
            painter.restore()

        # Colorful firework explosions!
        fw_colors = [
            QColor("#EF4444"),
            QColor("#FACC15"),
            QColor("#38BDF8"),
            QColor("#EC4899"),
            QColor("#4ADE80"),
            QColor("#FB923C"),
            QColor("#A78BFA"),
        ]
        for ex in explosions:
            p = min(1.0, ex["age"] / 0.72)
            fade = max(0.0, 1.0 - p)
            ex_x = ex["x"] - ox
            ex_y = ex["y"] - oy
            boost = 1.25 if ex.get("hit_mouse") else 0.95

            # Expanding firework shockwave ring
            ring_r = (8.0 + p * 44.0) * boost
            ring_col = QColor("#FDE047")
            ring_col.setAlphaF(fade * 0.75)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ring_col, max(1.0, 3.0 * fade)))
            painter.drawEllipse(QPointF(ex_x, ex_y), ring_r, ring_r)

            # Central flash on impact
            if p < 0.25:
                fc = QColor("#FFFBEB")
                fc.setAlphaF((1.0 - p / 0.25) * 0.9)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fc)
                painter.drawEllipse(QPointF(ex_x, ex_y), 14.0 * boost, 14.0 * boost)

            # 14 radiating colorful firework sparks with gravity droop!
            seed = ex.get("seed", 0.0)
            n_sparks = 14
            for i in range(n_sparks):
                ang = seed + i * (2.0 * math.pi / n_sparks)
                spd = (28.0 + (i % 3) * 16.0) * boost
                px_x = ex_x + math.cos(ang) * spd * p
                px_y = ex_y + math.sin(ang) * spd * p + 22.0 * p * p
                c = QColor(fw_colors[i % len(fw_colors)])
                c.setAlphaF(fade)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(c)
                rad = max(1.4, (4.2 - p * 2.4) * boost)
                painter.drawEllipse(QPointF(px_x, px_y), rad, rad)

        painter.restore()

    def draw_weather_fx(
        self,
        painter: QPainter,
        pet_x: float,
        pet_y: float,
        condition: str,
        is_night: bool,
        anim_t: float,
        overlay_origin: Tuple[int, int],
    ) -> None:
        """Draw a cute, subtle localized mini-weather aura right around Clawd (never full-screen!)."""
        ox, oy = overlay_origin
        cx = (pet_x - ox) + self.width / 2.0
        top_y = (pet_y - oy) - 18.0

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if condition == "rain":
            # Tiny soft raincloud floating gently above Clawd + 7 raindrops around Clawd
            drift = math.sin(anim_t * 1.8) * 5.0
            cloud_x = cx + drift
            cloud_y = top_y - 16.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(148, 163, 184, 175))
            painter.drawEllipse(QPointF(cloud_x - 12.0, cloud_y + 2.0), 10.0, 7.0)
            painter.drawEllipse(QPointF(cloud_x, cloud_y - 2.0), 12.0, 9.0)
            painter.drawEllipse(QPointF(cloud_x + 12.0, cloud_y + 2.0), 10.0, 7.0)
            painter.setPen(QPen(QColor(96, 165, 250, 175), 1.5))
            for i in range(7):
                phase = (anim_t * 2.2 + i * 0.27) % 1.0
                rx = cloud_x - 18.0 + i * 6.0 - phase * 6.0
                ry = cloud_y + 8.0 + phase * 42.0
                painter.drawLine(QPointF(rx, ry), QPointF(rx - 2.2, ry + 7.0))
        elif is_night:
            # Tiny crescent moon + 4 twinkling mini stars + 3 warm fireflies orbiting Clawd!
            mx = cx + 26.0
            my = top_y - 14.0 + math.sin(anim_t * 1.6) * 2.5
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(254, 240, 138, 210))
            painter.drawEllipse(QPointF(mx, my), 7.5, 7.5)
            painter.setBrush(QColor(15, 23, 42, 160))
            painter.drawEllipse(QPointF(mx + 3.2, my - 1.8), 6.2, 6.2)
            # 4 tiny twinkling stars around Clawd's upper halo
            star_offs = [(-28.0, -16.0), (-12.0, -26.0), (8.0, -24.0), (38.0, -4.0)]
            for i, (dx, dy) in enumerate(star_offs):
                tw = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(anim_t * (2.6 + i * 0.6) + i))
                painter.setBrush(QColor(254, 249, 195, int(210 * tw)))
                painter.drawEllipse(QPointF(cx + dx, top_y + dy), 1.8, 1.8)
            # 3 gentle golden fireflies drifting around Clawd
            for i in range(3):
                ang = anim_t * (1.2 + i * 0.35) + i * 2.1
                fx = cx + math.cos(ang) * (34.0 + i * 6.0)
                fy = (pet_y - oy) + self.height * 0.4 + math.sin(ang * 1.4) * 14.0
                glow = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(anim_t * 3.8 + i * 1.9))
                painter.setBrush(QColor(250, 204, 21, int(75 * glow)))
                painter.drawEllipse(QPointF(fx, fy), 5.5, 5.5)
                painter.setBrush(QColor(254, 240, 138, int(225 * glow)))
                painter.drawEllipse(QPointF(fx, fy), 2.0, 2.0)
        elif condition == "cloudy":
            # Soft little cloud drifting gently above Clawd
            drift = math.sin(anim_t * 1.4) * 6.0
            cloud_x = cx + 18.0 + drift
            cloud_y = top_y - 14.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(226, 232, 240, 165))
            painter.drawEllipse(QPointF(cloud_x - 10.0, cloud_y + 2.0), 8.5, 6.0)
            painter.drawEllipse(QPointF(cloud_x, cloud_y - 2.0), 10.5, 7.5)
            painter.drawEllipse(QPointF(cloud_x + 10.0, cloud_y + 2.0), 8.5, 6.0)
        else:
            # Sunny clear daytime: tiny warm golden sun peeking above-right of Clawd!
            sx = cx + 28.0
            sy = top_y - 16.0 + math.sin(anim_t * 1.7) * 2.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(253, 224, 71, 60))
            painter.drawEllipse(QPointF(sx, sy), 12.5, 12.5)
            painter.setBrush(QColor(250, 204, 21, 215))
            painter.drawEllipse(QPointF(sx, sy), 7.0, 7.0)
            painter.setPen(QPen(QColor(253, 224, 71, 195), 1.5))
            for i in range(8):
                ang = anim_t * 0.7 + i * (math.pi / 4.0)
                painter.drawLine(
                    QPointF(sx + math.cos(ang) * 9.0, sy + math.sin(ang) * 9.0),
                    QPointF(sx + math.cos(ang) * 12.5, sy + math.sin(ang) * 12.5),
                )

        painter.restore()
