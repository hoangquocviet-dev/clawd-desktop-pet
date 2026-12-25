"""Vẽ 12 mẫu diều."""

from __future__ import annotations

import math
from typing import Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


class KiteArt:
    """Vẽ 12 mẫu diều."""

    def draw_kite(
        self,
        painter: QPainter,
        *,
        pet_x: float,
        pet_y: float,
        pet_w: float,
        pet_h: float,
        facing: int,
        kite_pos: Tuple[float, float],
        kite_angle: float,
        kite_phase: str,
        anim_t: float,
        overlay_origin: Tuple[int, int] = (0, 0),
        kite_style: str = "classic",
    ) -> None:
        """Draw 1 of 6 vivid animated kites (classic, flute, delta, octopus, koi, butterfly)
        with curved string, wooden hand spool & live wind-waving tails!"""
        ox, oy = overlay_origin
        hx = (pet_x - ox) + (pet_w * 0.12 if facing >= 0 else pet_w * 0.88)
        hy = (pet_y - oy) + pet_h * 0.22
        kx = kite_pos[0] - ox
        ky = kite_pos[1] - oy

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rad = math.radians(kite_angle)
        cos_a, sin_a = math.cos(rad), math.sin(rad)

        def to_world(lx: float, ly: float) -> QPointF:
            return QPointF(kx + lx * cos_a - ly * sin_a, ky + lx * sin_a + ly * cos_a)

        bridle_knot = to_world(0.0, 3.0)

        # 1) Curved kite string (taut when running, sagging gently when hovering/falling)
        sag = 10.0 if kite_phase == "run_launch" else (24.0 if kite_phase == "hover_play" else 38.0)
        mid_x = (hx + bridle_knot.x()) * 0.5
        mid_y = (hy + bridle_knot.y()) * 0.5 + sag + math.sin(anim_t * 4.0) * 3.0
        str_path = QPainterPath(QPointF(hx, hy))
        str_path.quadTo(QPointF(mid_x, mid_y), bridle_knot)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(248, 250, 252, 220), 1.35))
        painter.drawPath(str_path)

        # Tiny wooden spool in Clawd's hand
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#B45309"))
        painter.drawRoundedRect(QRectF(hx - 2.8, hy - 2.8, 5.6, 5.6), 1.4, 1.4)

        tail_dir = -1.0 if facing >= 0 else 1.0

        def draw_ribbon(start_pt: QPointF, col: QColor, width: float = 2.6, length: float = 44.0, phase_off: float = 0.0) -> list[QPointF]:
            pts = [start_pt]
            steps = 8
            for i in range(1, steps + 1):
                frac = i / float(steps)
                wv = math.sin(anim_t * 6.8 - i * 0.85 + phase_off) * (2.5 + frac * 6.5)
                tx = start_pt.x() + tail_dir * (frac * length) + wv
                ty = start_pt.y() + frac * (length * 0.92) + math.cos(anim_t * 5.2 - i * 0.7 + phase_off) * 2.2
                pts.append(QPointF(tx, ty))
            rp = QPainterPath(pts[0])
            for i in range(1, len(pts) - 1):
                mp = QPointF((pts[i].x() + pts[i + 1].x()) * 0.5, (pts[i].y() + pts[i + 1].y()) * 0.5)
                rp.quadTo(pts[i], mp)
            rp.lineTo(pts[-1])
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(col, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(rp)
            return pts

        if kite_style == "flute":
            # 2. Vietnamese Flute Kite (Diều Sáo Trăng Khuyết)
            draw_ribbon(to_world(-7.0, 6.0), QColor("#EF4444"), width=2.8, length=48.0, phase_off=0.0)
            draw_ribbon(to_world(7.0, 6.0), QColor("#FACC15"), width=2.8, length=48.0, phase_off=1.3)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            wing = QPainterPath(QPointF(-28.0, 5.0))
            wing.cubicTo(QPointF(-16.0, -19.0), QPointF(16.0, -19.0), QPointF(28.0, 5.0))
            wing.cubicTo(QPointF(13.0, -3.5), QPointF(-13.0, -3.5), QPointF(-28.0, 5.0))
            painter.setPen(QPen(QColor("#78350F"), 1.4))
            painter.setBrush(QColor("#DC2626"))
            painter.drawPath(wing)
            inner = QPainterPath(QPointF(-19.5, 0.5))
            inner.cubicTo(QPointF(-10.0, -12.0), QPointF(10.0, -12.0), QPointF(19.5, 0.5))
            inner.cubicTo(QPointF(8.5, -4.5), QPointF(-8.5, -4.5), QPointF(-19.5, 0.5))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FACC15"))
            painter.drawPath(inner)
            # Mini bamboo flute mounted on the crescent spine!
            painter.setBrush(QColor("#D97706"))
            painter.setPen(QPen(QColor("#78350F"), 1.1))
            painter.drawRoundedRect(QRectF(-9.0, -16.0, 18.0, 4.8), 2.0, 2.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1E293B"))
            painter.drawEllipse(QPointF(-4.0, -13.6), 1.3, 1.3)
            painter.drawEllipse(QPointF(4.0, -13.6), 1.3, 1.3)
            painter.restore()

        elif kite_style == "delta":
            # 3. Sport Delta Kite
            draw_ribbon(to_world(-21.0, 11.0), QColor("#38BDF8"), width=2.0, length=42.0, phase_off=0.0)
            draw_ribbon(to_world(21.0, 11.0), QColor("#FB923C"), width=2.0, length=42.0, phase_off=1.5)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            body = QPainterPath(QPointF(0.0, -17.0))
            body.lineTo(QPointF(26.0, 12.0))
            body.lineTo(QPointF(7.0, 6.5))
            body.lineTo(QPointF(0.0, 12.0))
            body.lineTo(QPointF(-7.0, 6.5))
            body.lineTo(QPointF(-26.0, 12.0))
            body.closeSubpath()
            painter.setPen(QPen(QColor("#0F172A"), 1.4))
            painter.setBrush(QColor("#0284C7"))
            painter.drawPath(body)
            for pts, col in [
                ([QPointF(0, -17), QPointF(12.5, 7.5), QPointF(0, 12), QPointF(-12.5, 7.5)], "#38BDF8"),
                ([QPointF(0, -17), QPointF(5.8, 5.5), QPointF(0, 9.0), QPointF(-5.8, 5.5)], "#F8FAFC"),
                ([QPointF(0, -17), QPointF(3.0, -3.5), QPointF(0, -1.0), QPointF(-3.0, -3.5)], "#F97316"),
            ]:
                pa = QPainterPath(pts[0])
                for pt in pts[1:]:
                    pa.lineTo(pt)
                pa.closeSubpath()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(col))
                painter.drawPath(pa)
            painter.restore()

        elif kite_style == "octopus":
            # 4. Cute Octopus Soft Kite with 5 waving colorful tentacles!
            tcols = ["#F43F5E", "#FB923C", "#FACC15", "#34D399", "#A78BFA"]
            for i, col in enumerate(tcols):
                tx_local = -11.0 + i * 5.5
                draw_ribbon(to_world(tx_local, 6.0), QColor(col), width=2.6, length=46.0 + (i % 2) * 8.0, phase_off=i * 0.75)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            painter.setPen(QPen(QColor("#7C2D12"), 1.4))
            painter.setBrush(QColor("#FB7185"))
            painter.drawEllipse(QRectF(-15.0, -16.0, 30.0, 24.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FDA4AF"))
            painter.drawEllipse(QRectF(-9.5, -12.5, 9.5, 5.8))
            painter.setBrush(QColor("#0F172A"))
            painter.drawEllipse(QPointF(-5.2, -2.5), 2.5, 2.5)
            painter.drawEllipse(QPointF(5.2, -2.5), 2.5, 2.5)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(QPointF(-6.0, -3.3), 1.0, 1.0)
            painter.drawEllipse(QPointF(4.4, -3.3), 1.0, 1.0)
            painter.restore()

        elif kite_style == "koi":
            # 5. Japanese Koi Fish Windsock Kite (Koinobori)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            if facing < 0:
                painter.scale(-1.0, 1.0)
            wag = math.sin(anim_t * 7.5) * 4.5
            fin = QPainterPath(QPointF(-24.0, 2.0))
            fin.lineTo(QPointF(-42.0, -8.5 + wag))
            fin.quadTo(QPointF(-35.0, 3.0 + wag * 0.5), QPointF(-41.0, 15.0 + wag))
            fin.closeSubpath()
            painter.setPen(QPen(QColor("#7F1D1D"), 1.2))
            painter.setBrush(QColor("#EF4444"))
            painter.drawPath(fin)
            fish = QPainterPath(QPointF(19.0, -5.0))
            fish.cubicTo(QPointF(5.0, -13.5), QPointF(-13.0, -10.5), QPointF(-26.0, 2.0))
            fish.cubicTo(QPointF(-13.0, 13.5), QPointF(5.0, 12.5), QPointF(19.0, 5.0))
            fish.closeSubpath()
            painter.setBrush(QColor("#FEF2F2"))
            painter.setPen(QPen(QColor("#7F1D1D"), 1.35))
            painter.drawPath(fish)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#EF4444"))
            painter.drawEllipse(QRectF(-14.0, -6.5, 14.0, 12.0))
            painter.setBrush(QColor("#F59E0B"))
            painter.drawEllipse(QRectF(-2.0, -8.0, 10.0, 9.0))
            painter.setBrush(QColor("#EF4444"))
            painter.drawEllipse(QRectF(8.0, -5.5, 8.0, 10.0))
            painter.setBrush(QColor("#FACC15"))
            painter.setPen(QPen(QColor("#78350F"), 1.1))
            painter.drawEllipse(QPointF(19.0, 0.0), 2.6, 5.2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#0F172A"))
            painter.drawEllipse(QPointF(11.5, -2.2), 2.1, 2.1)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(QPointF(12.2, -2.8), 0.8, 0.8)
            painter.restore()

        elif kite_style == "butterfly":
            # 6. Vivid Butterfly Kite
            draw_ribbon(to_world(-5.5, 14.0), QColor("#FDE047"), width=1.8, length=42.0, phase_off=0.0)
            draw_ribbon(to_world(5.5, 14.0), QColor("#F9A8D4"), width=1.8, length=42.0, phase_off=1.4)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            flap = 0.88 + 0.12 * math.sin(anim_t * 9.0)
            for sign in (-1, 1):
                uw = QPainterPath(QPointF(0.0, -2.0))
                uw.cubicTo(QPointF(sign * 16.0 * flap, -22.0), QPointF(sign * 29.0 * flap, -9.0), QPointF(sign * 19.0 * flap, 3.5))
                uw.quadTo(QPointF(sign * 9.0 * flap, 4.5), QPointF(0.0, 2.0))
                painter.setPen(QPen(QColor("#4C1D95"), 1.25))
                painter.setBrush(QColor("#EC4899"))
                painter.drawPath(uw)
                lw = QPainterPath(QPointF(0.0, 2.0))
                lw.cubicTo(QPointF(sign * 19.0 * flap, 6.0), QPointF(sign * 17.0 * flap, 19.0), QPointF(sign * 4.5 * flap, 14.5))
                lw.lineTo(QPointF(0.0, 8.0))
                painter.setBrush(QColor("#A855F7"))
                painter.drawPath(lw)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#FDE047"))
                painter.drawEllipse(QPointF(sign * 13.5 * flap, -7.0), 3.1, 3.1)
                painter.drawEllipse(QPointF(sign * 9.0 * flap, 9.5), 2.0, 2.0)
            painter.setBrush(QColor("#1E1B4B"))
            painter.drawRoundedRect(QRectF(-2.0, -8.0, 4.0, 18.0), 2.0, 2.0)
            painter.setPen(QPen(QColor("#1E1B4B"), 1.2))
            painter.drawLine(QPointF(-1.2, -8.0), QPointF(-5.5, -13.5))
            painter.drawLine(QPointF(1.2, -8.0), QPointF(5.5, -13.5))
            painter.restore()

        elif kite_style == "dragon":
            # 7. Eastern Dragon Kite: fiery head + horns + 7 undulating circular body segments!
            seg_pts = draw_ribbon(to_world(0.0, 4.0), QColor("#FACC15"), width=1.6, length=62.0, phase_off=0.0)
            for idx, pt in enumerate(seg_pts[1:], start=1):
                rad_s = max(3.2, 8.2 - idx * 0.65)
                col = QColor("#EF4444") if idx % 2 == 1 else QColor("#F59E0B")
                painter.setPen(QPen(QColor("#FDE047"), 1.1))
                painter.setBrush(col)
                painter.drawEllipse(pt, rad_s, rad_s)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            # Dragon head + golden horns + bright eyes
            painter.setPen(QPen(QColor("#7F1D1D"), 1.3))
            painter.setBrush(QColor("#DC2626"))
            painter.drawEllipse(QRectF(-12.0, -11.0, 24.0, 20.0))
            painter.setPen(QPen(QColor("#FACC15"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(-6.0, -9.0), QPointF(-12.0, -18.0))
            painter.drawLine(QPointF(6.0, -9.0), QPointF(12.0, -18.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FEF08A"))
            painter.drawEllipse(QPointF(-4.5, -2.0), 2.6, 2.6)
            painter.drawEllipse(QPointF(4.5, -2.0), 2.6, 2.6)
            painter.setBrush(QColor("#0F172A"))
            painter.drawEllipse(QPointF(-4.5, -2.0), 1.2, 1.2)
            painter.drawEllipse(QPointF(4.5, -2.0), 1.2, 1.2)
            painter.restore()

        elif kite_style == "phoenix":
            # 8. Fire Phoenix Kite: sweeping golden-flame wings + 3 long fiery tail plumes!
            draw_ribbon(to_world(-4.0, 12.0), QColor("#EF4444"), width=2.4, length=56.0, phase_off=0.0)
            draw_ribbon(to_world(0.0, 14.0), QColor("#FACC15"), width=2.8, length=64.0, phase_off=0.9)
            draw_ribbon(to_world(4.0, 12.0), QColor("#F97316"), width=2.4, length=56.0, phase_off=1.8)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            flap = 0.90 + 0.10 * math.sin(anim_t * 8.0)
            for sign in (-1, 1):
                w1 = QPainterPath(QPointF(0.0, 2.0))
                w1.cubicTo(QPointF(sign * 14.0 * flap, -20.0), QPointF(sign * 32.0 * flap, -14.0), QPointF(sign * 28.0 * flap, 4.0))
                w1.quadTo(QPointF(sign * 14.0 * flap, 10.0), QPointF(0.0, 9.0))
                painter.setPen(QPen(QColor("#9A3412"), 1.2))
                painter.setBrush(QColor("#F97316"))
                painter.drawPath(w1)
                w2 = QPainterPath(QPointF(0.0, 3.0))
                w2.cubicTo(QPointF(sign * 11.0 * flap, -11.0), QPointF(sign * 22.0 * flap, -8.0), QPointF(sign * 19.0 * flap, 3.0))
                w2.closeSubpath()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#FDE047"))
                painter.drawPath(w2)
            # Phoenix crest & head
            painter.setBrush(QColor("#DC2626"))
            painter.drawEllipse(QRectF(-4.5, -13.0, 9.0, 22.0))
            painter.setBrush(QColor("#FACC15"))
            painter.drawPolygon([QPointF(0.0, -18.0), QPointF(-3.0, -11.0), QPointF(3.0, -11.0)])
            painter.restore()

        elif kite_style == "manta":
            # 9. Ocean Manta Ray Kite: sleek wide marine wings + long whip tail!
            draw_ribbon(to_world(0.0, 15.0), QColor("#1E3A8A"), width=2.2, length=58.0, phase_off=0.0)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            glide = 0.92 + 0.08 * math.sin(anim_t * 5.0)
            body = QPainterPath(QPointF(0.0, -12.0))
            body.cubicTo(QPointF(14.0 * glide, -14.0), QPointF(32.0 * glide, -2.0), QPointF(26.0 * glide, 8.0))
            body.quadTo(QPointF(10.0, 9.0), QPointF(0.0, 16.0))
            body.quadTo(QPointF(-10.0, 9.0), QPointF(-26.0 * glide, 8.0))
            body.cubicTo(QPointF(-32.0 * glide, -2.0), QPointF(-14.0 * glide, -14.0), QPointF(0.0, -12.0))
            painter.setPen(QPen(QColor("#0F172A"), 1.3))
            painter.setBrush(QColor("#1D4ED8"))
            painter.drawPath(body)
            # Bright cyan/white belly markings
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#38BDF8"))
            painter.drawEllipse(QRectF(-13.0, -4.0, 8.0, 4.5))
            painter.drawEllipse(QRectF(5.0, -4.0, 8.0, 4.5))
            painter.setBrush(QColor("#E0F2FE"))
            painter.drawEllipse(QRectF(-4.0, -9.0, 8.0, 15.0))
            painter.restore()

        elif kite_style == "rocket_kite":
            # 10. Space Rocket Kite: retro shuttle + porthole window + fiery ribbon exhaust!
            draw_ribbon(to_world(-3.0, 16.0), QColor("#F97316"), width=2.8, length=44.0, phase_off=0.0)
            draw_ribbon(to_world(0.0, 17.0), QColor("#FACC15"), width=3.2, length=50.0, phase_off=1.0)
            draw_ribbon(to_world(3.0, 16.0), QColor("#EF4444"), width=2.4, length=42.0, phase_off=2.0)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            # Side fins
            painter.setPen(QPen(QColor("#7F1D1D"), 1.2))
            painter.setBrush(QColor("#EF4444"))
            painter.drawPolygon([QPointF(-8.0, 4.0), QPointF(-17.0, 16.0), QPointF(-7.0, 14.0)])
            painter.drawPolygon([QPointF(8.0, 4.0), QPointF(17.0, 16.0), QPointF(7.0, 14.0)])
            # Rocket fuselage
            fuse = QPainterPath(QPointF(0.0, -20.0))
            fuse.cubicTo(QPointF(10.0, -8.0), QPointF(10.0, 8.0), QPointF(7.0, 16.0))
            fuse.lineTo(QPointF(-7.0, 16.0))
            fuse.cubicTo(QPointF(-10.0, 8.0), QPointF(-10.0, -8.0), QPointF(0.0, -20.0))
            painter.setPen(QPen(QColor("#1E293B"), 1.3))
            painter.setBrush(QColor("#F8FAFC"))
            painter.drawPath(fuse)
            # Red nose cone & blue porthole
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#EF4444"))
            painter.drawPolygon([QPointF(0.0, -20.0), QPointF(6.5, -10.0), QPointF(-6.5, -10.0)])
            painter.setPen(QPen(QColor("#475569"), 1.4))
            painter.setBrush(QColor("#38BDF8"))
            painter.drawEllipse(QPointF(0.0, -2.0), 4.2, 4.2)
            painter.restore()

        elif kite_style == "star":
            # 11. Smiling Shooting-Star Kite with triple pastel rainbow tail!
            draw_ribbon(to_world(-5.0, 12.0), QColor("#F472B6"), width=2.2, length=46.0, phase_off=0.0)
            draw_ribbon(to_world(0.0, 14.0), QColor("#FDE047"), width=2.6, length=52.0, phase_off=0.9)
            draw_ribbon(to_world(5.0, 12.0), QColor("#38BDF8"), width=2.2, length=46.0, phase_off=1.8)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            pts = []
            for i in range(10):
                ang = math.radians(-90 + i * 36)
                r = 18.0 if i % 2 == 0 else 8.2
                pts.append(QPointF(math.cos(ang) * r, math.sin(ang) * r))
            painter.setPen(QPen(QColor("#B45309"), 1.4))
            painter.setBrush(QColor("#FACC15"))
            painter.drawPolygon(pts)
            # Cute smiley face on the star!
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1E293B"))
            painter.drawEllipse(QPointF(-3.8, -1.5), 1.6, 1.6)
            painter.drawEllipse(QPointF(3.8, -1.5), 1.6, 1.6)
            painter.setBrush(QColor("#FB7185"))
            painter.drawEllipse(QPointF(-6.2, 1.0), 1.5, 1.0)
            painter.drawEllipse(QPointF(6.2, 1.0), 1.5, 1.0)
            painter.restore()

        elif kite_style == "rainbow_parafoil":
            # 12. Rainbow Soft Parafoil Kite (7 vivid stripes + 3 waving tails!)
            draw_ribbon(to_world(-13.0, 9.0), QColor("#EF4444"), width=2.3, length=48.0, phase_off=0.0)
            draw_ribbon(to_world(0.0, 10.0), QColor("#22C55E"), width=2.5, length=54.0, phase_off=1.0)
            draw_ribbon(to_world(13.0, 9.0), QColor("#3B82F6"), width=2.3, length=48.0, phase_off=2.0)
            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            stripes = ["#EF4444", "#F97316", "#FACC15", "#22C55E", "#38BDF8", "#6366F1", "#A855F7"]
            sw = 34.0 / len(stripes)
            for i, col in enumerate(stripes):
                sx = -17.0 + i * sw
                arch = -4.0 * math.sin((i + 0.5) / len(stripes) * math.pi)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(col))
                painter.drawRoundedRect(QRectF(sx, -10.0 + arch, sw + 0.6, 20.0), 1.8, 1.8)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#1E293B"), 1.3))
            painter.drawRoundedRect(QRectF(-17.0, -13.5, 34.0, 23.5), 5.0, 5.0)
            painter.restore()

        else:
            # 1. Classic Kite with butterfly ribbon bows & wing streamers
            left_w = to_world(-17.0, -3.5)
            right_w = to_world(17.0, -3.5)
            bot_w = to_world(0.0, 23.0)
            tail_pts = draw_ribbon(bot_w, QColor(241, 245, 249, 230), width=1.5, length=46.0, phase_off=0.0)
            bow_colors = [QColor("#F43F5E"), QColor("#FACC15"), QColor("#38BDF8"), QColor("#FB923C")]
            for idx, pt_i in enumerate((2, 4, 6, 8)):
                if pt_i < len(tail_pts):
                    pt = tail_pts[pt_i]
                    prev = tail_pts[pt_i - 1]
                    ang = math.degrees(math.atan2(pt.y() - prev.y(), pt.x() - prev.x()))
                    painter.save()
                    painter.translate(pt)
                    painter.rotate(ang)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(bow_colors[idx % len(bow_colors)])
                    bow = QPainterPath(QPointF(0.0, 0.0))
                    bow.lineTo(-4.2, -2.6); bow.lineTo(-4.2, 2.6); bow.closeSubpath()
                    bow.moveTo(0.0, 0.0); bow.lineTo(4.2, -2.6); bow.lineTo(4.2, 2.6); bow.closeSubpath()
                    painter.drawPath(bow)
                    painter.setBrush(QColor("#FFFBEB"))
                    painter.drawEllipse(QPointF(0.0, 0.0), 1.2, 1.2)
                    painter.restore()
            draw_ribbon(left_w, QColor("#FDE047"), width=1.3, length=18.0, phase_off=0.5)
            draw_ribbon(right_w, QColor("#FDA4AF"), width=1.3, length=18.0, phase_off=2.1)

            painter.save()
            painter.translate(kx, ky)
            painter.rotate(kite_angle)
            top_p = QPointF(0.0, -15.0)
            left_p = QPointF(-17.0, -3.5)
            right_p = QPointF(17.0, -3.5)
            bot_p = QPointF(0.0, 23.0)
            center_p = QPointF(0.0, -3.5)

            def make_panel(p1: QPointF, p2: QPointF, p3: QPointF, ctrl: QPointF) -> QPainterPath:
                pa = QPainterPath(p1)
                pa.lineTo(p2)
                pa.quadTo(ctrl, p3)
                pa.closeSubpath()
                return pa

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FBBF24"))
            painter.drawPath(make_panel(center_p, top_p, left_p, QPointF(-9.5, -11.5)))
            painter.setBrush(QColor("#F43F5E"))
            painter.drawPath(make_panel(center_p, top_p, right_p, QPointF(9.5, -11.5)))
            painter.setBrush(QColor("#38BDF8"))
            painter.drawPath(make_panel(center_p, left_p, bot_p, QPointF(-7.5, 9.5)))
            painter.setBrush(QColor("#FB923C"))
            painter.drawPath(make_panel(center_p, right_p, bot_p, QPointF(7.5, 9.5)))

            outline = QPainterPath(top_p)
            outline.quadTo(QPointF(9.5, -11.5), right_p)
            outline.quadTo(QPointF(7.5, 9.5), bot_p)
            outline.quadTo(QPointF(-7.5, 9.5), left_p)
            outline.quadTo(QPointF(-9.5, -11.5), top_p)
            outline.closeSubpath()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#1E293B"), 1.35))
            painter.drawPath(outline)
            painter.setPen(QPen(QColor("#78350F"), 1.2))
            painter.drawLine(top_p, bot_p)
            spar = QPainterPath(left_p)
            spar.quadTo(QPointF(0.0, -6.5), right_p)
            painter.drawPath(spar)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FFFBEB"))
            painter.drawEllipse(QPointF(0.0, -4.5), 2.3, 2.3)
            painter.restore()

        painter.restore()
