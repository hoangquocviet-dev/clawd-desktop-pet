"""Vẽ bong bóng thoại, thanh trạng thái, giấy nhớ."""

from __future__ import annotations

from typing import List, Tuple

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

from clawd.system.world import Rect


class PanelsArt:
    """Vẽ bong bóng thoại, thanh trạng thái, giấy nhớ."""

    def _draw_speech_bubble(
        self,
        painter: QPainter,
        anchor_x: float,
        anchor_y: float,
        text: str,
        canvas_size: Tuple[int, int],
    ) -> None:
        cached_txt, pix = self._speech_cache
        if cached_txt != text or pix is None:
            max_w = 250 if len(text) > 75 else 185
            text_rect = self._font_speech_fm.boundingRect(QRect(0, 0, max_w, 220), Qt.TextFlag.TextWordWrap, text)
            pad_x, pad_y = 7, 4
            bw = text_rect.width() + pad_x * 2
            bh = text_rect.height() + pad_y * 2
            pix = QPixmap(int(bw) + 4, int(bh) + 4)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setFont(self._font_speech)
            path = QPainterPath()
            path.addRoundedRect(QRectF(2.0, 2.0, bw, bh), 8.0, 8.0)
            p.setBrush(QColor(24, 24, 28, 228))
            p.setPen(QPen(QColor(217, 119, 87, 200), 1.2))
            p.drawPath(path)
            p.setPen(QColor("#F8FAFC"))
            p.drawText(
                QRectF(2.0 + pad_x, 2.0 + pad_y, text_rect.width() + 4, text_rect.height() + 4),
                Qt.TextFlag.TextWordWrap,
                text,
            )
            p.end()
            self._speech_cache = (text, pix)

        bw = pix.width() - 4
        bh = pix.height() - 4
        bx = anchor_x - bw / 2.0
        by = anchor_y - bh - 4
        bx = max(8.0, min(canvas_size[0] - bw - 8.0, bx))
        if by < 8.0:
            by = anchor_y + self.height + 12.0
        draw_x, draw_y = int(bx) - 2, int(by) - 2
        self.last_speech_rect = QRect(draw_x, draw_y, pix.width(), pix.height())
        painter.drawPixmap(draw_x, draw_y, pix)

    def get_status_hud_rect(
        self,
        primary_rect: Rect,
        overlay_origin: Tuple[int, int],
        custom_pos: Tuple[int, int] = (-1, -1),
        has_timer: bool = False,
    ) -> QRect:
        """Compact 4-bar status HUD (Lv/EXP + Ăn / Nước / Ngủ / Bướng + optional countdown) on Desktop."""
        ox, oy = overlay_origin
        w, h = 162, (120 if has_timer else 104)
        cx, cy = custom_pos
        if cx >= 0 and cy >= 0:
            wx = max(primary_rect.left + 6, min(primary_rect.right - w - 6, cx))
            wy = max(primary_rect.top + 6, min(primary_rect.bottom - h - 54, cy))
        else:
            wx = primary_rect.right - w - 12
            wy = primary_rect.top + 54
        return QRect(wx - ox, wy - oy, w, h)

    def draw_status_hud(
        self,
        painter: QPainter,
        primary_rect: Rect,
        overlay_origin: Tuple[int, int],
        hunger: float,
        thirst: float,
        energy: float,
        stubborn: float = 0.0,
        custom_pos: Tuple[int, int] = (-1, -1),
        level: int = 1,
        exp: int = 0,
        exp_need: int = 100,
        next_timer_text: str = "",
    ) -> None:
        """Draw sleek translucent status HUD (cached as QPixmap -> 50x faster blitting!)."""
        has_timer = bool(next_timer_text)
        rect = self.get_status_hud_rect(primary_rect, overlay_origin, custom_pos=custom_pos, has_timer=has_timer)
        key = (
            int(round(max(0.0, min(100.0, hunger)))),
            int(round(max(0.0, min(100.0, thirst)))),
            int(round(max(0.0, min(100.0, energy)))),
            int(round(max(0.0, min(100.0, stubborn)))),
            int(level),
            int(exp),
            int(exp_need),
            next_timer_text,
        )
        cached_key, pix = self._hud_cache
        if cached_key != key or pix is None:
            w, h = rect.width(), rect.height()
            pix = QPixmap(w + 4, h + 4)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            r0 = QRectF(2.0, 2.0, float(w), float(h))

            bg_path = QPainterPath()
            bg_path.addRoundedRect(r0, 10.0, 10.0)
            p.setBrush(QColor(20, 20, 25, 214))
            border_col = QColor(244, 63, 94, 220) if stubborn >= 80.0 else QColor(217, 119, 87, 175)
            p.setPen(QPen(border_col, 1.2))
            p.drawPath(bg_path)

            p.setFont(self._font_hud)

            # Top Level & EXP progress row
            exp_pct = max(0.0, min(1.0, float(exp) / max(1.0, float(exp_need))))
            p.setPen(QColor("#FDE047"))
            p.drawText(QRectF(9.0, 7.0, 36.0, 14.0), Qt.AlignmentFlag.AlignVCenter, f"Lv.{level}")
            bar_x = 46.0
            bar_w = float(w - 94)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 28))
            p.drawRoundedRect(QRectF(bar_x, 11.0, bar_w, 5.5), 2.5, 2.5)
            p.setBrush(QColor("#FACC15"))
            p.drawRoundedRect(QRectF(bar_x, 11.0, max(2.0, bar_w * exp_pct), 5.5), 2.5, 2.5)
            p.setPen(QColor("#FDE68A"))
            p.drawText(
                QRectF(bar_x + bar_w + 3.0, 7.0, 44.0, 14.0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                f"{int(exp)}/{int(exp_need)}",
            )

            rows = [
                ("Ăn", hunger, QColor("#FB923C"), False),
                ("Nước", thirst, QColor("#38BDF8"), False),
                ("Ngủ", energy, QColor("#A78BFA"), False),
                ("Bướng", stubborn, QColor("#F43F5E"), True),
            ]
            bar_h = 6.5

            for idx, (label, val, col, high_is_alert) in enumerate(rows):
                pct = max(0.0, min(100.0, val))
                ry = 28.0 + idx * 18.0

                is_alert = (pct >= 80.0) if high_is_alert else (pct < 25.0)
                p.setPen(QColor("#FDA4AF") if (high_is_alert and is_alert) else QColor("#E2E8F0"))
                p.drawText(QRectF(9.0, ry - 3.0, 36.0, 14.0), Qt.AlignmentFlag.AlignVCenter, label)

                track = QRectF(bar_x, ry + 1.0, bar_w, bar_h)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 28))
                p.drawRoundedRect(track, 3.0, 3.0)

                fill_col = QColor("#EF4444") if is_alert else col
                fill_w = 0.0 if (high_is_alert and pct < 1.0) else max(2.0, bar_w * (pct / 100.0))
                if fill_w > 0.0:
                    p.setBrush(fill_col)
                    p.drawRoundedRect(QRectF(bar_x, ry + 1.0, fill_w, bar_h), 3.0, 3.0)

                p.setPen(QColor("#FCA5A5") if is_alert else QColor("#CBD5E1"))
                p.drawText(
                    QRectF(bar_x + bar_w + 3.0, ry - 3.0, 44.0, 14.0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                    f"{int(round(pct))}%",
                )

            if has_timer:
                p.setPen(QColor("#38BDF8"))
                p.drawText(
                    QRectF(9.0, float(h) - 16.0, float(w - 14), 15.0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    f"Hẹn giờ: {next_timer_text}",
                )

            p.end()
            self._hud_cache = (key, pix)

        painter.drawPixmap(rect.left() - 2, rect.top() - 2, pix)

    def _note_origin(self, note: dict, overlay_origin: Tuple[int, int]) -> Tuple[int, int]:
        """Top-left corner of a note, kept on the screen even when it was saved on a bigger one."""
        x, y = float(note.get("x", 160)), float(note.get("y", 140))
        area = self.notes_area
        if area is not None:
            x = max(area.left + 8, min(area.right - 174, x))
            y = max(area.top + 8, min(area.bottom - 96, y))
        return int(x - overlay_origin[0]), int(y - overlay_origin[1])

    def get_sticky_note_rects(
        self, notes: List[dict], overlay_origin: Tuple[int, int]
    ) -> List[Tuple[str, QRect, QRect]]:
        """Return list of (note_id, card_local_rect, done_btn_local_rect) for Desktop Sticky Notes."""
        out: List[Tuple[str, QRect, QRect]] = []
        for n in notes:
            nid = str(n.get("id", ""))
            nx, ny = self._note_origin(n, overlay_origin)
            nw, nh = 166, 86
            card = QRect(nx, ny, nw, nh)
            done_btn = QRect(nx + nw - 24, ny + 3, 20, 18)
            out.append((nid, card, done_btn))
        return out

    def draw_sticky_notes(
        self,
        painter: QPainter,
        notes: List[dict],
        overlay_origin: Tuple[int, int],
    ) -> None:
        """Draw draggable yellow pixel Sticky Notes (cached per-note as QPixmap -> 60x faster!)."""
        if not notes:
            return
        nw, nh = 166, 86
        if len(self._note_cache) > 24:
            self._note_cache.clear()
        for n in notes:
            nx, ny = self._note_origin(n, overlay_origin)
            nid = str(n.get("id", ""))
            txt = str(n.get("text", ""))
            ckey = (nid, txt)
            pix = self._note_cache.get(ckey)
            if pix is None:
                pix = QPixmap(nw + 8, nh + 8)
                pix.fill(Qt.GlobalColor.transparent)
                p = QPainter(pix)
                p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                card = QRectF(2.0, 2.0, float(nw), float(nh))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(15, 23, 42, 75))
                p.drawRoundedRect(card.translated(3.0, 4.0), 7.0, 7.0)
                p.setBrush(QColor("#FEF08A"))
                p.setPen(QPen(QColor("#CA8A04"), 1.3))
                p.drawRoundedRect(card, 7.0, 7.0)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#FACC15"))
                p.drawRoundedRect(QRectF(3.0, 3.0, float(nw - 2), 21.0), 6.0, 6.0)
                p.setFont(self._font_hud)
                p.setPen(QColor("#713F12"))
                p.drawText(QRectF(10.0, 5.0, float(nw - 36), 17.0), Qt.AlignmentFlag.AlignVCenter, "Ghi chú Clawd")
                btn = QRectF(float(nw - 22), 5.0, 20.0, 17.0)
                p.setBrush(QColor("#22C55E"))
                p.drawRoundedRect(btn, 4.0, 4.0)
                p.setPen(QColor("#FFFFFF"))
                p.drawText(btn, Qt.AlignmentFlag.AlignCenter, "✓")
                p.setFont(self._font_speech)
                p.setPen(QColor("#1E293B"))
                p.drawText(
                    QRectF(10.0, 27.0, float(nw - 16), float(nh - 30)),
                    Qt.TextFlag.TextWordWrap,
                    txt,
                )
                p.end()
                self._note_cache[ckey] = pix
            painter.drawPixmap(nx - 2, ny - 2, pix)
