"""Vòng lặp mỗi khung hình và vùng cần vẽ lại."""

from __future__ import annotations

import time

import win32api
import win32con
from PySide6.QtCore import QRect
from PySide6.QtGui import QCursor, QRegion
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from clawd import paths
from clawd.system.world import Rect, ScreenObject


class FrameLoopMixin:
    """Vòng lặp mỗi khung hình và vùng cần vẽ lại."""

    def _next_reminder_text(self) -> str:
        if not self.brain.reminders:
            return ""
        now = time.time()
        rem = min(self.brain.reminders, key=lambda r: float(r.get("due_ts", now)))
        left = max(0, int(round(float(rem.get("due_ts", now)) - now)))
        mm, ss = divmod(left, 60)
        if mm >= 60:
            return f"{mm // 60}:{mm % 60:02d}:{ss:02d}"
        return f"{mm:02d}:{ss:02d}"

    def _show_fired_reminders(self) -> None:
        fired, self.brain.fired_reminders = self.brain.fired_reminders, []
        if not fired:
            return
        bubble_seen = (
            self.cfg.show_speech_bubbles
            and not self.quick_chat.isVisible()
            and not self.world.is_fullscreen_app
            and self.world.idle_seconds < 60.0
        )
        if not bubble_seen:
            for msg in fired:
                self._tray.showMessage("Clawd nhắc bạn", msg, QSystemTrayIcon.MessageIcon.Information, 10000)

    def _on_poll_world(self) -> None:
        # Lock-free swap from background Win32 poller thread (0.001ms on UI thread -> ZERO stutter!)
        latest = self.world_poller.get_latest()
        if latest is not None:
            # Preserve live 60-80fps mouse_pos sampled on UI thread
            live_mouse = self.world.mouse_pos
            latest.mouse_pos = live_mouse
            self.world = latest
        # Expose the Status HUD card as a perchable ledge ONLY while visible on Desktop!
        if self._is_hud_visible_on_desktop():
            if not any(p.id == "status_hud" for p in self.world.popups):
                hud_obj = ScreenObject(
                    id="status_hud",
                    kind="window",
                    rect=self._hud_world_rect(),
                    title="Thanh trạng thái",
                    z_order=2,
                )
                self.world.popups.append(hud_obj)
        # Check IPC command file (e.g. when user double-clicks 'Clawd Bed' Desktop icon!)
        if paths.CMD_FILE.exists():
            try:
                cmd = paths.CMD_FILE.read_text(encoding="utf-8").strip().lower()
                paths.CMD_FILE.unlink(missing_ok=True)
                if cmd == "quit":
                    QApplication.instance().quit()
                    return
                if cmd == "sleep":
                    self.perception.refresh_icons_now()
                    self.world = self.perception.poll(include_icons=True)
                    self.brain.go_to_sleep_bed(self.world, duration=None, say_line=True)
                elif cmd == "water":
                    self.perception.refresh_icons_now()
                    self.world = self.perception.poll(include_icons=True)
                    self.brain.go_to_water_icon(self.world, duration=15.0, say_line=True)
                elif cmd == "eat":
                    self.perception.refresh_icons_now()
                    self.world = self.perception.poll(include_icons=True)
                    self.brain.go_to_dining_icon(self.world, duration=18.0, say_line=True)
                elif cmd == "study":
                    self.perception.refresh_icons_now()
                    self.world = self.perception.poll(include_icons=True)
                    self.brain.go_to_study_icon(self.world, duration=16.0, say_line=True)
            except Exception:
                pass
        pr, bar = self.world.primary_rect, self.world.taskbar
        self.renderer.notes_area = Rect(pr.left, pr.top, pr.right, bar.top if bar.top > pr.cy else pr.bottom)
        # Auto-resize overlay if monitor layout or resolution changed (keep -1px height for Focus Assist!)
        vr = self.world.virtual_rect
        if vr != self._last_vrect:
            self._last_vrect = vr
            self.setGeometry(vr.left, vr.top, vr.width, max(100, vr.height - 1))
            self._prev_dirty_region = None
        # Pause UIA scanning during active Desktop mini-games (ball, bone, kite) or on Desktop
        # so background CPU stays near 0% and animations remain silk-smooth!
        in_minigame = (
            self.brain.ball_mode != "in_tray"
            or self.brain.bone_mode != "in_tray"
            or self.brain.state == "KITE_FLYING"
        )
        if in_minigame or self.brain.state == "SLEEP" or self.world.foreground_window is None:
            self.uia_scanner.set_enabled(False)
            self.world.ui_elements = []
        else:
            self.uia_scanner.set_enabled(True)
            self.uia_scanner.update_target(
                self.world.foreground_window.hwnd,
                self.world.foreground_window.rect,
                self.world.mouse_pos,
            )
            self.world.ui_elements = self.uia_scanner.get_elements()

        # Re-assert topmost immediately if new popup appeared
        if self.world.new_popups:
            self._ensure_topmost()
        # Sync real Ăn / Nước / Ngủ stats and study persona into AI Director before thinking
        self.director.vital_stats = (self.brain.hunger, self.brain.thirst, self.brain.energy)
        self.director.study_mode = (self.brain.state == "READING" and self.brain.active_study_rect is not None)
        force_ai = False
        if self.brain.study_speech_requested and self.director.study_mode:
            self.brain.study_speech_requested = False
            if self.cfg.ai_enabled:
                self.director.trigger_learn_new_pack()
                force_ai = True
        self.director.maybe_think(self.world, force=force_ai)

    def _on_frame(self) -> None:
        now = time.monotonic()
        dt = now - self._last_frame_ts
        self._last_frame_ts = now

        # Dynamically toggle click-through so mouse interacts with Clawd without blocking screen
        hidden_at_desktop_furniture = self._is_hidden_at_desktop_furniture()
        # Sample live cursor position & velocity at full 60 FPS so held dog-bone, toss direction, homing rockets & eye-tracking are silky smooth!
        cpos = QCursor.pos()
        mx, my = cpos.x(), cpos.y()
        dt_safe = max(0.008, min(0.05, dt))
        raw_cvx = (mx - self._prev_cursor_pos[0]) / dt_safe
        raw_cvy = (my - self._prev_cursor_pos[1]) / dt_safe
        self._cursor_vx = self._cursor_vx * 0.55 + raw_cvx * 0.45
        self._cursor_vy = self._cursor_vy * 0.55 + raw_cvy * 0.45
        self._prev_cursor_pos = (mx, my)
        self.world.mouse_pos = (mx, my)

        bt_w = self._bone_tray_world_rect()
        ball_w = self._ball_tray_world_rect()
        self.brain.bone_tray_center = (float(bt_w.cx), float(bt_w.cy))
        self.brain.ball_tray_center = (float(ball_w.cx), float(ball_w.cy))
        bone_tray_vis = self._is_bone_tray_visible_on_desktop()

        # Global 60fps left-mouse-button edge detection for tossing held dog bone or soccer ball cleanly
        lmb_down = bool(win32api.GetAsyncKeyState(win32con.VK_LBUTTON) & 0x8000)
        lmb_just_pressed = lmb_down and not self._prev_lmb_down
        lmb_just_released = (not lmb_down) and self._prev_lmb_down
        self._prev_lmb_down = lmb_down

        if self.brain.bone_mode == "held":
            if self._bone_wait_release:
                if lmb_just_released:
                    self._bone_wait_release = False
                    if self._bone_drag_from_tray and not bt_w.contains(mx, my):
                        dist_from_tray = ((mx - bt_w.cx) ** 2 + (my - bt_w.cy) ** 2) ** 0.5
                        if dist_from_tray > 65.0:
                            self._bone_drag_from_tray = False
                            self.brain.throw_bone(mx, my, self._cursor_vx, self._cursor_vy, self.world)
                    self._bone_drag_from_tray = False
            elif lmb_just_pressed:
                in_tray = bone_tray_vis and (bt_w.contains(mx, my) or ball_w.contains(mx, my))
                in_hud = self._is_hud_visible_on_desktop() and self._hud_world_rect().contains(mx, my)
                if not in_tray and not in_hud and self._is_point_on_empty_desktop(mx, my):
                    self.brain.throw_bone(mx, my, self._cursor_vx, self._cursor_vy, self.world)
        else:
            self._bone_wait_release = False
            self._bone_drag_from_tray = False

        if self.brain.ball_mode == "held":
            if self._ball_wait_release:
                if lmb_just_released:
                    self._ball_wait_release = False
                    if self._ball_drag_from_tray and not ball_w.contains(mx, my):
                        dist_from_ball = ((mx - ball_w.cx) ** 2 + (my - ball_w.cy) ** 2) ** 0.5
                        if dist_from_ball > 60.0:
                            self._ball_drag_from_tray = False
                            self.brain.throw_ball(mx, my, self._cursor_vx, self._cursor_vy, self.world)
                    self._ball_drag_from_tray = False
            elif lmb_just_pressed:
                in_tray = bone_tray_vis and (bt_w.contains(mx, my) or ball_w.contains(mx, my))
                in_hud = self._is_hud_visible_on_desktop() and self._hud_world_rect().contains(mx, my)
                if not in_tray and not in_hud and self._is_point_on_empty_desktop(mx, my):
                    self.brain.throw_ball(mx, my, self._cursor_vx, self._cursor_vy, self.world)
        else:
            self._ball_wait_release = False
            self._ball_drag_from_tray = False

        desktop_clear = self._is_desktop_clear()
        if not self.brain.is_dragging and not self._dragging_hud and self._dragging_note_id is None:
            over_pet = (not hidden_at_desktop_furniture) and self.brain.hitbox().contains(mx, my)
            over_hud = self._is_hud_visible_on_desktop() and self._hud_world_rect().contains(mx, my)
            over_bone = bone_tray_vis and bt_w.contains(mx, my)
            over_ball = bone_tray_vis and ball_w.contains(mx, my)
            over_note = False
            if desktop_clear and self.brain.sticky_notes:
                vr_n = self.world.virtual_rect
                lx_m, ly_m = mx - vr_n.left, my - vr_n.top
                for _nid, nrect, _btn in self.renderer.get_sticky_note_rects(self.brain.sticky_notes, (vr_n.left, vr_n.top)):
                    if nrect.contains(lx_m, ly_m):
                        over_note = True
                        break
            self._set_click_through(not (over_pet or over_hud or over_bone or over_ball or over_note))

        # Pause & clear typing-sync while user is typing in Quick Chat (and briefly after submit/close!)
        # so typing a command like "đi câu cá đi" NEVER triggers Clawd to fly to the coding desk!
        chat_open = self.quick_chat.isVisible()
        if chat_open:
            self.typing_meter.reset()
            if not self.brain._is_hard_locked():
                self.brain.vx = 0.0
                self.brain.state_timer = max(self.brain.state_timer, 3.0)
        suppress_typing = chat_open or (now < self._chat_typing_suppress_until)
        cps = 0.0 if suppress_typing else (self.typing_meter.get_cps() if self.cfg.enable_typing_sync else 0.0)
        self.brain.step(
            dt,
            self.world,
            typing_cps=cps,
            music_playing=(self.audio_meter.is_music_playing if self.cfg.enable_music_dance else False),
            music_peak=(self.audio_meter.smooth_peak if self.cfg.enable_music_dance else 0.0),
            music_eq_bars=(self.audio_meter.eq_bars if self.cfg.enable_music_dance else None),
        )
        self._show_fired_reminders()
        if self.brain.ball_mode == "active":
            self.brain._step_ball_physics(0.0, self.world, cursor_vel=(self._cursor_vx, self._cursor_vy))

        # Disjoint QRegion partial repaint (tight dynamic pet bounding box -> 4.5x fewer DWM pixels when silent!)
        self._frame_count += 1
        vr = self.world.virtual_rect
        lx = int(self.brain.x - vr.left)
        ly = int(self.brain.y - vr.top)
        has_speech = bool(self.cfg.show_speech_bubbles and self.brain.speech_text and not self.quick_chat.isVisible())
        has_tall_prop = (
            (self.brain.state in ("HOP", "FALL") and self.brain.travel_style in ("parachute", "rocket"))
            or self.brain.state in ("RAIN_CLOUD", "WIZARD", "PARTY", "FISHING", "MORTAR", "MUSIC_DANCE")
        )
        grow = int(max(0.0, self.renderer.scale - 2.4) * 14.0)
        if has_speech:
            cur_region = QRegion(QRect(lx - 290, ly - 230, int(self.renderer.width) + 580, int(self.renderer.height) + 310))
        elif has_tall_prop:
            cur_region = QRegion(QRect(lx - 92, ly - 118, int(self.renderer.width) + 184, int(self.renderer.height) + 165).adjusted(-grow, -grow, grow, grow))
        else:
            cur_region = QRegion(QRect(lx - 68, ly - 78, int(self.renderer.width) + 136, int(self.renderer.height) + 116).adjusted(-grow, -grow, grow, grow))
        if self.renderer.last_speech_rect is not None:
            cur_region += self.renderer.last_speech_rect.adjusted(-8, -8, 8, 8)
            if not has_speech:
                self.renderer.last_speech_rect = None
        if self.brain.trail_points:
            for tx, ty, _ in self.brain.trail_points:
                cur_region += QRect(int(tx - vr.left) - 24, int(ty - vr.top) - 24, 48, 48)
        for sh in self.brain.mortar_shells:
            cur_region += QRect(int(sh["x"] - vr.left) - 20, int(sh["y"] - vr.top) - 20, 40, 40)
        for ex in self.brain.explosions:
            cur_region += QRect(int(ex["x"] - vr.left) - 80, int(ex["y"] - vr.top) - 80, 160, 160)
        if self.brain.ball_mode != "in_tray":
            bx, by = self.brain.ball_pos
            cur_region += QRect(int(bx - vr.left) - 34, int(by - vr.top) - 34, 68, 68)
        if self.brain.vb_court_progress > 0.02:
            nx_l = int(self.brain.vb_net_x - vr.left)
            gy_l = int(self.world.taskbar.top - vr.top)
            nh_l = int(self.brain.vb_net_height)
            cur_region += QRect(nx_l - 76, gy_l - nh_l - 48, 152, nh_l + 54)
            self._last_vb_court_sig = (round(self.brain.vb_court_progress, 2), self.brain.vb_score_pet, self.brain.vb_score_user)
        elif self._last_vb_court_sig[0] > 0.02:
            self._last_vb_court_sig = (0.0, 0, 0)
            nx_l = int(self.brain.vb_net_x - vr.left)
            gy_l = int(self.world.taskbar.top - vr.top)
            nh_l = int(self.brain.vb_net_height)
            cur_region += QRect(nx_l - 76, gy_l - nh_l - 48, 152, nh_l + 54)
        if self.cfg.enable_mini_cat:
            cx_i, cy_i = int(self.brain.cat_x - vr.left), int(self.brain.cat_y - vr.top)
            cat_moved = (cx_i, cy_i) != self._last_cat_pos
            if cat_moved or self.brain.cat_state in ("WALK", "JUMP", "PLAY") or (self.brain.cat_state == "MUSIC" and self._frame_count % 3 == 0) or self._frame_count % 6 == 0:
                if self._last_cat_pos != (-999, -999):
                    cur_region += QRect(self._last_cat_pos[0] - 26, self._last_cat_pos[1] - 28, 88, 76)
                self._last_cat_pos = (cx_i, cy_i)
                cur_region += QRect(cx_i - 26, cy_i - 28, 88, 76)
            if self._frame_count % 12 == 0 or self.brain.cat_state == "SLEEP":
                cur_region += self.renderer.get_cat_bed_rect(
                    self.world.primary_rect, self.world.taskbar, (vr.left, vr.top)
                ).adjusted(-6, -24, 6, 6)
        notes_sig = (desktop_clear, tuple((n.get("id"), n.get("x"), n.get("y"), n.get("text")) for n in self.brain.sticky_notes))
        if self._dragging_note_id is not None or notes_sig != self._last_notes_sig or (desktop_clear and self.brain.sticky_notes and self._frame_count % 20 == 0):
            self._last_notes_sig = notes_sig
            notes_region = QRegion()
            for _nid, nrect, _btn in self.renderer.get_sticky_note_rects(self.brain.sticky_notes, (vr.left, vr.top)):
                notes_region += nrect.adjusted(-8, -8, 10, 10)
            cur_region += notes_region.united(self._last_notes_region)
            self._last_notes_region = notes_region
        for pop in self.brain.ball_popups:
            cur_region += QRect(int(pop["x"] - vr.left) - 74, int(pop["y"] - vr.top) - 74, 148, 96)
        if self.brain.bone_mode == "held":
            cur_region += QRect(int(mx - vr.left) - 40, int(my - vr.top) - 48, 112, 104)
        elif self.brain.bone_mode in ("thrown", "carried_to_mouse", "returning_to_tray"):
            bx, by = self.brain.bone_pos
            cur_region += QRect(int(bx - vr.left) - 36, int(by - vr.top) - 36, 72, 72)
        if self.brain.state == "KITE_FLYING":
            kx, ky = self.brain.kite_pos
            cur_region += QRect(int(kx - vr.left) - 94, int(ky - vr.top) - 48, 188, 138)
            span_l = min(lx, int(kx - vr.left)) - 30
            span_t = min(ly, int(ky - vr.top)) - 30
            span_r = max(lx + int(self.renderer.width), int(kx - vr.left)) + 30
            span_b = max(ly + int(self.renderer.height), int(ky - vr.top)) + 50
            cur_region += QRect(span_l, span_t, span_r - span_l, span_b - span_t)
        # Event-driven dirtying for static Desk, Trays & Status HUD (0 unnecessary repaints when unchanged!)
        tray_sig = (bone_tray_vis, self.brain.bone_mode == "in_tray", self.brain.ball_mode == "in_tray")
        if tray_sig != self._last_tray_sig or (self._frame_count % 30 == 0):
            self._last_tray_sig = tray_sig
            wd = self.world.work_desk
            cur_region += QRect(wd.left - vr.left - 8, wd.top - vr.top - 16, wd.width + 16, wd.height + 20)
            cur_region += self.renderer.get_bone_tray_rect(
                self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
            ).adjusted(-6, -6, 6, 6)
            cur_region += self.renderer.get_ball_tray_rect(
                self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
            ).adjusted(-6, -6, 6, 6)
        elif self.brain.state == "CODE_LAPTOP" and (self._frame_count % 4 == 0):
            wd = self.world.work_desk
            cur_region += QRect(wd.left - vr.left - 8, wd.top - vr.top - 16, wd.width + 16, wd.height + 20)

        # Event-driven dirtying for the Music Chill Spot above '^' (lights up & pulses ONLY while Clawd is chilling there!)
        ms = self.world.music_spot
        ms_covered = (self.world.tray_overflow_rect is not None) or self.world.is_fullscreen_app
        ms_playing = (
            self.cfg.enable_music_dance
            and self.brain.state == "MUSIC_DANCE"
            and self.brain._is_at_music_spot(self.world)
        )
        ms_sig = (ms_covered, ms_playing, ms.left, ms.top)
        if ms_sig != self._last_music_spot_sig or (ms_playing and not ms_covered and self._frame_count % 3 == 0) or (self._frame_count % 30 == 0):
            self._last_music_spot_sig = ms_sig
            cur_region += QRect(ms.left - vr.left - 12, ms.top - vr.top - 22, ms.width + 24, ms.height + 28)

        hud_vis = self._is_hud_visible_on_desktop()
        hud_sig = (
            hud_vis,
            self.cfg.hud_x,
            self.cfg.hud_y,
            int(round(self.brain.hunger)),
            int(round(self.brain.thirst)),
            int(round(self.brain.energy)),
            int(round(self.brain.stubborn)),
            self.brain.level,
            int(self.brain.exp),
            self._next_reminder_text(),
        )
        if self._dragging_hud or hud_sig != self._last_hud_sig or (hud_vis and self._frame_count % 20 == 0):
            self._last_hud_sig = hud_sig
            self.hud_win.sync_and_refresh(hud_vis)

        # Adaptive FPS pacing: monitor refresh rate (up to 80Hz) in motion, 30Hz when calm, 20Hz when both sleep,
        # and 15Hz when hidden sleeping behind an app window (near-zero idle CPU!)
        has_active_fx = bool(
            self.brain.is_dragging
            or self._dragging_hud
            or self.brain.ball_mode != "in_tray"
            or self.brain.bone_mode != "in_tray"
            or self.brain.mortar_shells
            or self.brain.explosions
            or self.brain.ball_popups
            or self.brain.trail_points
        )
        if hidden_at_desktop_furniture and not has_active_fx:
            target_iv = 65
        elif has_active_fx or self.brain.state not in ("IDLE", "SIT", "SLEEP"):
            target_iv = self._active_interval
        elif self.brain.state == "SLEEP" and self.brain.cat_state == "SLEEP":
            target_iv = 50
        else:
            target_iv = 33
        if target_iv != self._cur_frame_interval:
            self._cur_frame_interval = target_iv
            self._frame_timer.setInterval(target_iv)

        if self._prev_dirty_region is not None:
            paint_region = cur_region.united(self._prev_dirty_region)
        else:
            paint_region = cur_region
        self._prev_dirty_region = cur_region
        self.update(paint_region.intersected(QRegion(self.rect())))
