"""Vị trí các file dữ liệu và icon. Dữ liệu luôn nằm cạnh main.py hoặc cạnh ClawdPet.exe."""

from __future__ import annotations

import sys
from pathlib import Path

IS_FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parents[1]
BUNDLED_ICON_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) / "assets" / "icons"

CONFIG_PATH = APP_DIR / "config.json"
STATS_PATH = APP_DIR / "stats.json"
NOTES_PATH = APP_DIR / "sticky_notes.json"
REMINDERS_PATH = APP_DIR / "reminders.json"
LEARNED_PACK_PATH = APP_DIR / "learned_speech_pack.json"
PID_FILE = APP_DIR / ".clawd.pid"
CMD_FILE = APP_DIR / ".clawd.cmd"
