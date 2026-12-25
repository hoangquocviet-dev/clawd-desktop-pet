"""Cửa sổ Cài đặt."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from clawd.config import LIMITS, PetConfig


class SettingsDialog(QDialog):
    def __init__(self, cfg: PetConfig, ai_status: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Cài đặt Clawd Desktop Pet")
        self.setMinimumWidth(440)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)

        layout = QFormLayout(self)

        if ai_status:
            status_lbl = QLabel(ai_status)
            status_lbl.setWordWrap(True)
            layout.addRow("Trạng thái AI:", status_lbl)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["gemini", "openai_compatible", "local_only"])
        self.provider_combo.setCurrentText(cfg.ai_provider)
        layout.addRow("AI Provider:", self.provider_combo)

        self.api_key_edit = QLineEdit(cfg.ai_api_key)
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Để trống = tự dùng GEMINI_API_KEY / .env hoặc Local Smart Mode")
        layout.addRow("API Key (tuỳ chọn):", self.api_key_edit)

        self.model_edit = QLineEdit(cfg.ai_model)
        layout.addRow("Model:", self.model_edit)

        self.base_url_edit = QLineEdit(cfg.ai_base_url)
        layout.addRow("Base URL (OpenAI-compat):", self.base_url_edit)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(*LIMITS["ai_interval_sec"])
        self.interval_spin.setSuffix(" giây")
        self.interval_spin.setValue(cfg.ai_interval_sec)
        layout.addRow("Chu kỳ gọi AI:", self.interval_spin)

        self.vision_check = QCheckBox("Gửi ảnh màn hình thu nhỏ + tiêu đề cửa sổ cho AI (Vision)")
        self.vision_check.setChecked(cfg.ai_vision_screenshot)
        layout.addRow("", self.vision_check)

        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setRange(*LIMITS["pet_scale"])
        self.scale_spin.setSingleStep(0.2)
        self.scale_spin.setValue(cfg.pet_scale)
        layout.addRow("Kích thước Clawd:", self.scale_spin)

        self.speech_check = QCheckBox("Hiện bong bóng thoại")
        self.speech_check.setChecked(cfg.show_speech_bubbles)
        layout.addRow("", self.speech_check)

        self.speech_gap_spin = QSpinBox()
        self.speech_gap_spin.setRange(*LIMITS["speech_gap_sec"])
        self.speech_gap_spin.setSuffix(" giây")
        self.speech_gap_spin.setValue(cfg.speech_gap_sec)
        layout.addRow("Tự nói cách nhau ít nhất:", self.speech_gap_spin)

        self.icons_check = QCheckBox("Tương tác & trốn sau Desktop Icons")
        self.icons_check.setChecked(cfg.enable_desktop_icons)
        layout.addRow("", self.icons_check)

        self.hiding_check = QCheckBox("Cho phép trốn & ló đầu sau cửa sổ/popup")
        self.hiding_check.setChecked(cfg.enable_hiding)
        layout.addRow("", self.hiding_check)

        self.typing_check = QCheckBox("Đồng bộ gõ laptop theo nhịp gõ phím (không lưu phím)")
        self.typing_check.setChecked(cfg.enable_typing_sync)
        layout.addRow("", self.typing_check)

        self.pomo_check = QCheckBox("Nhắc nghỉ mắt & uống nước (Pomodoro nhẹ)")
        self.pomo_check.setChecked(cfg.enable_pomodoro)
        layout.addRow("", self.pomo_check)

        self.pomo_spin = QSpinBox()
        self.pomo_spin.setRange(*LIMITS["pomodoro_minutes"])
        self.pomo_spin.setSuffix(" phút")
        self.pomo_spin.setValue(cfg.pomodoro_minutes)
        layout.addRow("Chu kỳ nhắc nghỉ:", self.pomo_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _save_and_accept(self) -> None:
        self.cfg.ai_provider = self.provider_combo.currentText()
        self.cfg.ai_api_key = self.api_key_edit.text().strip()
        self.cfg.ai_model = self.model_edit.text().strip() or "gemini-2.5-flash"
        self.cfg.ai_base_url = self.base_url_edit.text().strip() or "https://api.openai.com/v1"
        self.cfg.ai_interval_sec = self.interval_spin.value()
        self.cfg.ai_vision_screenshot = self.vision_check.isChecked()
        self.cfg.pet_scale = self.scale_spin.value()
        self.cfg.show_speech_bubbles = self.speech_check.isChecked()
        self.cfg.speech_gap_sec = self.speech_gap_spin.value()
        self.cfg.enable_desktop_icons = self.icons_check.isChecked()
        self.cfg.enable_hiding = self.hiding_check.isChecked()
        self.cfg.enable_typing_sync = self.typing_check.isChecked()
        self.cfg.enable_pomodoro = self.pomo_check.isChecked()
        self.cfg.pomodoro_minutes = self.pomo_spin.value()
        self.cfg.save()
        self.accept()
