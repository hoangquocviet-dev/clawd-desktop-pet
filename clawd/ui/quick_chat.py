"""Ô chat nhanh trên đầu Clawd."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRect, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget


class QuickChatPopup(QWidget):
    """Floating compact rounded input bar right above Clawd for instant Gemini Q&A & commands.
    Supports Up/Down arrow command history just like a terminal!"""

    submitted = Signal(str)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self._submitted_this_open: bool = False
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(304, 42)
        self._history: list[str] = []
        self._hist_idx: int = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 5, 6, 5)
        layout.setSpacing(6)

        self.input = QLineEdit(self)
        self.input.setPlaceholderText("Hỏi / ra lệnh Clawd... (Enter gửi, ↑↓ lịch sử)")
        self.input.setStyleSheet(
            "QLineEdit { background: #18181C; color: #F8FAFC; border: 1.5px solid #D97757; "
            "border-radius: 10px; padding: 4px 10px; font-size: 9pt; }"
        )
        self.input.returnPressed.connect(self._on_submit)
        self.input.installEventFilter(self)
        layout.addWidget(self.input)

        btn = QPushButton("Gửi", self)
        btn.setFixedWidth(44)
        btn.setStyleSheet(
            "QPushButton { background: #D97757; color: #141414; font-weight: bold; "
            "border: none; border-radius: 9px; padding: 5px 6px; font-size: 8.5pt; }"
            "QPushButton:hover { background: #E89274; }"
        )
        btn.clicked.connect(self._on_submit)
        layout.addWidget(btn)

    def open_at(self, anchor_x: int, anchor_y: int, screen_rect: QRect) -> None:
        x = max(screen_rect.left() + 8, min(screen_rect.right() - self.width() - 8, anchor_x - self.width() // 2))
        y = anchor_y - self.height() - 10
        if y < screen_rect.top() + 8:
            y = anchor_y + 40
        self.move(x, y)
        self.input.clear()
        self._hist_idx = len(self._history)
        self._submitted_this_open = False
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def eventFilter(self, watched, event) -> bool:
        if watched is self.input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Up and self._history:
                self._hist_idx = max(0, self._hist_idx - 1)
                self.input.setText(self._history[self._hist_idx])
                return True
            if key == Qt.Key.Key_Down and self._history:
                self._hist_idx = min(len(self._history), self._hist_idx + 1)
                self.input.setText(self._history[self._hist_idx] if self._hist_idx < len(self._history) else "")
                return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def changeEvent(self, event) -> None:
        # Auto-close cleanly when user clicks anywhere outside the quick-chat popup
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.hide()
        super().changeEvent(event)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if not self._submitted_this_open:
            self.cancelled.emit()

    def _on_submit(self) -> None:
        text = self.input.text().strip()
        if text:
            self._submitted_this_open = True
            self.hide()
            if not self._history or self._history[-1] != text:
                self._history.append(text)
                if len(self._history) > 15:
                    self._history.pop(0)
            self.submitted.emit(text)
        else:
            self.hide()
