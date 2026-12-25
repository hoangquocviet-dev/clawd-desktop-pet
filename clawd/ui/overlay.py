"""Cửa sổ trong suốt phủ màn hình, nơi Clawd sống."""

from __future__ import annotations

import time
from typing import Optional, Tuple

from PySide6.QtCore import QPoint, QTimer, Qt, Signal
from PySide6.QtGui import QRegion
from PySide6.QtWidgets import QApplication, QInputDialog, QWidget

from clawd.ai.director import AIDirector
from clawd.brain.directive import AIDirective
from clawd.brain.pet_brain import PetBrain
from clawd.config import PetConfig
from clawd.render.renderer import ClawdRenderer
from clawd.system.audio_meter import SystemAudioMeter
from clawd.system.perception import Win32Perception
from clawd.system.typing_meter import TypingMeter
from clawd.system.uia_scanner import UIAScanner
from clawd.system.weather_service import WeatherService
from clawd.system.win32_api import assert_topmost, set_overlay_window_flags
from clawd.system.world import WorldSnapshot
from clawd.ui.chat_handlers import ChatHandlersMixin
from clawd.ui.frame_loop import FrameLoopMixin
from clawd.ui.mouse import MouseMixin
from clawd.ui.painting import PaintingMixin
from clawd.ui.quick_chat import QuickChatPopup
from clawd.ui.settings_dialog import SettingsDialog
from clawd.ui.status_hud import StatusHudWindow
from clawd.ui.tray_menu import TrayMenuMixin
from clawd.ui.visibility import VisibilityMixin
from clawd.ui.world_poller import _BackgroundWorldPoller


class PetOverlayWindow(ChatHandlersMixin, VisibilityMixin, FrameLoopMixin, PaintingMixin, MouseMixin, TrayMenuMixin, QWidget):
    directive_received = Signal(object)
    chat_directive_received = Signal(object)
    learned_pack_received = Signal(str, object)
    icons_made = Signal(bool)

    def __init__(self, cfg: PetConfig) -> None:
        super().__init__()
        self.cfg = cfg

        self.setWindowTitle("ClawdDesktopPetOverlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        screen = QApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen else 1.0
        self.perception = Win32Perception(own_hwnd=0, dpr=dpr)
        self.uia_scanner = UIAScanner(dpr=dpr)
        self.uia_scanner.start()
        self.typing_meter = TypingMeter()
        self.typing_meter.set_enabled(cfg.enable_typing_sync)
        self.typing_meter.start()
        self.world: WorldSnapshot = self.perception.poll(include_icons=cfg.enable_desktop_icons)
        self.world_poller = _BackgroundWorldPoller(self.perception, cfg)
        self.world_poller.start()
        self.audio_meter = SystemAudioMeter()
        self.audio_meter.set_enabled(cfg.enable_music_dance)
        self.audio_meter.start()
        self.weather_service = WeatherService()
        self.weather_service.start()
        self._last_vb_court_sig: Tuple[float, int, int] = (0.0, 0, 0)
        self._last_hud_sig: Optional[tuple] = None
        self._last_tray_sig: Optional[tuple] = None
        self._last_notes_sig: Optional[tuple] = None
        self._last_notes_region = QRegion()
        self._last_music_spot_sig: Optional[tuple] = None
        self._last_cat_pos: Tuple[int, int] = (-999, -999)

        # Span virtual desktop minus 1px at bottom edge so Windows Focus Assist NEVER mistakes
        # our transparent overlay for a full-screen game (keeps Discord/Zalo/Windows toasts working 100%!)
        vr = self.world.virtual_rect
        self._last_vrect = vr
        self.setGeometry(vr.left, vr.top, vr.width, max(100, vr.height - 1))

        self.renderer = ClawdRenderer(scale=cfg.pet_scale)
        self.brain = PetBrain(cfg, self.renderer.width, self.renderer.height)
        self.brain.dpr = dpr
        self.director = AIDirector(cfg, on_directive=self._emit_directive)
        self.director.on_learned_pack = lambda g, l: self.learned_pack_received.emit(g, l)
        self.directive_received.connect(self._apply_directive_on_ui)
        self.chat_directive_received.connect(self._on_chat_directive_on_ui)
        self.learned_pack_received.connect(self._on_learned_pack_on_ui)
        self.icons_made.connect(self._on_icons_made)

        self.quick_chat = QuickChatPopup()
        self.quick_chat.submitted.connect(self._on_quick_chat_submit)
        self.quick_chat.cancelled.connect(self._on_quick_chat_cancelled)
        self.hud_win = StatusHudWindow(self)

        self._click_through = True
        self._mouse_down = False
        self._pressed_on_pet = False
        self._press_pos: Optional[QPoint] = None
        self._did_drag = False
        self._dragging_hud = False
        self._hud_drag_offset: Tuple[int, int] = (0, 0)
        self._dragging_note_id: Optional[str] = None
        self._note_drag_offset: Tuple[int, int] = (0, 0)
        self._prev_dirty_region: Optional[QRegion] = None
        self._last_frame_ts = time.monotonic()
        self._frame_count: int = 0
        self._poll_skip_counter: int = 0
        refresh_hz = screen.refreshRate() if screen else 60.0
        self._active_interval: int = max(12, min(16, int(1000.0 / max(30.0, refresh_hz))))
        self._cur_frame_interval: int = self._active_interval
        self._prev_cursor_pos: Tuple[int, int] = (0, 0)
        self._cursor_vx: float = 0.0
        self._cursor_vy: float = 0.0
        self._prev_lmb_down: bool = False
        self._bone_wait_release: bool = False
        self._bone_drag_from_tray: bool = False
        self._ball_wait_release: bool = False
        self._ball_drag_from_tray: bool = False
        self._chat_typing_suppress_until: float = 0.0

        # High-precision timers (eliminates Windows 15.6ms CoarseTimer jitter!)
        self._frame_timer = QTimer(self)
        self._frame_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._frame_timer.timeout.connect(self._on_frame)
        self._frame_timer.start(self._active_interval)

        self._world_timer = QTimer(self)
        self._world_timer.timeout.connect(self._on_poll_world)
        self._world_timer.start(120)  # Lightweight snapshot swap from background poller

        self._topmost_timer = QTimer(self)
        self._topmost_timer.timeout.connect(self._ensure_topmost)
        self._topmost_timer.start(6000)  # Gentle re-assert so Discord/Windows toasts are never buried

        self._settings_dlg: Optional[SettingsDialog] = None
        self._note_dlg: Optional[QInputDialog] = None
        self._think_requested = False
        self._setup_tray()
        if cfg.load_warning:
            QTimer.singleShot(3000, self._show_config_warning)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        hwnd = int(self.winId())
        self.perception.own_hwnd = hwnd
        self.uia_scanner.own_hwnd = hwnd
        set_overlay_window_flags(hwnd, click_through=True)
        assert_topmost(hwnd)
        # Force a clean first paint of HUD, trays, music spot & sticky notes once window is shown
        self._last_hud_sig = None
        self._last_tray_sig = None
        self._last_notes_sig = None
        self._last_music_spot_sig = None

    def _ensure_topmost(self) -> None:
        if self.quick_chat.isVisible():
            return
        hwnd = int(self.winId())
        if hwnd:
            assert_topmost(hwnd)

    def _set_click_through(self, enabled: bool) -> None:
        if enabled == self._click_through:
            return
        self._click_through = enabled
        set_overlay_window_flags(int(self.winId()), click_through=enabled)

    def _emit_directive(self, directive: AIDirective) -> None:
        self.directive_received.emit(directive)

    def _apply_directive_on_ui(self, directive: AIDirective) -> None:
        self._tray.setToolTip(f"Clawd Desktop Pet — {self.director.last_status}")
        if self._think_requested:
            self._think_requested = False
            self.brain.allow_reply()
        self.brain.apply_ai_directive(directive, self.world)
