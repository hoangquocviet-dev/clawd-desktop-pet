"""Menu chuột phải và khay hệ thống."""

from __future__ import annotations

import threading

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QMenu, QSystemTrayIcon

from clawd.ai.personas import STUDY_PERSONAS
from clawd.render.palette import CLAWD_EYE, CLAWD_MAIN
from clawd.system.startup import (
    ensure_desktop_furniture_shortcuts,
    is_autostart_enabled,
    set_autostart_enabled,
)
from clawd.ui.settings_dialog import SettingsDialog


def make_clawd_tray_icon() -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.fillRect(QRect(6, 5, 20, 14), CLAWD_MAIN)
    p.fillRect(QRect(2, 9, 4, 5), CLAWD_MAIN)
    p.fillRect(QRect(26, 9, 4, 5), CLAWD_MAIN)
    # 4 legs
    for lx in (7, 11, 18, 22):
        p.fillRect(QRect(lx, 19, 3, 7), CLAWD_MAIN)
    # eyes
    p.fillRect(QRect(10, 9, 3, 3), CLAWD_EYE)
    p.fillRect(QRect(19, 9, 3, 3), CLAWD_EYE)
    p.end()
    return QIcon(pix)


class TrayMenuMixin:
    """Menu chuột phải và khay hệ thống."""

    # ------------------------------------------------------------------
    # SYSTEM TRAY MENU & SETTINGS
    # ------------------------------------------------------------------
    def _setup_tray(self) -> None:
        self._tray = QSystemTrayIcon(make_clawd_tray_icon(), self)
        self._tray.setToolTip("Clawd Desktop Pet — Đang hoạt động")

        menu = QMenu()

        act_chat = QAction("Chat nhanh với Clawd... (hoặc nhấp đúp Clawd)", self)
        act_chat.triggered.connect(self._open_quick_chat)
        menu.addAction(act_chat)

        persona_menu = menu.addMenu("Đổi phong cách nói chuyện (20 kiểu)...")
        act_rand_persona = QAction("Học ngẫu nhiên phong cách mới ngay", self)
        act_rand_persona.triggered.connect(lambda: self._switch_persona(None))
        persona_menu.addAction(act_rand_persona)
        persona_menu.addSeparator()
        for p_name in STUDY_PERSONAS:
            pa = QAction(p_name, self)
            pa.triggered.connect(lambda _=False, pn=p_name: self._switch_persona(pn))
            persona_menu.addAction(pa)

        kite_menu = menu.addMenu("Thả diều (12 mẫu đẹp)...")
        kite_items = [
            ("Ngẫu nhiên 1 trong 12 mẫu", None),
            ("1. Diều Cánh Thoi Cổ Điển", "classic"),
            ("2. Diều Sáo Trăng Khuyết VN", "flute"),
            ("3. Diều Delta Thể Thao", "delta"),
            ("4. Diều Bạch Tuộc Mềm", "octopus"),
            ("5. Diều Cá Chép Koi", "koi"),
            ("6. Diều Bướm Rực Rỡ", "butterfly"),
            ("7. Diều Rồng Á Đông", "dragon"),
            ("8. Diều Phượng Hoàng Lửa", "phoenix"),
            ("9. Diều Cá Đuối Đại Dương", "manta"),
            ("10. Diều Tên Lửa Vũ Trụ", "rocket_kite"),
            ("11. Diều Ngôi Sao Cười", "star"),
            ("12. Diều Dù Cầu Vồng 7 Sắc", "rainbow_parafoil"),
        ]
        for k_label, k_code in kite_items:
            ka = QAction(k_label, self)
            ka.triggered.connect(lambda _=False, kc=k_code: self.brain.start_kite_flying(self.world, style=kc))
            kite_menu.addAction(ka)

        tricks_menu = menu.addMenu("Làm trò ngay (19 trò)...")
        tricks = [
            ("Thả diều chạy dọc màn hình", "KITE_FLYING"),
            ("Gõ laptop cùng bạn", "CODE_LAPTOP"),
            ("Lướt ván trượt vèo vèo", "SKATEBOARD"),
            ("Ngồi câu cá thả phao", "FISHING"),
            ("Cầm tay cầm cày game", "GAMING"),
            ("Đeo tai nghe chill lo-fi", "HEADPHONES"),
            ("Phù thủy bắn phép ★", "WIZARD"),
            ("Che ô dưới mây mưa tí hon", "RAIN_CLOUD"),
            ("Nâng tạ tập gym", "WORKOUT"),
            ("Đeo kính râm siêu ngầu", "SUNGLASSES"),
            ("Đọc sách chăm chú", "READING"),
            ("Tiệc tùng bắn pháo giấy", "PARTY"),
            ("Nhâm nhi cà phê nóng", "COFFEE"),
            ("Nhảy múa quẩy nhạc", "DANCE"),
            ("Nhào lộn 360°", "BACKFLIP"),
            ("Gặm bánh quy", "SNACK"),
            ("Soi kính lúp tìm bug", "CURIOUS_SCAN"),
            ("Vươn vai thể dục", "STRETCH"),
            ("Ngủ trưa (gối + Zzz)", "SLEEP"),
        ]
        for label, act_code in tricks:
            a = QAction(label, self)
            a.triggered.connect(lambda _=False, c=act_code: self.brain.trigger_activity(c, self.world))
            tricks_menu.addAction(a)

        act_note = QAction("Dán giấy nhớ lên Desktop...", self)
        act_note.triggered.connect(self._prompt_add_sticky_note)
        menu.addAction(act_note)

        act_hide = QAction("Chơi trốn tìm ngay (Núp & ló đầu)", self)
        act_hide.triggered.connect(lambda: self.brain.force_hide_now(self.world))
        menu.addAction(act_hide)

        act_think = QAction("Gọi AI suy nghĩ ngay", self)
        act_think.triggered.connect(self._think_now)
        menu.addAction(act_think)

        act_pomo = QAction("Nhắc nghỉ mắt & uống nước ngay (Pomodoro)", self)
        act_pomo.triggered.connect(lambda: self.brain.trigger_pomodoro_break(self.world))
        menu.addAction(act_pomo)

        act_bed = QAction("Về giường ngủ ngay (Clawd Bed)", self)
        act_bed.triggered.connect(lambda: self.brain.go_to_sleep_bed(self.world, duration=None, say_line=True))
        menu.addAction(act_bed)

        act_water = QAction("Ra cây nước uống nước (Clawd Water)", self)
        act_water.triggered.connect(lambda: self.brain.go_to_water_icon(self.world, duration=15.0, say_line=True))
        menu.addAction(act_water)

        act_eat = QAction("Qua bàn ăn cơm (Clawd Dining)", self)
        act_eat.triggered.connect(lambda: self.brain.go_to_dining_icon(self.world, duration=18.0, say_line=True))
        menu.addAction(act_eat)

        act_study = QAction("Bay tới bàn học bài (Clawd Study)", self)
        act_study.triggered.connect(lambda: self.brain.go_to_study_icon(self.world, duration=16.0, say_line=True))
        menu.addAction(act_study)

        self._act_make_icons = QAction("Tạo 4 icon trên Desktop (Giường/Nước/Ăn/Học)", self)
        self._act_make_icons.triggered.connect(self._make_furniture_icons)
        menu.addAction(self._act_make_icons)

        act_desk = QAction("Về bàn làm việc (trên nút Win)", self)
        act_desk.triggered.connect(lambda: self.brain.go_to_work_desk(self.world, say_line=True))
        menu.addAction(act_desk)

        act_music_spot = QAction("Ra góc nghe nhạc (trên nút ^)", self)
        act_music_spot.triggered.connect(lambda: self.brain.go_to_music_spot(self.world, say_line=True))
        menu.addAction(act_music_spot)

        act_home = QAction("Về thanh Taskbar", self)
        act_home.triggered.connect(lambda: self.brain.return_to_taskbar(self.world))
        menu.addAction(act_home)

        menu.addSeparator()

        self._act_hud = QAction("Hiện thanh trạng thái (Lv/Ăn/Nước/Ngủ)", self, checkable=True)
        self._act_hud.setChecked(self.cfg.show_status_hud)
        self._act_hud.toggled.connect(self._toggle_hud)
        menu.addAction(self._act_hud)

        self._act_music = QAction("Nhảy theo nhạc hệ thống (Equalizer)", self, checkable=True)
        self._act_music.setChecked(self.cfg.enable_music_dance)
        self._act_music.toggled.connect(lambda c: self._toggle_cfg_flag("enable_music_dance", c))
        menu.addAction(self._act_music)

        self._act_weather = QAction("Hiệu ứng thời tiết quanh Clawd (Nắng/Mưa/Đêm)", self, checkable=True)
        self._act_weather.setChecked(self.cfg.enable_weather_fx)
        self._act_weather.toggled.connect(lambda c: self._toggle_cfg_flag("enable_weather_fx", c))
        menu.addAction(self._act_weather)

        self._act_cat = QAction("Bạn nhỏ Cún con đi cùng", self, checkable=True)
        self._act_cat.setChecked(self.cfg.enable_mini_cat)
        self._act_cat.toggled.connect(lambda c: self._toggle_cfg_flag("enable_mini_cat", c))
        menu.addAction(self._act_cat)

        self._act_acc = QAction("Hiện phụ kiện mở khóa theo Level", self, checkable=True)
        self._act_acc.setChecked(self.cfg.show_accessories)
        self._act_acc.toggled.connect(lambda c: self._toggle_cfg_flag("show_accessories", c))
        menu.addAction(self._act_acc)

        self._act_focus = QAction("Chế độ Tập trung (Nép góc)", self, checkable=True)
        self._act_focus.setChecked(self.cfg.focus_mode)
        self._act_focus.toggled.connect(self._toggle_focus_mode)
        menu.addAction(self._act_focus)

        self._act_ai = QAction("Bật AI Director", self, checkable=True)
        self._act_ai.setChecked(self.cfg.ai_enabled)
        self._act_ai.toggled.connect(self._toggle_ai)
        menu.addAction(self._act_ai)

        self._act_vision = QAction("AI Vision (gửi ảnh màn hình + tiêu đề cửa sổ)", self, checkable=True)
        self._act_vision.setChecked(self.cfg.ai_vision_screenshot)
        self._act_vision.toggled.connect(self._toggle_vision)
        menu.addAction(self._act_vision)

        self._act_autostart = QAction("Khởi động cùng Windows", self, checkable=True)
        self._act_autostart.setChecked(is_autostart_enabled())
        self._act_autostart.toggled.connect(self._toggle_autostart)
        menu.addAction(self._act_autostart)

        menu.addSeparator()

        act_settings = QAction("Cài đặt AI & Pet...", self)
        act_settings.triggered.connect(self._open_settings)
        menu.addAction(act_settings)

        act_debug = QAction("Xem trạng thái Debug (UI & AI)", self)
        act_debug.triggered.connect(self._show_debug_status)
        menu.addAction(act_debug)

        act_quit = QAction("Thoát Clawd", self)
        act_quit.triggered.connect(QApplication.instance().quit)
        menu.addAction(act_quit)

        self._tray_menu = menu
        self._tray.setContextMenu(menu)
        self._tray.show()

    def _toggle_cfg_flag(self, attr: str, checked: bool) -> None:
        setattr(self.cfg, attr, checked)
        if attr == "enable_music_dance":
            self.audio_meter.set_enabled(checked)
        self.cfg.save()
        self._prev_dirty_region = None
        self.update()

    def _toggle_autostart(self, checked: bool) -> None:
        if set_autostart_enabled(checked):
            return
        self._act_autostart.blockSignals(True)
        self._act_autostart.setChecked(not checked)
        self._act_autostart.blockSignals(False)
        self.brain.say("Windows không cho đổi mục Khởi động cùng Windows, bạn thử lại sau nha!", 5.0, from_ai=True)

    def _think_now(self) -> None:
        if self.cfg.focus_mode:
            line = "Đang ở Chế độ Tập trung, bạn tắt đi rồi gọi tui nghĩ nha!"
        elif not self.cfg.ai_enabled:
            line = "AI đang tắt, bạn chọn 'Bật AI Director' trong menu rồi gọi lại nha!"
        elif self.director.maybe_think(self.world, force=True):
            self._think_requested = True
            line = "Để tui nghĩ xíu nha~"
        else:
            line = "Tui đang nghĩ dở rồi, đợi xíu nha!"
        self.brain.say(line, 4.0, from_ai=True)

    def _make_furniture_icons(self) -> None:
        self._act_make_icons.setEnabled(False)
        self.brain.say("Đang tạo icon, đợi tui chút xíu nha~", 4.0, from_ai=True)
        threading.Thread(
            target=lambda: self.icons_made.emit(bool(ensure_desktop_furniture_shortcuts(force_update=True))),
            daemon=True,
        ).start()

    def _on_icons_made(self, ok: bool) -> None:
        self._act_make_icons.setEnabled(True)
        if ok:
            self.brain.say("Đã tạo đủ 4 icon ngoài Desktop rồi nha!", 3.2, from_ai=True)
        else:
            self.brain.say("Chưa tạo được đủ 4 icon, bạn thử lại giúp tui nha!", 5.0, from_ai=True)

    def _show_config_warning(self) -> None:
        self._tray.showMessage("Clawd", self.cfg.load_warning, QSystemTrayIcon.MessageIcon.Warning, 10000)

    def _prompt_add_sticky_note(self) -> None:
        if self._note_dlg is not None:
            self._note_dlg.raise_()
            self._note_dlg.activateWindow()
            return
        if self.brain.notes_full():
            return
        dlg = self._note_dlg = QInputDialog(self)
        dlg.setWindowTitle("Dán giấy nhớ Clawd")
        dlg.setLabelText("Nội dung ghi chú dán lên Desktop:")
        try:
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.textValue().strip():
                self.brain.add_sticky_note(dlg.textValue().strip(), self.world)
        finally:
            self._note_dlg = None
            dlg.deleteLater()

    def _toggle_hud(self, checked: bool) -> None:
        self.cfg.show_status_hud = checked
        self.cfg.save()
        self._prev_dirty_region = None
        self.update()

    def _toggle_focus_mode(self, checked: bool) -> None:
        self.cfg.focus_mode = checked
        self.cfg.save()

    def _toggle_ai(self, checked: bool) -> None:
        self.cfg.ai_enabled = checked
        self.cfg.save()

    def _toggle_vision(self, checked: bool) -> None:
        self.cfg.ai_vision_screenshot = checked
        if self._settings_dlg is not None:
            self._settings_dlg.vision_check.setChecked(checked)
        self.cfg.save()

    def _show_debug_status(self) -> None:
        fg = self.world.foreground_window
        ui_names = [u.title for u in self.world.ui_elements[:5]]
        att = self.world.find_by_id(self.brain.attached_obj_id) if self.brain.attached_obj_id else None
        standing = f"{att.kind}:{att.title} {att.rect.to_tuple()}" if att else "Taskbar / Free"
        msg = (
            f"App: {fg.title if fg else 'None'} | State: {self.brain.state}\n"
            f"Đang đứng trên: {standing}\n"
            f"Win:{len(self.world.windows)} Pop:{len(self.world.popups)} "
            f"Icon:{len(self.world.desktop_icons)} UI:{len(self.world.ui_elements)}\n"
            f"UI mẫu: {', '.join(ui_names) if ui_names else '(chưa có)'}\n"
            f"AI: {self.director.last_status}"
        )
        self._tray.showMessage("Clawd Debug", msg, QSystemTrayIcon.MessageIcon.Information, 7000)

    def _open_settings(self) -> None:
        if self._settings_dlg is not None:
            self._settings_dlg.raise_()
            self._settings_dlg.activateWindow()
            return
        dlg = self._settings_dlg = SettingsDialog(self.cfg, ai_status=self.director.last_status)
        try:
            accepted = dlg.exec() == QDialog.DialogCode.Accepted
        finally:
            self._settings_dlg = None
        if accepted:
            self.renderer.scale = self.cfg.pet_scale
            self.brain.set_size(self.renderer.width, self.renderer.height)
            self.typing_meter.set_enabled(self.cfg.enable_typing_sync)
            self._act_ai.setChecked(self.cfg.ai_enabled)
            self._act_vision.setChecked(self.cfg.ai_vision_screenshot)
