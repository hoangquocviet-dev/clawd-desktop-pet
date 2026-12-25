"""Điểm khởi động chương trình."""

from __future__ import annotations

import ctypes
import os
import sys
import threading

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from clawd import paths
from clawd.config import PetConfig
from clawd.system.single_instance import _is_clawd_running, replace_existing_instances
from clawd.storage import flush_saves
from clawd.system.startup import ensure_desktop_furniture_shortcuts
from clawd.ui.overlay import PetOverlayWindow


def main() -> int:
    # Handle Desktop furniture icon double-clicks (--sleep / --water / --eat) via instant IPC!
    cmd_flag = None
    if "--sleep" in sys.argv:
        cmd_flag = "sleep"
    elif "--water" in sys.argv:
        cmd_flag = "water"
    elif "--eat" in sys.argv:
        cmd_flag = "eat"
    elif "--study" in sys.argv:
        cmd_flag = "study"

    if cmd_flag and _is_clawd_running():
        try:
            paths.CMD_FILE.write_text(cmd_flag, encoding="utf-8")
        except Exception:
            pass
        return 0

    replace_existing_instances()
    if getattr(sys, "frozen", False):
        threading.Thread(target=ensure_desktop_furniture_shortcuts, args=(True,), daemon=True).start()

    # Enable 1ms Windows multimedia timer resolution for ultra-smooth 60-80fps frame pacing!
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    cfg = PetConfig.load()
    overlay = PetOverlayWindow(cfg)
    app.aboutToQuit.connect(overlay.world_poller.stop)
    app.aboutToQuit.connect(overlay.audio_meter.stop)
    app.aboutToQuit.connect(overlay.weather_service.stop)
    app.aboutToQuit.connect(overlay.uia_scanner.stop)
    app.aboutToQuit.connect(overlay.typing_meter.stop)
    app.aboutToQuit.connect(overlay.brain.save_stats)
    app.aboutToQuit.connect(flush_saves)
    overlay.show()
    if cmd_flag == "sleep":
        QTimer.singleShot(350, lambda: overlay.brain.go_to_sleep_bed(overlay.world, duration=None, say_line=True))
    elif cmd_flag == "water":
        QTimer.singleShot(350, lambda: overlay.brain.go_to_water_icon(overlay.world, duration=15.0, say_line=True))
    elif cmd_flag == "eat":
        QTimer.singleShot(350, lambda: overlay.brain.go_to_dining_icon(overlay.world, duration=18.0, say_line=True))
    elif cmd_flag == "study":
        QTimer.singleShot(350, lambda: overlay.brain.go_to_study_icon(overlay.world, duration=16.0, say_line=True))
    rc = app.exec()
    try:
        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass
    try:
        if paths.PID_FILE.exists() and paths.PID_FILE.read_text(encoding="utf-8").split()[:1] == [str(os.getpid())]:
            paths.PID_FILE.unlink(missing_ok=True)
    except Exception:
        pass
    return rc
