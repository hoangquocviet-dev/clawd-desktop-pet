"""Đọc cửa sổ, popup, taskbar và icon Desktop."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import threading
import winreg
from typing import Dict, List, Optional

import win32api
import win32con
import win32gui
import win32process

from clawd.system.win32_api import (
    ICON_TEXT_MAX,
    LVIF_TEXT,
    LVIR_ICON,
    LVITEMW,
    LVM_GETITEMCOUNT,
    LVM_GETITEMRECT,
    LVM_GETITEMTEXTW,
    MEM_COMMIT,
    MEM_RELEASE,
    MEM_RESERVE,
    PAGE_READWRITE,
    PROCESS_VM_OPERATION,
    PROCESS_VM_READ,
    PROCESS_VM_WRITE,
    _get_dwm_rect,
    _get_process_name,
    _is_cloaked,
    get_idle_seconds,
    kernel32,
    user32,
)
from clawd.system.world import Rect, ScreenObject, WorldSnapshot


class Win32Perception:
    """Reads all visible windows, newly opened popups, taskbar, and desktop icons."""

    IGNORED_CLASSES = {
        "Progman",
        "WorkerW",
        "Shell_TrayWnd",
        "Shell_SecondaryTrayWnd",
        "Windows.UI.Core.CoreWindow",
        "ApplicationFrameWindow_Dummy",
        "EdgeUiInputTopWndClass",
        "ForegroundStaging",
        "MultitaskingViewFrame",
        "TaskListThumbnailWnd",
        "tooltips_class32",
        "SysShadow",
        "Chrome_WidgetWin_2",
    }

    def __init__(self, own_hwnd: int = 0, dpr: float = 1.0) -> None:
        self.own_hwnd = own_hwnd
        self._own_pid = os.getpid()
        self.dpr = max(1.0, float(dpr))
        self._known_hwnds: set[int] = set()
        self._all_icons: List[ScreenObject] = []
        self._icons_covered: bool = False
        self._listview_hwnd: int = 0
        self._icon_poll_counter: int = 99
        self._poll_lock = threading.Lock()
        self._proc_name_cache: Dict[int, str] = {}
        self._cached_desk_rect: Optional[Rect] = None
        self._cached_music_spot_rect: Optional[Rect] = None

    def _compute_work_desk_rect(self, primary: Rect, taskbar: Rect) -> Rect:
        """Locate the Windows Start button and place Clawd's cozy mini desk directly above it."""
        if self._cached_desk_rect is not None and self._cached_desk_rect.bottom == taskbar.top:
            return self._cached_desk_rect

        desk_w = 82
        desk_h = 26
        start_cx: Optional[int] = None

        # 1. Try reading exact Windows Start button position via UIAutomation (fast, runs once)
        try:
            import uiautomation as auto  # type: ignore

            tray_hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
            if tray_hwnd:
                tray_ctrl = auto.ControlFromHandle(tray_hwnd)
                if tray_ctrl:
                    btn = tray_ctrl.ButtonControl(searchDepth=5, Name="Start")
                    if btn.Exists(0.15, 0.05):
                        br = btn.BoundingRectangle
                        if br and br.width() > 0:
                            start_cx = int(round(((br.left + br.right) / 2.0) / self.dpr))
        except Exception:
            pass

        # 2. Clean registry fallback: Windows 11 TaskbarAl (1 = centered, 0 = left-aligned)
        if start_cx is None:
            aligned_center = True
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                ) as k:
                    val, _ = winreg.QueryValueEx(k, "TaskbarAl")
                    aligned_center = (int(val) == 1)
            except Exception:
                pass
            if aligned_center:
                start_cx = int(primary.left + primary.width * 0.324)
            else:
                start_cx = primary.left + 44

        left = max(primary.left + 8, min(primary.right - desk_w - 8, start_cx - desk_w // 2))
        rect = Rect(left, taskbar.top - desk_h, left + desk_w, taskbar.top)
        self._cached_desk_rect = rect
        return rect

    def _compute_music_spot_rect(self, primary: Rect, taskbar: Rect) -> Rect:
        """Locate the System Tray '^' chevron on the Taskbar and place Clawd's cozy Music Spot right above it."""
        if self._cached_music_spot_rect is not None and self._cached_music_spot_rect.bottom == taskbar.top:
            return self._cached_music_spot_rect

        spot_w = 72
        spot_h = 26
        chevron_cx: Optional[int] = None

        # 1. Fast Win32 lookup: TrayNotifyWnd's left edge sits right at the '^' Show Hidden Icons chevron!
        try:
            tray_hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
            if tray_hwnd:
                notify_hwnd = win32gui.FindWindowEx(tray_hwnd, 0, "TrayNotifyWnd", None)
                if notify_hwnd:
                    nl, _, nr, _ = win32gui.GetWindowRect(notify_hwnd)
                    if nr > nl:
                        chevron_cx = int(round((nl + 18) / self.dpr))
        except Exception:
            pass

        # 2. Clean fallback for standard Windows 11 right-hand system tray
        if chevron_cx is None:
            chevron_cx = primary.right - 255

        left = max(primary.left + 8, min(primary.right - spot_w - 8, chevron_cx - spot_w // 2))
        rect = Rect(left, taskbar.top - spot_h, left + spot_w, taskbar.top)
        self._cached_music_spot_rect = rect
        return rect

    def _detect_tray_overflow_rect(self, primary: Rect, music_spot: Rect) -> Optional[Rect]:
        """Detect when the Windows '^' System Tray dropdown (or Quick Settings flyout) is open
        over the Music Spot so the dropdown cleanly covers Clawd & the Music Spot!"""
        flyout_classes = {
            "TopLevelWindowForOverflowXamlIsland",
            "NotifyIconOverflowWindow",
            "ControlCenterWindow",
            "Xaml_WindowedPopupClass",
            "Windows.UI.Core.CoreWindow",
        }
        zone = Rect(
            music_spot.left - 80,
            max(primary.top, music_spot.top - 260),
            min(primary.right, music_spot.right + 120),
            music_spot.bottom + 12,
        )
        found: List[Rect] = []

        def _cb(hwnd: int, _extra) -> bool:
            try:
                if not win32gui.IsWindowVisible(hwnd) or win32gui.GetClassName(hwnd) not in flyout_classes:
                    return True
                if win32gui.IsIconic(hwnd) or _is_cloaked(hwnd):
                    return True
                raw = _get_dwm_rect(hwnd)
                if not raw:
                    return True
                r = self._to_logical(raw)
                if r.width < 40 or r.height < 40:
                    return True
                # Ignore full-screen/Start-menu-wide shells; keep tray dropdowns near bottom-right
                if r.width > primary.width * 0.55 or r.height > primary.height * 0.85:
                    return True
                if r.intersects(zone):
                    found.append(r)
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(_cb, None)
        except Exception:
            pass

        if not found:
            return None
        # Return union bounding rect of any active tray dropdowns overlapping the music zone
        return Rect(
            min(r.left for r in found),
            min(r.top for r in found),
            max(r.right for r in found),
            max(r.bottom for r in found),
        )

    def _to_logical(self, r: Rect) -> Rect:
        return r.scaled(1.0 / self.dpr)

    def get_virtual_screen_rect(self) -> Rect:
        x = win32api.GetSystemMetrics(win32con.SM_XVIRTUALSCREEN)
        y = win32api.GetSystemMetrics(win32con.SM_YVIRTUALSCREEN)
        w = win32api.GetSystemMetrics(win32con.SM_CXVIRTUALSCREEN)
        h = win32api.GetSystemMetrics(win32con.SM_CYVIRTUALSCREEN)
        return Rect(x, y, x + w, y + h)

    def get_primary_screen_rect(self) -> Rect:
        w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        return Rect(0, 0, w, h)

    def get_taskbar_rect(self, primary: Rect) -> Rect:
        hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
        if hwnd:
            try:
                l, t, r, b = win32gui.GetWindowRect(hwnd)
                if r > l and b > t:
                    return Rect(l, t, r, b)
            except Exception:
                pass
        return Rect(primary.left, primary.bottom - 48, primary.right, primary.bottom)

    def refresh_icons_now(self) -> None:
        self._icon_poll_counter = 99

    def _find_desktop_listview(self) -> int:
        if self._listview_hwnd and win32gui.IsWindow(self._listview_hwnd):
            return self._listview_hwnd
        self._listview_hwnd = self._search_desktop_listview()
        return self._listview_hwnd

    def _search_desktop_listview(self) -> int:
        progman = win32gui.FindWindow("Progman", None)
        def_view = win32gui.FindWindowEx(progman, 0, "SHELLDLL_DefView", None) if progman else 0
        if not def_view:
            def _enum_cb(hwnd: int, acc: list) -> bool:
                if win32gui.GetClassName(hwnd) == "WorkerW":
                    dv = win32gui.FindWindowEx(hwnd, 0, "SHELLDLL_DefView", None)
                    if dv:
                        acc.append(dv)
                return True

            found: list[int] = []
            win32gui.EnumWindows(_enum_cb, found)
            if found:
                def_view = found[0]
        if def_view:
            return win32gui.FindWindowEx(def_view, 0, "SysListView32", None)
        return 0

    def _read_desktop_icons(self) -> List[ScreenObject]:
        """Read every icon's bounding box and label from Explorer's SysListView32."""
        lv_hwnd = self._find_desktop_listview()
        if not lv_hwnd:
            return []

        count = win32gui.SendMessage(lv_hwnd, LVM_GETITEMCOUNT, 0, 0)
        if count <= 0 or count > 250:
            return []

        try:
            lv_l, lv_t, _, _ = win32gui.GetWindowRect(lv_hwnd)
        except Exception:
            lv_l, lv_t = 0, 0

        _, pid = win32process.GetWindowThreadProcessId(lv_hwnd)
        h_proc = kernel32.OpenProcess(
            PROCESS_VM_OPERATION | PROCESS_VM_READ | PROCESS_VM_WRITE, False, pid
        )
        if not h_proc:
            return []

        icons: List[ScreenObject] = []
        rect_size = ctypes.sizeof(wt.RECT)
        lvitem_size = ctypes.sizeof(LVITEMW)
        text_buf_bytes = ICON_TEXT_MAX * 2  # UTF-16LE

        remote_rect = kernel32.VirtualAllocEx(
            h_proc, None, rect_size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE
        )
        remote_item = kernel32.VirtualAllocEx(
            h_proc, None, lvitem_size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE
        )
        remote_text = kernel32.VirtualAllocEx(
            h_proc, None, text_buf_bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE
        )
        if not remote_rect or not remote_item or not remote_text:
            for ptr in (remote_rect, remote_item, remote_text):
                if ptr:
                    kernel32.VirtualFreeEx(h_proc, ctypes.c_void_p(ptr), 0, MEM_RELEASE)
            kernel32.CloseHandle(h_proc)
            return []

        try:
            local_rect = wt.RECT()
            local_item = LVITEMW()
            text_buf = ctypes.create_unicode_buffer(ICON_TEXT_MAX)
            bytes_rw = ctypes.c_size_t(0)
            for idx in range(count):
                local_rect.left = LVIR_ICON
                local_rect.top = 0
                local_rect.right = 0
                local_rect.bottom = 0
                kernel32.WriteProcessMemory(
                    h_proc,
                    ctypes.c_void_p(remote_rect),
                    ctypes.byref(local_rect),
                    rect_size,
                    ctypes.byref(bytes_rw),
                )
                ok = user32.SendMessageW(
                    wt.HWND(lv_hwnd), LVM_GETITEMRECT, wt.WPARAM(idx), wt.LPARAM(remote_rect)
                )
                if not ok:
                    continue
                kernel32.ReadProcessMemory(
                    h_proc,
                    ctypes.c_void_p(remote_rect),
                    ctypes.byref(local_rect),
                    rect_size,
                    ctypes.byref(bytes_rw),
                )
                r = self._to_logical(
                    Rect(
                        lv_l + local_rect.left,
                        lv_t + local_rect.top,
                        lv_l + local_rect.right,
                        lv_t + local_rect.bottom,
                    )
                )
                if r.width < 16 or r.height < 16 or r.width > 240 or r.height > 240:
                    continue

                # Read real Desktop icon label via LVM_GETITEMTEXTW
                icon_name = f"Desktop Icon #{idx + 1}"
                try:
                    local_item.mask = LVIF_TEXT
                    local_item.iItem = idx
                    local_item.iSubItem = 0
                    local_item.pszText = remote_text
                    local_item.cchTextMax = ICON_TEXT_MAX
                    kernel32.WriteProcessMemory(
                        h_proc,
                        ctypes.c_void_p(remote_item),
                        ctypes.byref(local_item),
                        lvitem_size,
                        ctypes.byref(bytes_rw),
                    )
                    n_chars = user32.SendMessageW(
                        wt.HWND(lv_hwnd), LVM_GETITEMTEXTW, wt.WPARAM(idx), wt.LPARAM(remote_item)
                    )
                    if n_chars > 0:
                        ctypes.memset(text_buf, 0, text_buf_bytes)
                        kernel32.ReadProcessMemory(
                            h_proc,
                            ctypes.c_void_p(remote_text),
                            text_buf,
                            text_buf_bytes,
                            ctypes.byref(bytes_rw),
                        )
                        val = text_buf.value.strip()
                        if val:
                            icon_name = val
                except Exception:
                    pass

                icons.append(
                    ScreenObject(
                        id=f"icon_{idx}",
                        kind="icon",
                        rect=r,
                        title=icon_name,
                        z_order=999,
                    )
                )
        finally:
            kernel32.VirtualFreeEx(h_proc, ctypes.c_void_p(remote_rect), 0, MEM_RELEASE)
            kernel32.VirtualFreeEx(h_proc, ctypes.c_void_p(remote_item), 0, MEM_RELEASE)
            kernel32.VirtualFreeEx(h_proc, ctypes.c_void_p(remote_text), 0, MEM_RELEASE)
            kernel32.CloseHandle(h_proc)

        return icons

    def poll(self, include_icons: bool = True) -> WorldSnapshot:
        with self._poll_lock:
            return self._poll(include_icons)

    def _poll(self, include_icons: bool) -> WorldSnapshot:
        vrect = self._to_logical(self.get_virtual_screen_rect())
        prect = self._to_logical(self.get_primary_screen_rect())
        taskbar = self._to_logical(self.get_taskbar_rect(self.get_primary_screen_rect()))
        fg_hwnd = win32gui.GetForegroundWindow()

        windows: List[ScreenObject] = []
        popups: List[ScreenObject] = []
        front_opaque_rects: List[Rect] = []
        current_hwnds: set[int] = set()
        z_counter = 0

        def _is_fully_covered(r: Rect) -> bool:
            # Drop background windows whose top edge & center are hidden behind any front window
            top_pts = (
                (r.left + 12, r.top + 6),
                (r.cx, r.top + 6),
                (r.right - 12, r.top + 6),
                (r.cx, r.cy),
            )
            for fr in front_opaque_rects:
                if all(fr.contains(px, py) for px, py in top_pts):
                    return True
            return False

        def _enum_cb(hwnd: int, _extra) -> bool:
            nonlocal z_counter
            if hwnd == self.own_hwnd or not win32gui.IsWindowVisible(hwnd):
                return True
            try:
                _, w_pid = win32process.GetWindowThreadProcessId(hwnd)
                if w_pid == self._own_pid:
                    return True
            except Exception:
                pass
            if win32gui.IsIconic(hwnd):
                return True
            if _is_cloaked(hwnd):
                return True

            cls_name = win32gui.GetClassName(hwnd)
            if cls_name in self.IGNORED_CLASSES:
                return True

            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)

            # Skip click-through transparent overlays (e.g. Control computer / HUD / game overlays)
            # so they never falsely cover the Desktop HUD, Bone/Ball trays, or Desktop icons!
            if ex_style & win32con.WS_EX_TRANSPARENT:
                return True

            # Skip transparent / tool overlays that are not real dialogs
            if (ex_style & win32con.WS_EX_TOOLWINDOW) and not (
                style & win32con.WS_POPUP or cls_name == "#32770"
            ):
                return True

            raw_rect = _get_dwm_rect(hwnd)
            if not raw_rect:
                return True
            rect = self._to_logical(raw_rect)
            if rect.width < 60 or rect.height < 40:
                return True
            if not rect.intersects(vrect):
                return True

            title = win32gui.GetWindowText(hwnd).strip()
            is_fg = hwnd == fg_hwnd
            is_menu_popup = cls_name in {"#32768", "Xaml_WindowedPopupClass", "PopupHost", "DropDown"}
            is_dialog_class = cls_name == "#32770" or is_menu_popup
            has_owner = win32gui.GetWindow(hwnd, win32con.GW_OWNER) != 0
            min_w, min_h = (110, 70) if is_menu_popup else (180, 100)
            is_meaningful_size = rect.width >= min_w and rect.height >= min_h
            is_small_popup = (
                bool(style & win32con.WS_POPUP)
                and is_meaningful_size
                and rect.width < prect.width * 0.85
                and rect.height < prect.height * 0.85
            )
            is_popup = (
                is_meaningful_size
                and (
                    is_dialog_class
                    or (has_owner and rect.width < prect.width * 0.85)
                    or is_small_popup
                )
            )

            # Always keep the active foreground window (even frameless Electron apps with empty Win32 title)
            if not title and not is_popup and not is_fg:
                return True

            # Drop background windows that are completely buried behind a front window
            if not is_fg and _is_fully_covered(rect):
                return True

            proc = self._proc_name_cache.get(hwnd)
            if proc is None:
                proc = _get_process_name(hwnd)
                self._proc_name_cache[hwnd] = proc

            current_hwnds.add(hwnd)
            obj = ScreenObject(
                id=f"win_{hwnd:x}",
                kind="popup" if is_popup else "window",
                rect=rect,
                hwnd=hwnd,
                title=title or proc or cls_name,
                process_name=proc,
                z_order=z_counter,
                is_foreground=is_fg,
            )
            z_counter += 1
            front_opaque_rects.append(rect)
            if is_popup:
                popups.append(obj)
            else:
                windows.append(obj)
            return True

        win32gui.EnumWindows(_enum_cb, None)

        # Prune stale process cache entries
        if len(self._proc_name_cache) > 200:
            self._proc_name_cache = {
                h: n for h, n in self._proc_name_cache.items() if h in current_hwnds
            }

        # Detect newly appeared popups/dialogs since last poll
        new_popups: List[ScreenObject] = []
        if self._known_hwnds:
            for p in popups:
                if p.hwnd not in self._known_hwnds:
                    new_popups.append(p)
        self._known_hwnds = current_hwnds

        # Determine foreground object & fullscreen state
        fg_obj: Optional[ScreenObject] = None
        for obj in popups + windows:
            if obj.is_foreground:
                fg_obj = obj
                break

        is_fullscreen = False
        if fg_obj and fg_obj.kind == "window":
            r = fg_obj.rect
            if (
                r.left <= prect.left + 2
                and r.top <= prect.top + 2
                and r.right >= prect.right - 2
                and r.bottom >= prect.bottom - 2
            ):
                is_fullscreen = True

        # Reading icons is a slow cross-process call: every ~2.4 s while some are visible, ~10 s while all are covered
        visible_icons: List[ScreenObject] = []
        covered_icons: List[ScreenObject] = []
        if include_icons:
            self._icon_poll_counter += 1
            if self._icon_poll_counter >= (45 if self._icons_covered else 10):
                self._icon_poll_counter = 0
                self._all_icons = self._read_desktop_icons()
            cover = popups + windows
            for ic in self._all_icons:
                is_covered = any(w.rect.contains(ic.rect.cx, ic.rect.cy) for w in cover)
                (covered_icons if is_covered else visible_icons).append(ic)
            self._icons_covered = bool(self._all_icons) and not visible_icons

        try:
            mx, my = win32api.GetCursorPos()
            mx = int(round(mx / self.dpr))
            my = int(round(my / self.dpr))
        except Exception:
            mx, my = (0, 0)

        work_desk = self._compute_work_desk_rect(prect, taskbar)
        music_spot = self._compute_music_spot_rect(prect, taskbar)
        tray_overflow = self._detect_tray_overflow_rect(prect, music_spot)
        bed_w, bed_h = 54, 14
        bed_left = work_desk.left - bed_w - 14
        if bed_left < prect.left + 12:
            bed_left = work_desk.right + 14
        sleep_bed = Rect(bed_left, taskbar.top - bed_h, bed_left + bed_w, taskbar.top)

        return WorldSnapshot(
            virtual_rect=vrect,
            primary_rect=prect,
            taskbar=taskbar,
            work_desk=work_desk,
            sleep_bed=sleep_bed,
            music_spot=music_spot,
            tray_overflow_rect=tray_overflow,
            windows=windows,
            popups=popups,
            desktop_icons=visible_icons,
            covered_icons=covered_icons,
            new_popups=new_popups,
            foreground_window=fg_obj,
            is_fullscreen_app=is_fullscreen,
            idle_seconds=get_idle_seconds(),
            mouse_pos=(mx, my),
        )
