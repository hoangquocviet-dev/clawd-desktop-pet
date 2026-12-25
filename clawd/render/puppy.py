"""Vẽ cún con và cái đệm của nó."""

from __future__ import annotations

import math
from typing import Tuple

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QPainter

from clawd.system.world import Rect


class PuppyArt:
    """Vẽ cún con và cái đệm của nó."""

    def get_cat_bed_rect(
        self,
        primary_rect: Rect,
        taskbar_rect: Rect,
        overlay_origin: Tuple[int, int] = (0, 0),
    ) -> QRect:
        """Cozy pixel cat basket docked at far bottom-right above the Taskbar."""
        ox, oy = overlay_origin
        bw, bh = 42, 14
        return QRect(int(primary_rect.right - ox - bw - 6), int(taskbar_rect.top - oy - bh), bw, bh)

    def draw_cat_bed(
        self,
        painter: QPainter,
        bed_rect: QRect,
        is_sleeping: bool,
        anim_t: float,
    ) -> None:
        """Draw a cozy woven pixel cat basket with a soft pink-cream pillow at far bottom-right."""
        bx, by, bw, bh = bed_rect.left(), bed_rect.top(), bed_rect.width(), bed_rect.height()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # Soft inner cushion
        painter.fillRect(QRectF(bx + 4, by + 2, bw - 8, 6), QColor("#FCE7F3"))
        painter.fillRect(QRectF(bx + 6, by + 1, bw - 12, 3), QColor("#FBCFE8"))
        # Woven warm-brown cat basket rim & base
        painter.fillRect(QRectF(bx + 1, by + 6, bw - 2, 8), QColor("#92400E"))
        painter.fillRect(QRectF(bx, by + 4, 5, 10), QColor("#B45309"))
        painter.fillRect(QRectF(bx + bw - 5, by + 4, 5, 10), QColor("#B45309"))
        painter.fillRect(QRectF(bx + 3, by + 7, bw - 6, 2), QColor("#D97706"))
        painter.fillRect(QRectF(bx + 2, by + 12, bw - 4, 2), QColor("#78350F"))
        # Tiny gentle 'z' floating up above the sleeping kitten!
        if is_sleeping:
            ph = (anim_t * 0.7) % 1.0
            painter.setOpacity(1.0 - ph)
            self._draw_glyph(painter, bx + bw * 0.56 + ph * 6.0, by - 9.0 - ph * 14.0, "z", self._font_cons_8, QColor("#E2E8F0"))
        painter.restore()

    def draw_mini_cat(
        self,
        painter: QPainter,
        cat_x: float,
        cat_y: float,
        facing: int,
        state: str,
        anim_t: float,
        overlay_origin: Tuple[int, int],
    ) -> None:
        """Draw the adorable pixel puppy companion trotting with Clawd, vibing to music, playing volleyball, or sleeping!"""
        ox, oy = overlay_origin
        lx = cat_x - ox
        ly = cat_y - oy
        s = max(1.8, self.scale * 0.68)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.translate(lx + 11.0, ly + 10.0)
        if facing < 0:
            painter.scale(-1.0, 1.0)
        painter.translate(-5.5 * s, -5.0 * s)

        def px(gx: float, gy: float, gw: float, gh: float, col: QColor) -> None:
            painter.fillRect(QRectF(gx * s, gy * s, gw * s, gh * s), col)

        fur = QColor("#F59E0B")        # Warm golden-corgi coat
        fur_hi = QColor("#FBBF24")     # Lighter golden highlight
        cream = QColor("#FEF3C7")      # Soft cream belly / muzzle / paws
        ear_col = QColor("#92400E")    # Cute floppy brown puppy ears & back patch
        collar = QColor("#EF4444")     # Bright red puppy collar
        tag = QColor("#FDE047")        # Tiny gold collar tag
        tongue = QColor("#FB7185")     # Happy pink puppy tongue
        eye = QColor("#1E293B")        # Crisp dark eyes & puppy nose
        st = state.lower()

        if st == "sleep":
            # Curled up warm pixel puppy ball on the pink cushion!
            px(1.2, 4.4, 8.2, 4.3, fur)
            px(2.4, 6.9, 5.4, 1.8, cream)
            px(3.4, 4.4, 2.8, 1.9, ear_col)    # Cozy brown back spot
            # Resting head + snout + floppy draped ear
            px(1.0, 3.8, 4.4, 3.6, fur_hi)
            px(0.2, 5.4, 1.6, 1.7, cream)
            px(0.0, 5.4, 0.7, 0.8, eye)        # Tiny sleeping nose
            px(3.8, 4.3, 1.5, 2.6, ear_col)    # Floppy draped ear
            # Red collar peeking out
            px(4.9, 5.2, 0.9, 2.8, collar)
            # Closed peaceful eyes
            px(1.7, 5.2, 1.3, 0.5, eye)
            # Curled fluffy tail
            px(8.8, 6.4, 2.1, 1.3, cream)
            px(8.4, 5.8, 1.4, 1.2, fur)
        elif st == "music":
            # Cozy sitting puppy wearing tiny pink headphones, nodding slowly & vibing with closed-happy eyes!
            nod = math.sin(anim_t * 3.2) * 0.42
            wag = math.sin(anim_t * 5.2) * 0.8
            # Happily wagging puppy tail
            px(0.2, 4.4 + wag, 1.4, 2.4, fur)
            px(-0.4, 3.4 + wag, 1.2, 1.3, cream)
            # Relaxed sitting puppy body + cream chest + red collar
            px(1.5, 4.6, 6.2, 3.8, fur)
            px(2.7, 4.6, 2.4, 1.7, ear_col)
            px(5.4, 5.5, 2.3, 2.9, cream)
            px(5.8, 4.8, 2.1, 0.9, collar)
            px(7.4, 5.5, 0.8, 0.8, tag)
            # Gently nodding puppy head + protruding cream snout
            px(5.9, 1.9 + nod, 4.6, 4.0, fur_hi)
            px(9.9, 3.4 + nod, 1.7, 2.1, cream)
            px(11.0, 3.4 + nod, 0.8, 0.9, eye)   # Puppy nose
            # Floppy brown ears peeking beneath headphones
            px(5.4, 3.4 + nod, 1.3, 2.4, ear_col)
            # Adorable tiny pink-and-dark pixel headphones on the puppy!
            px(5.9, 1.2 + nod, 4.6, 0.85, QColor("#F472B6"))
            px(5.3, 1.9 + nod, 0.95, 2.2, QColor("#1E293B"))
            px(10.1, 1.9 + nod, 0.95, 2.2, QColor("#1E293B"))
            px(5.4, 2.2 + nod, 0.5, 1.5, QColor("#F472B6"))
            px(10.3, 2.2 + nod, 0.5, 1.5, QColor("#F472B6"))
            # Relaxed closed-happy chill eyes + soft blush!
            px(7.1, 3.3 + nod, 1.1, 0.45, eye)
            px(8.9, 3.3 + nod, 1.1, 0.45, eye)
            px(6.7, 4.2 + nod, 0.8, 0.5, tongue)
            # Tucked little white-cream paws
            px(2.2, 8.2, 1.3, 1.2, cream)
            px(6.4, 8.2, 1.3, 1.2, cream)
            # Tiny floating pink music note above puppy
            ph = (anim_t * 0.95) % 1.0
            painter.setOpacity(max(0.0, 1.0 - ph))
            self._draw_glyph(
                painter, (7.2 + math.sin(ph * 5.0) * 1.2) * s, (-0.8 - ph * 5.5) * s, "♪", self._font_cons_8, QColor("#F472B6")
            )
        else:
            is_walk = st == "walk"
            is_jump = st == "jump"
            is_play = st == "play"
            bob = -abs(math.sin(anim_t * 12.0)) * 0.65 if is_walk else (-0.8 if is_jump else 0.0)
            # Fast excited puppy tail wag!
            wag_spd = 16.0 if (is_walk or is_jump or is_play) else 9.0
            wag = math.sin(anim_t * wag_spd) * (1.1 if (is_jump or is_play) else 0.85)
            px(0.2, 3.4 + wag + bob, 1.4, 2.6, fur)
            px(-0.5, 2.4 + wag + bob, 1.2, 1.3, cream)
            # Puppy body + brown back patch + cream belly/chest + red collar
            px(1.5, 3.9 + bob, 6.4, 3.9, fur)
            px(2.6, 3.9 + bob, 2.6, 1.8, ear_col)
            px(2.6, 6.6 + bob, 4.8, 1.2, cream)
            px(6.4, 4.7 + bob, 1.6, 2.9, cream)
            px(6.1, 4.2 + bob, 2.0, 0.9, collar)
            px(7.6, 5.0 + bob, 0.8, 0.8, tag)
            # Puppy head + cute protruding snout + black nose
            px(6.0, 1.6 + bob, 4.5, 3.9, fur_hi)
            px(9.8, 3.0 + bob, 2.0, 2.1, cream)
            px(11.1, 3.0 + bob, 0.9, 0.95, eye)  # Crisp black puppy nose
            # Floppy brown ears (lift playfully when jumping/running!)
            ear_lift = -1.1 if is_jump else (math.sin(anim_t * 14.0) * 0.45 if is_walk else 0.0)
            px(5.3, 2.2 + bob + ear_lift, 1.5, 2.8, ear_col)
            px(9.3, 1.8 + bob + ear_lift * 0.6, 1.2, 2.0, ear_col)
            # Cute bright eyes + happy pink tongue when running/playing/jumping
            px(7.4, 2.8 + bob, 0.9, 1.0, eye)
            px(9.2, 2.8 + bob, 0.9, 1.0, eye)
            if is_walk or is_jump or is_play or math.sin(anim_t * 1.4) > 0.35:
                px(10.2, 5.0 + bob, 0.9, 0.95, tongue)
            # 4 tiny legs with white-cream paws
            for idx, lx_c in enumerate((2.0, 3.5, 5.5, 6.9)):
                lh = 2.0
                if is_jump:
                    lh = 1.5
                elif is_walk:
                    lh = 1.1 if math.sin(anim_t * 13.0 + idx * 1.6) > 0 else 2.2
                px(lx_c, 7.6 + bob, 1.0, lh, fur)
                px(lx_c, 7.6 + bob + max(0.4, lh - 0.7), 1.0, 0.7, cream)

        painter.restore()
