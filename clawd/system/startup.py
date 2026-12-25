"""Khởi động cùng Windows và tạo 4 icon Desktop."""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import sys
import winreg
from ctypes import wintypes
from pathlib import Path

from clawd import paths


RUN_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_NAME = "ClawdDesktopPet"
CSIDL_DESKTOPDIRECTORY = 0x10


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, RUN_REG_NAME)
            return True
    except OSError:
        return False


def set_autostart_enabled(enabled: bool) -> bool:
    """Returns whether Windows accepted the change."""
    if getattr(sys, "frozen", False):
        cmd = f'"{Path(sys.executable).resolve()}"'
    else:
        app_dir = paths.APP_DIR
        pythonw = app_dir / ".venv" / "Scripts" / "pythonw.exe"
        script = app_dir / "main.py"
        cmd = f'"{pythonw}" "{script}"'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, RUN_REG_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, RUN_REG_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def _desktop_dir() -> Path:
    """Real Desktop folder, also when it was moved (OneDrive, another drive)."""
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_DESKTOPDIRECTORY, None, 0, buf) == 0 and buf.value:
        return Path(buf.value)
    return Path.home() / "Desktop"


def ensure_desktop_furniture_shortcuts(force_update: bool = False) -> bool:
    """Extract bundled .ico files (when running as .exe) and create/update the 4 Desktop
    furniture shortcuts (Clawd Bed / Water / Dining / Study) pointing to this executable.
    Returns whether all 4 are in place."""
    try:
        desktop = _desktop_dir()
        if not desktop.exists():
            return False
        icon_dir = paths.APP_DIR / "icons" if paths.IS_FROZEN else paths.BUNDLED_ICON_DIR
        icon_dir.mkdir(parents=True, exist_ok=True)

        items = [
            ("Clawd Bed", "--sleep", "clawd_bed_v2.ico"),
            ("Clawd Water", "--water", "clawd_water.ico"),
            ("Clawd Dining", "--eat", "clawd_dining_v2.ico"),
            ("Clawd Study", "--study", "clawd_study.ico"),
        ]
        is_frozen = getattr(sys, "frozen", False)
        target_exe = str(Path(sys.executable).resolve()) if is_frozen else str(paths.APP_DIR / ".venv" / "Scripts" / "pythonw.exe")
        base_args = "" if is_frozen else f'"{paths.APP_DIR / "main.py"}" '
        work_dir = str(paths.APP_DIR)

        ps_lines = ["$failed = 0", "$ws = New-Object -ComObject WScript.Shell"]
        need_run = False
        for name, flag, ico_name in items:
            src_ico = paths.BUNDLED_ICON_DIR / ico_name
            dst_ico = icon_dir / ico_name
            if src_ico.exists() and (not dst_ico.exists() or src_ico.resolve() != dst_ico.resolve()):
                try:
                    shutil.copy2(src_ico, dst_ico)
                except Exception:
                    pass
            lnk = desktop / f"{name}.lnk"
            if lnk.exists() and not force_update:
                continue
            need_run = True
            args_str = f"{base_args}{flag}".strip()
            ico_str = str(dst_ico) if dst_ico.exists() else target_exe
            p_lnk = str(lnk).replace("'", "''")
            p_tgt = target_exe.replace("'", "''")
            p_arg = args_str.replace("'", "''")
            p_wd = work_dir.replace("'", "''")
            p_ico = ico_str.replace("'", "''")
            ps_lines.append(
                f"try {{ $s = $ws.CreateShortcut('{p_lnk}'); "
                f"$s.TargetPath = '{p_tgt}'; "
                f"$s.Arguments = '{p_arg}'; "
                f"$s.WorkingDirectory = '{p_wd}'; "
                f"$s.IconLocation = '{p_ico},0'; "
                f"$s.Save() }} catch {{ $failed = 1 }}"
            )
        ps_lines.append("exit $failed")
        if need_run:
            done = subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", "; ".join(ps_lines)],
                creationflags=0x08000000,  # CREATE_NO_WINDOW
                timeout=12,
                check=False,
            )
            if done.returncode != 0:
                return False
        return all((desktop / f"{name}.lnk").exists() for name, _flag, _ico in items)
    except Exception:
        return False
