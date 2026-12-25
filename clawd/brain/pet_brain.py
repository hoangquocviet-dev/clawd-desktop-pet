"""Trạng thái chung và vòng lặp từng khung hình của Clawd."""

from __future__ import annotations

import datetime
import math
import random
from typing import Optional, Tuple

from clawd.brain.ai_actions import AIActionsMixin
from clawd.brain.autonomy import AutonomyMixin
from clawd.brain.ball import BallMixin
from clawd.brain.bone import BoneMixin
from clawd.brain.directive import AIDirective, ALL_TRICK_STATES
from clawd.brain.furniture import FurnitureMixin
from clawd.brain.hiding import HidingMixin
from clawd.brain.interaction import InteractionMixin
from clawd.brain.kite import KiteMixin
from clawd.brain.mortar import MortarMixin
from clawd.brain.movement import MovementMixin
from clawd.brain.notes import NotesMixin
from clawd.brain.puppy import PuppyMixin
from clawd.brain.reminders import RemindersMixin
from clawd.brain.speech import SpeechMixin
from clawd.brain.stats import StatsMixin
from clawd.config import PetConfig
from clawd.system.visual_ledge import is_visual_ledge_still_there
from clawd.system.world import Rect, ScreenObject, WorldSnapshot


class PetBrain(StatsMixin, NotesMixin, RemindersMixin, SpeechMixin, InteractionMixin, FurnitureMixin, AIActionsMixin, MovementMixin, HidingMixin, BoneMixin, BallMixin, PuppyMixin, KiteMixin, MortarMixin, AutonomyMixin):
    """60fps Local Physics + FSM + Stealth/Peeking + Window Riding + Popup Reactions."""

    GRAVITY = 1200.0
    WALK_SPEED = 62.0
    RUN_SPEED = 135.0
    CLIMB_SPEED = 58.0

    def __init__(self, cfg: PetConfig, pet_w: float, pet_h: float) -> None:
        self.cfg = cfg
        self.pet_w = pet_w
        self.pet_h = pet_h

        self.x: float = 300.0
        self.y: float = 200.0
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.facing: int = 1
        self.tilt_deg: float = 0.0

        self.state: str = "FALL"
        self.expression: str = "normal"
        self.anim_t: float = 0.0
        self.state_timer: float = 0.0

        # Speech bubble
        self.speech_text: str = ""
        self.speech_timer: float = 0.0

        # Surface attachment (for riding windows when user drags them)
        self.attached_obj_id: Optional[str] = None
        self.attached_last_rect: Optional[Rect] = None
        self.visual_ledge_obj: Optional[ScreenObject] = None
        self._visual_ledge_fg_hwnd: int = 0
        self._ledge_check_accum: float = 0.0
        self.dpr: float = 1.0

        # Target / navigation
        self.target_x: Optional[float] = None
        self.target_y: Optional[float] = None
        self.target_obj_id: Optional[str] = None
        self.next_action_on_arrive: Optional[str] = None

        # Stealth / Peeking state (smooth multi-phase: enter_hide -> peeking -> ducking -> emerge)
        self.occlusion_rect: Optional[Rect] = None
        self.peek_side: str = "top"  # "top" | "left" | "right" | "taskbar" | "bezel_left" | "bezel_right"
        self.peek_phase: str = "enter_hide"
        self.peek_sub_timer: float = 0.0
        self._peek_anchor_x: float = 0.0
        self._peek_anchor_y: float = 0.0

        # Climbing state
        self.climb_side: str = "left"

        # Smooth traversal state (run_jump / rocket / parachute — never teleports!)
        self.travel_style: str = "none"  # "none" | "run_jump" | "rocket" | "parachute"
        self.travel_phase: str = "air"  # "windup" | "air" | "land"
        self.trail_points: list[Tuple[float, float, float]] = []
        self._trail_emit_accum: float = 0.0
        self._hop_start: Tuple[float, float] = (0.0, 0.0)
        self._hop_end: Tuple[float, float] = (0.0, 0.0)
        self._hop_elapsed: float = 0.0
        self._hop_duration: float = 0.65
        self._hop_windup_time: float = 0.22
        self._hop_land_time: float = 0.14
        self._hop_target_obj_id: Optional[str] = None
        self._hop_after_duration: float = 5.0
        self._hop_on_arrive: str = "sit"  # "sit" | "climb" | "peek"
        self._hop_peek_side: str = "auto"

        # Mouse interaction & physics flair tracking
        self.is_dragging: bool = False
        self._drag_offset: Tuple[float, float] = (0.0, 0.0)
        self._prev_mouse: Tuple[int, int] = (0, 0)
        self._mouse_shake_energy: float = 0.0
        self.look_target: Tuple[float, float] = (500.0, 500.0)
        self._drag_speed_smooth: float = 0.0
        self._fall_elapsed: float = 0.0
        self._fall_style_decided: bool = False
        self._throw_bounces: int = 0
        self._throw_elapsed: float = 0.0
        self._throw_hit_wall: bool = False
        self._click_combo: int = 0
        self._last_click_ts: float = 0.0
        self._pet_rub_energy: float = 0.0
        self._pet_rub_cooldown: float = 0.0
        self._time_cue_last_hour: int = -1

        # Backflip & sleep tracking
        self._flip_base_y: float = 0.0
        self._flip_elapsed: float = 0.0
        self._flip_duration: float = 0.78
        self._sleep_from_afk: bool = False
        self.bed_tuck_progress: float = 0.0  # 0..1 smooth blanket pull-up animation on Clawd Bed icon
        self.sleeping_bed_rect: Optional[Rect] = None
        self.active_water_rect: Optional[Rect] = None
        self.water_phase_elapsed: float = 0.0
        self.active_dining_rect: Optional[Rect] = None
        self.active_study_rect: Optional[Rect] = None
        self._last_known_bed_rect: Optional[Rect] = None
        self._last_known_water_rect: Optional[Rect] = None
        self._last_known_dining_rect: Optional[Rect] = None
        self._last_known_study_rect: Optional[Rect] = None
        self.study_min_lock_timer: float = 0.0
        self.study_speech_requested: bool = False
        self._study_refresh_timer: float = 0.0
        self.learned_speech_lines: dict[str, list[str]] = {}
        self._load_learned_speech_lines()

        # Pomodoro, typing-sync & persistent Vital stats (0..100) + Stubbornness (Bướng) + Level/EXP
        self.health: float = 100.0
        self.hunger: float = 86.0
        self.thirst: float = 82.0
        self.energy: float = 90.0
        self.stubborn: float = 0.0  # 0..100; >= 80% triggers MORTAR mode!
        self.level: int = 1
        self.exp: int = 0
        self._load_stats()
        self._stats_save_accum: float = 0.0
        self._need_auto_cooldown: float = 0.0
        self._need_warn_cooldown: float = 0.0
        self.work_seconds: float = 0.0
        self._sleep_climb_queue: list[Tuple[float, float]] = []
        self._sleep_climb_nap_dur: float = 600.0

        # Mortar cannon projectiles & firework explosions
        self.mortar_shells: list[dict] = []
        self.explosions: list[dict] = []
        self._mortar_fire_cooldown: float = 0.0
        self.mortar_hovering: bool = False
        self.mortar_rage_active: bool = False
        # Dog-bone fetch & lure state ("in_tray" | "held" | "thrown" | "carried_to_mouse" | "returning_to_tray")
        self.bone_mode: str = "in_tray"
        self.bone_pos: list[float] = [30.0, 900.0]
        self.bone_vel: list[float] = [0.0, 0.0]
        self.bone_angle: float = 0.0
        self.bone_store_after_fetch: bool = False
        self.bone_tray_center: Tuple[float, float] = (31.0, 1000.0)
        self._bone_pending_need: Optional[str] = None
        self.bone_hovering: bool = False
        self._bone_fly_speed: float = 0.0
        self._bone_bark_cooldown: float = 0.0
        # Kite flying mini-activity state ("run_launch" -> "hover_play" -> "falling" -> repeat!)
        self.kite_phase: str = "run_launch"
        self.kite_style: str = "classic"
        self._pending_kite_style: Optional[str] = None
        self.kite_pos: list[float] = [300.0, 800.0]
        self.kite_height: float = 28.0
        self.kite_target_height: float = 210.0
        self.kite_hover_timer: float = 0.0
        self.kite_angle: float = 0.0
        # Volleyball 1v1 (Clawd vs Mouse) mini-game:
        # "in_tray" | "setup_run" | "serve" | "rally" | "point_pause" | "fetching_to_tray" | "returning_to_tray"
        self.ball_mode: str = "in_tray"
        self.ball_pos: list[float] = [78.0, 900.0]
        self.ball_vel: list[float] = [0.0, 0.0]
        self.ball_angle: float = 0.0
        self.ball_combo: int = 0
        self.ball_best_combo: int = 0
        self.vb_score_pet: int = 0
        self.vb_score_user: int = 0
        self.vb_court_progress: float = 0.0  # 0..1 animated net & court line setup!
        self.vb_net_x: float = 960.0
        self.vb_net_h: float = 92.0
        self._vb_setup_phase: str = "to_tray"  # "to_tray" | "to_net" | "to_serve"
        self._vb_pause_timer: float = 0.0
        self.ball_popups: list[dict] = []
        self.ball_tray_center: Tuple[float, float] = (77.0, 1000.0)
        self.ball_store_after_catch: bool = False
        self._ball_pending_need: Optional[str] = None
        self._ball_kick_cooldown: float = 0.0
        self._dog_kick_cooldown: float = 0.0
        self._ball_next_hitter: str = "clawd"  # "clawd" | "dog"
        self._ball_cursor_hit_cd: float = 0.0
        self._ball_idle_timer: float = 0.0
        # Live music dance state
        self.music_peak: float = 0.0
        self.music_eq_bars: list[float] = [0.1, 0.1, 0.1, 0.1, 0.1]
        # Mini pixel puppy companion
        self.cat_x: float = 260.0
        self.cat_y: float = 900.0
        self.cat_vy: float = 0.0
        self.cat_facing: int = 1
        self.cat_state: str = "SIT"  # "SIT" | "WALK" | "SLEEP" | "MUSIC" | "PLAY" | "JUMP"
        # Sticky Notes & Countdown Timers
        self.sticky_notes: list[dict] = []
        self.reminders: list[dict] = []
        self.fired_reminders: list[str] = []
        self._reminder_ring_until: float = 0.0
        self._load_sticky_notes()
        self._load_reminders()
        self.typing_cps: float = 0.0
        self._typing_focus_timer: float = 0.0  # Stay focused at desk while typing (no random tricks!)
        self._typing_sync_speech_cooldown: float = 0.0
        self._pomodoro_followup_coffee: bool = False

        # Cooldowns & variety tracking
        self._popup_react_cooldown: float = 0.0
        self._last_popup_reaction: str = ""
        self._last_auto_action: str = ""
        self._recent_speech: list[str] = []
        self._autonomous: bool = False
        self._last_speech_t: float = -9999.0
        self._last_touch_t: float = -9999.0
        self._furniture_scan_accum: float = 1.0
        self._own_furniture_seen: set[str] = set()
        self._pending_ai_directive: Optional[AIDirective] = None
        self._activity_after_landing: Optional[str] = None
        self._initialized: bool = False

    def _is_hard_locked(self) -> bool:
        """Physics & user-interaction animations (and MORTAR rage!) that must NEVER be interrupted."""
        if self.state == "READING" and self.active_study_rect is not None and self.study_min_lock_timer > 0.0:
            return True
        return self.is_dragging or self.state in (
            "DRAGGED",
            "THROWN",
            "FALL",
            "HOP",
            "BACKFLIP",
            "DIZZY",
            "SQUISH",
            "STARTLED",
            "CLIMB",
            "PEEK",
            "MORTAR",
            "CHASE_BONE",
            "BALL_PLAY",
        )

    def _is_animation_locked(self) -> bool:
        """Any ongoing animation/activity that should finish before AI/popup can switch state."""
        if self._is_hard_locked():
            return True
        if self.state in ALL_TRICK_STATES or self.state in ("HAPPY", "SLEEP", "CHASE_MOUSE", "RUN", "MUSIC_DANCE"):
            return True
        return False

    def set_size(self, w: float, h: float) -> None:
        self.pet_w = w
        self.pet_h = h

    def step(
        self,
        dt: float,
        world: WorldSnapshot,
        typing_cps: float = 0.0,
        music_playing: bool = False,
        music_peak: float = 0.0,
        music_eq_bars: Optional[list[float]] = None,
    ) -> None:
        self._autonomous = True
        try:
            self._step_frame(dt, world, typing_cps, music_playing, music_peak, music_eq_bars)
        finally:
            self._autonomous = False

    def _step_frame(
        self,
        dt: float,
        world: WorldSnapshot,
        typing_cps: float,
        music_playing: bool,
        music_peak: float,
        music_eq_bars: Optional[list[float]],
    ) -> None:
        dt = min(dt, 0.05)
        self.anim_t += dt
        self.typing_cps = max(0.0, float(typing_cps))
        self.music_peak = float(music_peak)
        if music_eq_bars:
            self.music_eq_bars = list(music_eq_bars)
        self._remember_furniture(dt, world)
        tucked_away = self.cfg.focus_mode or world.is_fullscreen_app
        self._step_reminders(world)
        if self.cfg.enable_mini_cat:
            self._step_mini_cat(dt, world)
        # Auto-dance at the cozy Music Chill Spot (above '^' tray button) when real system music plays!
        # Priority: chilling to music ALWAYS takes precedence over typing-sync coding!
        if (
            self.cfg.enable_music_dance
            and music_playing
            and not self._is_hard_locked()
            and self.state in ("IDLE", "SIT", "WALK", "HEADPHONES", "DANCE", "CODE_LAPTOP")
            and not tucked_away
        ):
            self._typing_focus_timer = 0.0
            self.go_to_music_spot(world, say_line=False)
        elif self.state == "MUSIC_DANCE":
            if music_playing and self.cfg.enable_music_dance:
                self.state_timer = max(self.state_timer, 1.5)
                # Gentle, slow Lo-Fi chill head nod (no wild jumping!)
                self.tilt_deg = math.sin(self.anim_t * 2.6) * 3.5
            else:
                self.state = "IDLE"
                self.state_timer = 2.0
                self.tilt_deg = 0.0
        if self._typing_sync_speech_cooldown > 0:
            self._typing_sync_speech_cooldown -= dt
        if self.speech_timer > 0:
            self.speech_timer -= dt
            if self.speech_timer <= 0:
                self.speech_text = ""
        if self._popup_react_cooldown > 0:
            self._popup_react_cooldown -= dt
        if self._need_auto_cooldown > 0:
            self._need_auto_cooldown -= dt
        if self._need_warn_cooldown > 0:
            self._need_warn_cooldown -= dt

        # Synchronized realistic physiology for Ăn / Nước / Ngủ:
        # While sleeping, hunger & thirst drain 3x slower; while active/working out, they burn faster!
        is_sleeping = (self.state == "SLEEP")
        active_burn = 0.33 if is_sleeping else (1.45 if self.state in ("WORKOUT", "SKATEBOARD", "DANCE", "RUN", "HOP") else 1.0)

        if self.state == "SNACK":
            rate = 3.8 if self.active_dining_rect is not None else 2.2
            self.hunger = min(100.0, self.hunger + rate * dt)
            # Warm soup/meal also refreshes thirst & energy gently
            self.thirst = min(100.0, self.thirst + 0.4 * dt)
            self.energy = min(100.0, self.energy + 0.3 * dt)
        elif not tucked_away:
            self.hunger = max(0.0, self.hunger - 0.026 * active_burn * dt)

        if self.state == "COFFEE":
            if self.active_water_rect is not None:
                # Only refill thirst gradually while Clawd is actually gulping the cup (2.4..5.6s -> ~+38-40% per cup)!
                if 2.4 <= self.water_phase_elapsed <= 5.8:
                    self.thirst = min(100.0, self.thirst + 11.5 * dt)
                    self.energy = min(100.0, self.energy + 0.8 * dt)
            else:
                self.thirst = min(100.0, self.thirst + 2.5 * dt)
        elif not tucked_away:
            self.thirst = max(0.0, self.thirst - 0.034 * active_burn * dt)

        if is_sleeping:
            self.energy = min(100.0, self.energy + 0.55 * dt)
        elif not tucked_away:
            drain = 0.032 if self.state in ("CODE_LAPTOP", "WORKOUT", "SKATEBOARD", "DANCE", "RUN") else 0.020
            self.energy = max(0.0, self.energy - drain * dt)

        # Health (HP) tracks overall care behind the scenes
        low_count = sum(1 for v in (self.hunger, self.thirst, self.energy) if v < 20.0)
        if low_count > 0:
            if not tucked_away:
                self.health = max(5.0, self.health - 0.06 * low_count * dt)
        elif self.hunger >= 45.0 and self.thirst >= 45.0 and self.energy >= 40.0:
            self.health = min(100.0, self.health + 0.12 * dt)

        # Natural gradual cooldown of stubbornness (Bướng)
        if self.stubborn > 0.0:
            cool_rate = 0.35 if self.state == "MORTAR" else 0.18
            self.stubborn = max(0.0, self.stubborn - cool_rate * dt)

        if tucked_away:
            self.mortar_shells = []
        else:
            self._step_unattended_toy(dt, world)
        if self.state != "FALL":
            self._activity_after_landing = None
        # Update flying mortar shells & firework explosions at 60fps
        self._step_mortar_projectiles(dt, world)
        # Update soccer ball physics & floating combo popups at 60fps
        self._step_ball_physics(dt, world)

        # Hysteresis latch for MORTAR rage: turns ON at >= 80%, stays ON until strictly < 65%!
        if self.stubborn >= 80.0:
            self.mortar_rage_active = True
        elif self.stubborn < 65.0:
            self.mortar_rage_active = False

        # Trigger (or resume after getting knocked down/dizzy!) MORTAR mode while rage is active!
        if (
            self.mortar_rage_active
            and not self.bone_active
            and self.ball_mode == "in_tray"
            and self.state != "MORTAR"
            and not self.is_dragging
            and self.state not in ("DRAGGED", "THROWN", "FALL", "HOP", "DIZZY")
            and not tucked_away
        ):
            self.occlusion_rect = None
            self.attached_obj_id = None
            self._typing_focus_timer = 0.0
            self.vx = 0.0
            self.vy = 0.0
            self.tilt_deg = 0.0
            self.state = "MORTAR"
            self.expression = "angry"
            self.state_timer = 12.0
            self._mortar_fire_cooldown = 0.45
            if self.speech_timer <= 0.3:
                self.say(
                    random.choice([
                        "Tức rồi nha! Tên lửa tầm nhiệt đuổi chuột bạn luôn!",
                        "Chưa dưới 65% là tui vẫn bắn tiếp đó!",
                        "Chạy đâu cho thoát, tên lửa tầm nhiệt khai hỏa!",
                    ]),
                    4.0,
                )

        # Persist stats every 15s so restarting Clawd remembers its true condition
        self._stats_save_accum += dt
        if self._stats_save_accum >= 15.0:
            self._stats_save_accum = 0.0
            self.save_stats()

        # Self-aware needs system:
        # 1) Urgent (< 25%, synced with red HUD alert!): Clawd automatically goes to drink / eat / sleep!
        if (
            self._need_auto_cooldown <= 0
            and not self._is_hard_locked()
            and (self.state not in ("SLEEP", "COFFEE", "SNACK") or (self.state == "SLEEP" and self._sleep_from_afk))
            and not tucked_away
            and self._typing_focus_timer <= 0
        ):
            if self.thirst < 25.0:
                self._need_auto_cooldown = 75.0
                self.go_to_water_icon(world, say_line=True)
                return
            if self.hunger < 25.0:
                self._need_auto_cooldown = 75.0
                self.go_to_dining_icon(world, say_line=True)
                return
            if self.energy < 25.0 and self.state != "SLEEP":
                self._need_auto_cooldown = 60.0
                if self._find_bed_icon(world) is not None or self._last_known_bed_rect is not None:
                    self.go_to_sleep_bed(world, duration=None, say_line=True)
                    return
                elif self.attached_obj_id is None and self.y + self.pet_h >= world.taskbar.top - 20.0:
                    self._nap_on_taskbar()
                    return
                elif self._need_warn_cooldown <= 0:
                    self._need_warn_cooldown = 45.0
                    self.say("Buồn ngủ ríu mắt rồi, cho tui về Desktop ngủ đi~", 4.5, from_ai=True)

        # 2) Early warning (< 30%): Clawd naturally mentions it's getting thirsty / hungry / sleepy
        if (
            self._need_warn_cooldown <= 0
            and not self._is_hard_locked()
            and not tucked_away
            and self.state not in ("SLEEP", "COFFEE", "SNACK")
            and self.speech_timer <= 0
        ):
            if self.thirst < 30.0:
                self._need_warn_cooldown = 45.0
                self.say("Hơi khát nước rồi đó, sắp phải đi uống nước thôi~", 4.0)
            elif self.hunger < 30.0:
                self._need_warn_cooldown = 45.0
                self.say("Bụng bắt đầu kêu rột rột rồi nè...", 4.0)
            elif self.energy < 30.0:
                self._need_warn_cooldown = 50.0
                self.say("Ngáp... hơi buồn ngủ rồi đó nha~", 4.0)
        if self.state != "SLEEP":
            self.sleeping_bed_rect = None
            self.bed_tuck_progress = 0.0
        if self.state != "COFFEE":
            self.active_water_rect = None
            self.water_phase_elapsed = 0.0
        if self.state != "SNACK":
            self.active_dining_rect = None

        # Pomodoro continuous-work tracker (resets automatically after 3 min AFK break)
        if self.cfg.enable_pomodoro:
            if world.idle_seconds >= 180.0:
                self.work_seconds = 0.0
            elif world.idle_seconds < 15.0:
                self.work_seconds += dt
            if (
                self.work_seconds >= max(5, self.cfg.pomodoro_minutes) * 60.0
                and not self._is_hard_locked()
                and not self.cfg.focus_mode
            ):
                self.trigger_pomodoro_break(world)

        # Age and prune smoke/dust trail particles
        if self.trail_points:
            self.trail_points = [
                (tx, ty, age + dt) for (tx, ty, age) in self.trail_points if age + dt < 0.55
            ]

        # Initial entrance animation: jump right out of 'Clawd Pet' Desktop icon -> land playfully on Taskbar!
        if not self._initialized:
            self._initialized = True
            clawd_icon = next(
                (ic for ic in world.desktop_icons if "clawd" in ic.title.lower()),
                None,
            )
            hour = datetime.datetime.now().hour
            self._time_cue_last_hour = hour
            if self.learned_speech_lines.get("GREETING"):
                greetings = self.learned_speech_lines["GREETING"]
            elif 5 <= hour < 11:
                greetings = [
                    "Chào buổi sáng! Làm ly cà phê khởi động ngày mới nha~",
                    "Tadaa! Sáng nay tụi mình làm gì thế?",
                ]
            elif 11 <= hour < 14:
                greetings = [
                    "Chào buổi trưa! Nhớ ăn cơm nghỉ trưa chút nha~",
                    "Tadaa! Clawd có mặt rồi đây~",
                ]
            elif 22 <= hour or hour < 5:
                greetings = [
                    "Khuya rồi đó! Bật đèn bàn lên làm nốt rồi ngủ sớm nha~",
                    "Cú đêm hả? Tui bật đèn bàn ngồi canh cùng bạn~",
                ]
            else:
                greetings = [
                    "Tadaa! Tui nhảy ra từ icon đây~",
                    "Xin chào! Hôm nay tụi mình làm gì thế?",
                    "Clawd có mặt! Đi dạo một vòng nào~",
                ]
            land_y = float(world.taskbar.top - self.pet_h)
            taskbar_obj = ScreenObject(id="taskbar_spawn", kind="taskbar", rect=world.taskbar)
            if clawd_icon is not None:
                # Spawn right inside its own Desktop icon, then hop smoothly onto the Taskbar to play!
                self.x = clawd_icon.rect.cx - self.pet_w / 2.0
                self.y = clawd_icon.rect.cy - self.pet_h / 2.0
                self.trail_points.append((clawd_icon.rect.cx, clawd_icon.rect.cy, 0.0))
                dest_x = max(
                    world.primary_rect.left + 80.0,
                    min(world.primary_rect.right - 120.0, clawd_icon.rect.cx + 150.0),
                )
                self._jump_to_ledge(
                    taskbar_obj,
                    world,
                    duration=4.5,
                    on_arrive="arrive_play",
                    dest_override=(dest_x, land_y),
                )
                self.say(random.choice(greetings), 4.0)
            else:
                # Desktop covered -> glide down gently with parachute onto Taskbar
                dest_x = world.primary_rect.cx + random.uniform(-160.0, 160.0)
                self.x = dest_x + random.uniform(-35.0, 35.0)
                self.y = max(world.primary_rect.top + 30.0, land_y - 240.0)
                self._jump_to_ledge(
                    taskbar_obj,
                    world,
                    duration=4.5,
                    on_arrive="arrive_play",
                    dest_override=(dest_x, land_y),
                )
                self.say(random.choice(greetings[1:]), 4.0)

        if self._typing_focus_timer > 0:
            self._typing_focus_timer = max(0.0, self._typing_focus_timer - dt)

        # Typing Focus Mode: whenever you type, Clawd flies back to its desk above the Start button
        # (EXCEPT when deeply asleep OR in MORTAR rage — angry Clawd refuses to go code!)
        if (
            self.cfg.enable_typing_sync
            and not (self.cfg.enable_music_dance and music_playing)
            and self.state != "MUSIC_DANCE"
            and not tucked_away
            and not self._is_hard_locked()
            and self.state != "SLEEP"
            and self.active_study_rect is None
            and self.active_dining_rect is None
            and self.active_water_rect is None
            and not self.mortar_rage_active
            and self.stubborn < 80.0
        ):
            if self.typing_cps >= 1.8:
                self._typing_focus_timer = 14.0
                if not self._is_at_work_desk(world):
                    self.go_to_work_desk(world, say_line=True)
                    return
                elif self.state != "CODE_LAPTOP":
                    self.occlusion_rect = None
                    self.vx = 0.0
                    self.tilt_deg = 0.0
                    self.state = "CODE_LAPTOP"
                    self.state_timer = 10.0
                else:
                    self.state_timer = max(self.state_timer, 6.0)

        mx, my = world.mouse_pos
        self.look_target = (float(mx), float(my))

        # Detect rapid mouse shake near pet vs gentle head-petting rub right on Clawd!
        mdx = mx - self._prev_mouse[0]
        mdy = my - self._prev_mouse[1]
        self._prev_mouse = (mx, my)
        mouse_speed = math.hypot(mdx, mdy)
        dist_to_mouse = math.hypot(mx - (self.x + self.pet_w / 2), my - (self.y + self.pet_h / 2))
        over_clawd = self.hitbox().contains(mx, my)

        if self._pet_rub_cooldown > 0:
            self._pet_rub_cooldown -= dt

        if over_clawd and 3.0 <= mouse_speed <= 26.0 and not self.is_dragging:
            # Gentle rubbing right over Clawd's head -> affectionate petting!
            self._pet_rub_energy += dt * 2.2
            self._mouse_shake_energy = max(0.0, self._mouse_shake_energy - dt * 2.5)
        else:
            self._pet_rub_energy = max(0.0, self._pet_rub_energy - dt * 1.4)
            if dist_to_mouse < 130 and mouse_speed > 38:
                self._mouse_shake_energy += dt * 4.0
            else:
                self._mouse_shake_energy = max(0.0, self._mouse_shake_energy - dt * 1.8)

        # Trigger affectionate head-pat reaction when rubbed gently!
        if (
            self._pet_rub_energy >= 0.85
            and self._pet_rub_cooldown <= 0
            and not self._is_hard_locked()
            and self.state != "HAPPY"
        ):
            self._pet_rub_energy = 0.0
            self._pet_rub_cooldown = 7.0
            self.stubborn = max(0.0, self.stubborn - 6.0)
            self.occlusion_rect = None
            self.vx = 0.0
            self.state = "HAPPY"
            self.expression = "happy"
            self.state_timer = 2.8
            self.say(
                random.choice([
                    "Ê thích quá, vuốt nữa đi~",
                    "Hehe êm quá trời!",
                    "Vuốt đầu là nạp đầy năng lượng liền~",
                ]),
                3.0,
                important=True,
            )

        # Gentle once-per-hour lunch / late-night care cue when idle
        cur_hour = datetime.datetime.now().hour
        if cur_hour != self._time_cue_last_hour and not self._is_hard_locked() and self.speech_timer <= 0:
            self._time_cue_last_hour = cur_hour
            if cur_hour == 12:
                self.say("12 giờ trưa rồi, nhớ ăn cơm nghỉ trưa nha bạn!", 6.0, from_ai=True, important=True)
            elif cur_hour == 23:
                self.say("23 giờ rồi đó, nhớ đi ngủ sớm giữ sức khỏe nha~", 6.0, from_ai=True, important=True)

        if self.is_dragging:
            # Emit wind trail when swung rapidly while held
            if self._drag_speed_smooth > 360:
                self._emit_trail(dt, interval=0.05)
            return

        # Focus mode or Fullscreen app: quietly sit in bottom-right corner
        if tucked_away:
            if self.bone_mode != "in_tray" or self.ball_mode != "in_tray":
                self._put_toys_away()
                self.travel_style = "none"
            self._update_focus_corner(dt, world)
            return

        # React flexibly to newly opened popup/dialog — NEVER interrupt any active animation!
        if (
            world.new_popups
            and self._popup_react_cooldown <= 0
            and not self._is_animation_locked()
        ):
            popup = world.new_popups[0]
            self._react_to_new_popup(popup, world)
            return

        # Startled by rapid mouse shaking — NEVER interrupt throws, falls, hops, tricks, or peek!
        if self._mouse_shake_energy > 1.2 and not self._is_animation_locked():
            self._mouse_shake_energy = 0.0
            self.state = "STARTLED"
            self.state_timer = 0.65
            self.vx = 0.0
            self.say("Á! Đừng lắc chuột thế!", 2.8, important=True)
            return

        # Invalidate custom visual ledge if user switched to a different window/app!
        cur_fg_hwnd = world.foreground_window.hwnd if world.foreground_window else 0
        if self.visual_ledge_obj is not None and self._visual_ledge_fg_hwnd and cur_fg_hwnd != self._visual_ledge_fg_hwnd:
            self.visual_ledge_obj = None

        # Periodically verify (~0.4s) that a visual/UI ledge under Clawd's feet hasn't scrolled away!
        if (
            self.attached_obj_id
            and self.state not in ("DRAGGED", "FALL", "THROWN", "HOP", "BACKFLIP", "CLIMB", "PEEK")
        ):
            att_check = (
                self.visual_ledge_obj
                if self.attached_obj_id == "visual_ledge"
                else world.find_by_id(self.attached_obj_id)
            )
            if att_check is not None and att_check.kind == "ui_element":
                self._ledge_check_accum += dt
                if self._ledge_check_accum >= 0.42:
                    self._ledge_check_accum = 0.0
                    if not is_visual_ledge_still_there(
                        self.x + self.pet_w / 2.0,
                        float(att_check.rect.top),
                        pet_w=self.pet_w,
                        dpr=self.dpr,
                    ):
                        # The user scrolled the page/bubble away beneath Clawd!
                        # Clear visual_ledge so Clawd falls/parachutes cleanly down instead of catching a nearby hairline
                        self.visual_ledge_obj = None
                        self.attached_obj_id = None
                        self.attached_last_rect = None
                        self.occlusion_rect = None
                        self.state = "FALL"
                        self.travel_style = "none"
                        self._fall_elapsed = 0.0
                        self._fall_style_decided = False
                        self.vy = -40.0
                        self.say(random.choice(["Ối! Cuộn trang làm tui hụt chân!", "Ơ đất chạy đâu mất rồi?!"]), 2.6)

        # Track moving window if pet is attached to one
        if self.attached_obj_id:
            if self.attached_obj_id == "visual_ledge":
                attached = self.visual_ledge_obj
            else:
                attached = world.find_by_id(self.attached_obj_id)
            if attached is None:
                # If Clawd is sleeping or studying at desk when user Alt+Tabs to another app, STAY right there!
                if self.state == "SLEEP" or (self.state == "READING" and self.active_study_rect is not None):
                    pass
                else:
                    # Window or context menu disappeared! Gently parachute down if high up
                    self.attached_obj_id = None
                    self.attached_last_rect = None
                    self.occlusion_rect = None
                    if self.state not in ("FALL", "HOP"):
                        if (world.taskbar.top - (self.y + self.pet_h)) > 140:
                            dummy = ScreenObject(id="taskbar_land", kind="taskbar", rect=world.taskbar)
                            dest_x = max(
                                world.primary_rect.left + 20.0,
                                min(world.primary_rect.right - self.pet_w - 20.0, self.x),
                            )
                            self._jump_to_ledge(
                                dummy,
                                world,
                                duration=3.0,
                                dest_override=(dest_x, float(world.taskbar.top - self.pet_h)),
                            )
                        else:
                            self.state = "FALL"
                            self.vy = -80.0
            else:
                if self.attached_last_rect is not None:
                    dx = attached.rect.left - self.attached_last_rect.left
                    dy = attached.rect.top - self.attached_last_rect.top
                    if dx != 0 or dy != 0:
                        self.x += dx
                        self.y += dy
                        self.tilt_deg = max(-22.0, min(22.0, -dx * 0.8))
                        # If user flings the window super fast, Clawd slips off!
                        if math.hypot(dx, dy) > 85 and self.state != "PEEK":
                            self.attached_obj_id = None
                            self.occlusion_rect = None
                            self.state = "FALL"
                            self.vx = dx * 3.0
                            self.vy = -180.0
                            self.say("Ối! Rơi rồi!", 2.5)
                    else:
                        self.tilt_deg *= 0.82
                self.attached_last_rect = attached.rect
                if self.state == "PEEK":
                    self.occlusion_rect = attached.rect

        # State dispatch
        if self.state == "HOP":
            self._step_hop(dt, world)
        elif self.state == "BACKFLIP":
            self._step_backflip(dt)
        elif self.state == "THROWN":
            self._step_thrown(dt, world)
        elif self.state == "MORTAR":
            self._step_mortar_state(dt, world)
        elif self.state == "CHASE_BONE":
            self._step_chase_bone(dt, world)
        elif self.state == "KITE_FLYING":
            self._step_kite_flying(dt, world)
        elif self.state == "BALL_PLAY":
            self._step_ball_play(dt, world)
        elif self.state == "FALL":
            self._step_fall(dt, world)
        elif self.state == "PEEK":
            self._step_peek(dt, world, dist_to_mouse)
        elif self.state == "CLIMB":
            self._step_climb(dt, world)
        elif self.state == "WALK":
            self._step_walk(dt, world, speed=self.WALK_SPEED)
        elif self.state == "RUN":
            self._step_walk(dt, world, speed=self.RUN_SPEED)
        elif self.state == "SKATEBOARD":
            self._step_walk(dt, world, speed=self.RUN_SPEED * 1.12)
            self._emit_trail(dt, interval=0.11)
        elif self.state == "CHASE_MOUSE":
            self._step_chase_mouse(dt, world)
        elif self.state == "STARTLED":
            self.state_timer -= dt
            if self.state_timer <= 0:
                if self.cfg.enable_hiding:
                    obj = self._pick_hide_target(world)
                    if obj:
                        self._begin_peek(obj, world, side="auto", duration=8.0)
                    else:
                        self._begin_fallback_peek(world, duration=8.0)
                    return
                self.state = "RUN"
                self.facing = -1 if mx > self.x else 1
                self.state_timer = 1.8
        elif self.state in (
            "IDLE",
            "SIT",
            "HAPPY",
            "SLEEP",
            "DANCE",
            "COFFEE",
            "CODE_LAPTOP",
            "SNACK",
            "CURIOUS_SCAN",
            "STRETCH",
            "GAMING",
            "HEADPHONES",
            "FISHING",
            "WIZARD",
            "READING",
            "WORKOUT",
            "SUNGLASSES",
            "PARTY",
            "RAIN_CLOUD",
            "DIZZY",
            "SQUISH",
            "REFUSE",
        ):
            self._step_stationary(dt, world)

        # Keep inside virtual screen bounds
        vr = world.virtual_rect
        if self.state != "PEEK":
            if self.x < vr.left:
                self.x = vr.left
                self.facing = 1
            elif self.x + self.pet_w > vr.right:
                self.x = vr.right - self.pet_w
                self.facing = -1
            if self.y > world.taskbar.top - self.pet_h and self.state != "FALL":
                self.y = world.taskbar.top - self.pet_h
