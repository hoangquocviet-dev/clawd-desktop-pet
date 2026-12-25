"""Vẽ chữ và ký hiệu nhỏ (♥ ♪ ★ z) từ ảnh đã lưu sẵn thay vì dựng lại font mỗi khung hình."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap

GLYPH_MARGIN = 5


class GlyphArt:
    """Vẽ chữ và ký hiệu nhỏ từ ảnh đã lưu sẵn."""

    def _draw_glyph(self, painter: QPainter, x: float, y: float, text: str, font: QFont, color: QColor) -> None:
        """Same result as painter.drawText(QPointF(x, y), text); font fallback for symbols costs ~10 ms per call."""
        ratio = painter.device().devicePixelRatioF()
        key = (text, id(font), color.rgba(), ratio)
        pix = self._glyph_cache.get(key)
        fm = self._glyph_metrics.get(id(font))
        if fm is None:
            fm = self._glyph_metrics[id(font)] = QFontMetricsF(font)
        ascent = math.ceil(fm.ascent()) + GLYPH_MARGIN
        if pix is None:
            width = math.ceil(fm.horizontalAdvance(text)) + GLYPH_MARGIN * 2
            height = ascent + math.ceil(fm.descent()) + GLYPH_MARGIN
            pix = QPixmap(math.ceil(width * ratio), math.ceil(height * ratio))
            pix.setDevicePixelRatio(ratio)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setFont(font)
            p.setPen(color)
            p.drawText(QPointF(GLYPH_MARGIN, ascent), text)
            p.end()
            self._glyph_cache[key] = pix
        painter.drawPixmap(QPointF(x - GLYPH_MARGIN, y - ascent), pix)
