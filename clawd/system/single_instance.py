"""Giữ cho chỉ có một Clawd chạy cùng lúc."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

import win32con
import win32gui
import win32process

from clawd import paths
from clawd.system.win32_api import kernel32


OVERLAY_TITLE = "ClawdDesktopPetOverlay"
PROCESS_TERMINATE = 0x0001


def _process_start_ticks(pid: int) -> int:
    """Return the creation time (FILETIME ticks) of a live process, or 0 when it is gone or unreadable."""
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    h = k32.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return 0
    try:
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value != win32con.STILL_ACTIVE:
            return 0
        created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
        if not k32.GetProcessTimes(h, *(ctypes.byref(x) for x in (created, exited, kernel, user))):
            return 0
        return (created.dwHighDateTime << 32) | created.dwLowDateTime
    finally:
        k32.CloseHandle(h)


def _saved_instance_pid() -> int:
    """PID from paths.PID_FILE, only when it still is the exact process that wrote it.
    Windows reuses PIDs, so the creation time must match too."""
    try:
        pid_s, start_s = paths.PID_FILE.read_text(encoding="utf-8").split()
        pid, start_ticks = int(pid_s), int(start_s)
    except Exception:
        return 0
    if pid <= 0 or pid == os.getpid() or start_ticks <= 0:
        return 0
    return pid if _process_start_ticks(pid) == start_ticks else 0


def _is_clawd_running() -> bool:
    return _saved_instance_pid() > 0


def _terminate_pid(pid: int) -> None:
    if pid <= 0 or pid == os.getpid():
        return
    h_proc = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if h_proc:
        try:
            ctypes.windll.kernel32.TerminateProcess(h_proc, 0)
        finally:
            ctypes.windll.kernel32.CloseHandle(h_proc)


def _ask_to_quit(pid: int, start_ticks: int, timeout: float = 2.5) -> bool:
    """Let the running Clawd save and close by itself; False when it did not answer in time."""
    try:
        paths.CMD_FILE.write_text("quit", encoding="utf-8")
    except OSError:
        return False
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _process_start_ticks(pid) != start_ticks:
            return True
        time.sleep(0.05)
    return False


def replace_existing_instances() -> None:
    """Close any running Clawd instance so clicking the icon restarts cleanly."""
    my_pid = os.getpid()
    pids_to_kill: set[int] = set()

    # 1. Check saved PID file
    saved_pid = _saved_instance_pid()
    if saved_pid and not _ask_to_quit(saved_pid, _process_start_ticks(saved_pid)):
        pids_to_kill.add(saved_pid)

    # 2. Find any existing overlay window by title (even from another directory)
    def _cb(hwnd: int, _extra) -> bool:
        try:
            if win32gui.GetWindowText(hwnd) == OVERLAY_TITLE:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid and pid != my_pid:
                    pids_to_kill.add(pid)
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        pass

    for pid in pids_to_kill:
        _terminate_pid(pid)

    if pids_to_kill:
        time.sleep(0.15)

    try:
        paths.CMD_FILE.unlink(missing_ok=True)
    except OSError:
        pass

    try:
        paths.PID_FILE.write_text(f"{my_pid} {_process_start_ticks(my_pid)}", encoding="utf-8")
    except Exception:
        pass
