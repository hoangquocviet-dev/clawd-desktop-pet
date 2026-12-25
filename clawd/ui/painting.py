"""Thứ tự vẽ các lớp lên màn hình."""

from __future__ import annotations

import datetime

from PySide6.QtCore import QRect
from PySide6.QtGui import QPainter

from clawd.system.world import Rect


class PaintingMixin:
    """Thứ tự vẽ các lớp lên màn hình."""

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        dirty_reg = event.region()
        vr = self.world.virtual_rect
        now_hour = datetime.datetime.now().hour
        is_night = (now_hour >= 22 or now_hour < 5)
        desktop_clear = self._is_desktop_clear()
        if desktop_clear and self.brain.sticky_notes:
            vis_notes = [
                n
                for n, (_nid, nrect, _btn) in zip(
                    self.brain.sticky_notes,
                    self.renderer.get_sticky_note_rects(self.brain.sticky_notes, (vr.left, vr.top)),
                )
                if dirty_reg.intersects(nrect.adjusted(-6, -6, 8, 8))
            ]
            if vis_notes:
                self.renderer.draw_sticky_notes(painter, vis_notes, overlay_origin=(vr.left, vr.top))
        if self.brain.vb_court_progress > 0.02:
            nx_l = int(self.brain.vb_net_x - vr.left)
            gy_l = int(self.world.taskbar.top - vr.top)
            nh_l = int(self.brain.vb_net_height)
            net_q = QRect(nx_l - 76, gy_l - nh_l - 48, 152, nh_l + 54)
            if dirty_reg.intersects(net_q):
                self.renderer.draw_volleyball_court(
                    painter,
                    self.world.primary_rect,
                    self.world.taskbar,
                    net_x=self.brain.vb_net_x,
                    net_h=self.brain.vb_net_height,
                    progress=self.brain.vb_court_progress,
                    score_pet=self.brain.vb_score_pet,
                    score_user=self.brain.vb_score_user,
                    overlay_origin=(vr.left, vr.top),
                )
        is_working_at_desk = (
            self.brain.state == "CODE_LAPTOP" and self.brain._is_at_work_desk(self.world)
        )
        wd = self.world.work_desk
        desk_qrect = QRect(wd.left - vr.left - 8, wd.top - vr.top - 16, wd.width + 16, wd.height + 20)
        # When Clawd sits at its desk, draw Clawd first so its legs tuck naturally BEHIND the wooden desk!
        if not is_working_at_desk and dirty_reg.intersects(desk_qrect):
            self.renderer.draw_work_desk(
                painter,
                self.world.work_desk,
                overlay_origin=(vr.left, vr.top),
                is_working=False,
                anim_t=self.brain.anim_t,
                is_night=is_night,
            )
        # Draw Clawd's cozy Music Chill Spot above '^' across ALL tabs/apps, EXCEPT hidden when the '^' dropdown covers it!
        ms = self.world.music_spot
        music_spot_covered = (self.world.tray_overflow_rect is not None) or self.world.is_fullscreen_app
        ms_qrect = QRect(ms.left - vr.left - 12, ms.top - vr.top - 22, ms.width + 24, ms.height + 28)
        if not music_spot_covered and dirty_reg.intersects(ms_qrect):
            self.renderer.draw_music_spot(
                painter,
                ms,
                overlay_origin=(vr.left, vr.top),
                is_playing=(
                    self.cfg.enable_music_dance
                    and self.brain.state == "MUSIC_DANCE"
                    and self.brain._is_at_music_spot(self.world)
                ),
                anim_t=self.brain.anim_t,
                music_peak=self.brain.music_peak,
            )
        bed_covered = self._is_bed_covered_by_window()
        in_visible_bed = (
            self.brain.state == "SLEEP"
            and self.brain.sleeping_bed_rect is not None
            and not bed_covered
        )
        at_visible_water = (
            self.brain.state == "COFFEE"
            and self.brain.active_water_rect is not None
            and self.brain._find_water_icon(self.world) is not None
            and not self._is_rect_covered_by_window(self.brain.active_water_rect)
        )
        at_visible_dining = (
            self.brain.state == "SNACK"
            and self.brain.active_dining_rect is not None
            and self.brain._find_dining_icon(self.world) is not None
            and not self._is_rect_covered_by_window(self.brain.active_dining_rect)
        )
        at_visible_study = (
            self.brain.state == "READING"
            and self.brain.active_study_rect is not None
            and self.brain._find_study_icon(self.world) is not None
            and not self._is_rect_covered_by_window(self.brain.active_study_rect)
        )
        hidden_at_desktop_furniture = self._is_hidden_at_desktop_furniture()
        on_ground = (
            self.brain.attached_obj_id is None
            and not self.brain.is_dragging
            and abs((self.brain.y + self.brain.pet_h) - self.world.taskbar.top) <= 6.0
        )
        if (
            self.cfg.enable_weather_fx
            and on_ground
            and not hidden_at_desktop_furniture
            and self.brain.state not in (
                "RAIN_CLOUD", "SLEEP", "KITE_FLYING", "MORTAR", "BALL_PLAY", "MUSIC_DANCE",
                "HOP", "FALL", "THROWN", "DRAGGED", "CLIMB", "PEEK", "BACKFLIP", "CHASE_BONE",
            )
        ):
            self.renderer.draw_weather_fx(
                painter,
                pet_x=self.brain.x,
                pet_y=self.brain.y,
                condition=self.weather_service.condition,
                is_night=self.weather_service.is_night,
                anim_t=self.brain.anim_t,
                overlay_origin=(vr.left, vr.top),
            )
        if not hidden_at_desktop_furniture:
            eff_occ = self.brain.occlusion_rect
            if eff_occ is None and self.world.tray_overflow_rect is not None:
                # If the '^' tray dropdown is open over Clawd (e.g. while listening to music), clip Clawd behind it!
                if self.brain.hitbox().intersects(self.world.tray_overflow_rect):
                    eff_occ = self.world.tray_overflow_rect
            self.renderer.draw(
                painter,
                x=self.brain.x,
                y=self.brain.y,
                state=self.brain.state,
                facing=self.brain.facing,
                anim_t=self.brain.anim_t,
                look_target=self.brain.look_target,
                tilt_deg=self.brain.tilt_deg,
                expression=self.brain.expression,
                occlusion_rect=eff_occ,
                overlay_origin=(vr.left, vr.top),
                canvas_size=(vr.width, vr.height),
                speech_text=self.brain.speech_text,
                show_speech=(self.cfg.show_speech_bubbles and not self.quick_chat.isVisible()),
                travel_style=self.brain.travel_style,
                travel_phase=self.brain.travel_phase,
                trail_points=self.brain.trail_points,
                typing_cps=self.brain.typing_cps,
                at_work_desk=(is_working_at_desk or in_visible_bed or at_visible_water or at_visible_dining or at_visible_study),
                water_elapsed=self.brain.water_phase_elapsed,
                is_airborne=(
                    (self.brain.state == "MORTAR" and self.brain.mortar_hovering)
                    or (self.brain.state == "CHASE_BONE" and self.brain.bone_hovering)
                ),
                kite_phase=self.brain.kite_phase if self.brain.state == "KITE_FLYING" else "",
                level=self.brain.level,
                show_accessories=self.cfg.show_accessories,
                music_eq_bars=self.brain.music_eq_bars,
            )
        if self.cfg.enable_mini_cat and not self.world.is_fullscreen_app:
            cb_rect = self.renderer.get_cat_bed_rect(
                self.world.primary_rect, self.world.taskbar, (vr.left, vr.top)
            )
            cb_covered = (
                self.world.tray_overflow_rect is not None
                and self.world.tray_overflow_rect.intersects(
                    Rect(vr.left + cb_rect.left(), vr.top + cb_rect.top(), vr.left + cb_rect.right(), vr.top + cb_rect.bottom())
                )
            )
            if not cb_covered and dirty_reg.intersects(cb_rect.adjusted(-6, -24, 6, 6)):
                self.renderer.draw_cat_bed(
                    painter,
                    cb_rect,
                    is_sleeping=(self.brain.cat_state == "SLEEP"),
                    anim_t=self.brain.anim_t,
                )
            cat_q = QRect(int(self.brain.cat_x - vr.left) - 24, int(self.brain.cat_y - vr.top) - 24, 84, 72)
            cat_covered = (
                self.world.tray_overflow_rect is not None
                and self.world.tray_overflow_rect.intersects(
                    Rect(int(self.brain.cat_x) - 6, int(self.brain.cat_y) - 6, int(self.brain.cat_x) + 32, int(self.brain.cat_y) + 24)
                )
            )
            if not cat_covered and dirty_reg.intersects(cat_q):
                self.renderer.draw_mini_cat(
                    painter,
                    self.brain.cat_x,
                    self.brain.cat_y,
                    self.brain.cat_facing,
                    self.brain.cat_state,
                    self.brain.anim_t,
                    overlay_origin=(vr.left, vr.top),
                )
        if self.brain.state == "KITE_FLYING" and not hidden_at_desktop_furniture:
            self.renderer.draw_kite(
                painter,
                pet_x=self.brain.x,
                pet_y=self.brain.y,
                pet_w=self.renderer.width,
                pet_h=self.renderer.height,
                facing=self.brain.facing,
                kite_pos=(self.brain.kite_pos[0], self.brain.kite_pos[1]),
                kite_angle=self.brain.kite_angle,
                kite_phase=self.brain.kite_phase,
                anim_t=self.brain.anim_t,
                overlay_origin=(vr.left, vr.top),
                kite_style=self.brain.kite_style,
            )
        # Draw interactive overlays directly on top of Desktop furniture icons!
        if in_visible_bed and self.brain.bed_tuck_progress > 0.02:
            self.renderer.draw_bed_blanket_tuck(
                painter,
                self.brain.sleeping_bed_rect,
                overlay_origin=(vr.left, vr.top),
                tuck_progress=self.brain.bed_tuck_progress,
                anim_t=self.brain.anim_t,
            )
        if at_visible_water:
            self.renderer.draw_water_pour(
                painter,
                self.brain.active_water_rect,
                overlay_origin=(vr.left, vr.top),
                anim_t=self.brain.anim_t,
                water_elapsed=self.brain.water_phase_elapsed,
            )
        if at_visible_dining:
            self.renderer.draw_dining_feast(
                painter,
                self.brain.active_dining_rect,
                overlay_origin=(vr.left, vr.top),
                anim_t=self.brain.anim_t,
            )
        if at_visible_study:
            self.renderer.draw_study_desk_glow(
                painter,
                self.brain.active_study_rect,
                overlay_origin=(vr.left, vr.top),
                anim_t=self.brain.anim_t,
            )
        if is_working_at_desk:
            self.renderer.draw_work_desk(
                painter,
                self.world.work_desk,
                overlay_origin=(vr.left, vr.top),
                is_working=True,
                anim_t=self.brain.anim_t,
                is_night=is_night,
            )
        # Draw flying mortar shells & colorful firework explosions!
        if self.brain.mortar_shells or self.brain.explosions:
            self.renderer.draw_mortar_effects(
                painter,
                self.brain.mortar_shells,
                self.brain.explosions,
                overlay_origin=(vr.left, vr.top),
            )
        # Draw dog-bone & mini soccer-ball trays ONLY on Desktop (skip if outside dirty clip region!)
        if self._is_bone_tray_visible_on_desktop():
            bone_rect = self.renderer.get_bone_tray_rect(
                self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
            )
            if dirty_reg.intersects(bone_rect.adjusted(-4, -4, 4, 4)):
                self.renderer.draw_bone_tray(
                    painter,
                    bone_rect,
                    has_bone=(self.brain.bone_mode == "in_tray"),
                    anim_t=self.brain.anim_t,
                )
            ball_rect = self.renderer.get_ball_tray_rect(
                self.world.primary_rect, self.world.taskbar, self.world.work_desk, (vr.left, vr.top)
            )
            if dirty_reg.intersects(ball_rect.adjusted(-4, -4, 4, 4)):
                self.renderer.draw_ball_tray(
                    painter,
                    ball_rect,
                    has_ball=(self.brain.ball_mode == "in_tray"),
                    anim_t=self.brain.anim_t,
                )
        if self.brain.ball_mode != "in_tray":
            self.renderer.draw_ball_world(
                painter,
                self.brain.ball_pos[0],
                self.brain.ball_pos[1],
                angle_deg=self.brain.ball_angle,
                overlay_origin=(vr.left, vr.top),
                radius=8.5 if self.brain.ball_mode == "returning_to_tray" else 10.5,
            )
        if self.brain.ball_popups:
            self.renderer.draw_ball_popups(painter, self.brain.ball_popups, overlay_origin=(vr.left, vr.top))
        # Draw held bone on cursor, thrown bone flying/resting, or bone carried in Clawd's mouth!
        if self.brain.bone_mode == "held":
            self.renderer.draw_held_bone(
                painter,
                self.world.mouse_pos,
                overlay_origin=(vr.left, vr.top),
                anim_t=self.brain.anim_t,
            )
        elif self.brain.bone_mode in ("thrown", "carried_to_mouse", "returning_to_tray"):
            bx, by = self.brain.bone_pos
            self.renderer.draw_world_bone(
                painter,
                bx,
                by,
                angle_deg=self.brain.bone_angle,
                overlay_origin=(vr.left, vr.top),
                scale=1.05 if self.brain.bone_mode != "thrown" else 1.25,
            )
        # Status HUD is rendered by its dedicated StatusHudWindow for 100% reliable visibility!
        painter.end()
