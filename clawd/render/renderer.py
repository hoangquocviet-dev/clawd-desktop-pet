"""Vẽ thân Clawd theo từng trạng thái."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap, QRegion

from clawd.render.effects import EffectsArt
from clawd.render.furniture import FurnitureArt
from clawd.render.glyphs import GlyphArt
from clawd.render.kite import KiteArt
from clawd.render.palette import (
    BOOK_COVER,
    BOOK_PAGE,
    BUBBLE_SNOT,
    CLAWD_BLUSH,
    CLAWD_EYE,
    CLAWD_HIGHLIGHT,
    CLAWD_MAIN,
    CLAWD_SHADOW,
    CLOUD_GRAY,
    COFFEE_CUP,
    COFFEE_LIQUID,
    COOKIE_BASE,
    COOKIE_CHIP,
    DUMBBELL_METAL,
    GAMEPAD_BODY,
    GLASS_LENS,
    GLASS_RIM,
    HEADPHONE_BAND,
    LAPTOP_BODY,
    LAPTOP_CODE,
    LAPTOP_SCREEN,
    PILLOW_COLOR,
    RAIN_DROP,
    SKATE_DECK,
    SKATE_WHEEL,
    UMBRELLA_TOP,
    WIZARD_HAT,
    WIZARD_TRIM,
)
from clawd.render.panels import PanelsArt
from clawd.render.puppy import PuppyArt
from clawd.render.toys import ToysArt
from clawd.system.world import Rect


class ClawdRenderer(GlyphArt, FurnitureArt, EffectsArt, PanelsArt, ToysArt, KiteArt, PuppyArt):
    """Crisp pixel-art renderer for Clawd with Virtual Occlusion clipping for peeking."""

    LOGICAL_W = 14
    LOGICAL_H = 10

    def __init__(self, scale: float = 3.0) -> None:
        self.scale = scale
        self.notes_area = None
        # Pre-cached QFont objects so paintEvent allocates ZERO fonts at 80 FPS!
        self._font_emoji_10 = QFont("Segoe UI Emoji", 10, QFont.Weight.Bold)
        self._font_sym_11 = QFont("Segoe UI Symbol", 11, QFont.Weight.Bold)
        self._font_sym_10 = QFont("Segoe UI Symbol", 10, QFont.Weight.Bold)
        self._font_cons_8 = QFont("Consolas", 8, QFont.Weight.Bold)
        self._font_cons_9 = QFont("Consolas", 9, QFont.Weight.Bold)
        self._font_cons_13 = QFont("Consolas", 13, QFont.Weight.Black)
        self._font_speech = QFont("Segoe UI", 8, QFont.Weight.Medium)
        self._font_speech.setPointSizeF(7.5)
        self._font_hud = QFont("Segoe UI", 7, QFont.Weight.DemiBold)
        self._font_hud.setPointSizeF(7.2)
        self._font_combo_sm = QFont("Segoe UI", 9, QFont.Weight.ExtraBold)
        self._font_combo_lg = QFont("Segoe UI", 11, QFont.Weight.ExtraBold)
        self._font_speech_fm = QFontMetrics(self._font_speech)
        # Offscreen QPixmap caches (eliminates repeated text-shaping & antialiasing at 80 FPS!)
        self._speech_cache: Tuple[str, Optional[QPixmap]] = ("", None)
        self._hud_cache: Tuple[Optional[tuple], Optional[QPixmap]] = (None, None)
        self._glyph_cache: dict[tuple, QPixmap] = {}
        self._glyph_metrics: dict = {}
        self._note_cache: dict[Tuple[str, str], QPixmap] = {}
        self.last_speech_rect: Optional[QRect] = None

    @property
    def width(self) -> float:
        return self.LOGICAL_W * self.scale

    @property
    def height(self) -> float:
        return self.LOGICAL_H * self.scale

    def draw(
        self,
        painter: QPainter,
        *,
        x: float,
        y: float,
        state: str,
        facing: int,
        anim_t: float,
        look_target: Tuple[float, float],
        tilt_deg: float = 0.0,
        expression: str = "normal",
        occlusion_rect: Optional[Rect] = None,
        overlay_origin: Tuple[int, int] = (0, 0),
        canvas_size: Tuple[int, int] = (1920, 1080),
        speech_text: str = "",
        show_speech: bool = True,
        travel_style: str = "none",
        travel_phase: str = "air",
        trail_points: Optional[List[Tuple[float, float, float]]] = None,
        typing_cps: float = 0.0,
        at_work_desk: bool = False,
        water_elapsed: float = 0.0,
        is_airborne: bool = False,
        kite_phase: str = "",
        level: int = 1,
        show_accessories: bool = True,
        music_eq_bars: Optional[List[float]] = None,
    ) -> None:
        """Draw Clawd at local overlay coordinates (x, y) where (x, y) is top-left."""
        ox, oy = overlay_origin
        lx = x - ox
        ly = y - oy
        w = self.width
        h = self.height

        # Draw rocket smoke / jump dust trails behind Clawd
        if trail_points:
            self._draw_trail(painter, trail_points, ox, oy, travel_style)

        painter.save()

        # Apply Virtual Occlusion mask when hiding/peeking behind a window, popup, or icon
        if occlusion_rect is not None:
            full_reg = QRegion(0, 0, canvas_size[0], canvas_size[1])
            occ_qrect = QRect(
                occlusion_rect.left - ox,
                occlusion_rect.top - oy,
                occlusion_rect.width,
                occlusion_rect.height,
            )
            visible_reg = full_reg.subtracted(QRegion(occ_qrect))
            painter.setClipRegion(visible_reg)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Compute bobbing / squash-and-stretch
        bob_y = 0.0
        scale_x = 1.0
        scale_y = 1.0
        if state == "IDLE":
            bob_y = math.sin(anim_t * 2.2) * (self.scale * 0.16)
        elif state in ("WALK", "RUN", "CHASE_MOUSE"):
            freq = 8.5 if state == "WALK" else 13.5
            bob_y = -abs(math.sin(anim_t * freq)) * (self.scale * 0.42)
        elif state == "HOP":
            if travel_phase == "windup":
                # Squash down before launching (charge up!)
                scale_x = 1.24
                scale_y = 0.72
                bob_y = h * 0.16
            elif travel_phase == "land":
                scale_x = 1.18
                scale_y = 0.80
                bob_y = h * 0.10
            elif travel_style == "run_to":
                bob_y = -abs(math.sin(anim_t * 14.0)) * (self.scale * 0.45)
            elif travel_style == "run_jump":
                scale_x = 0.90
                scale_y = 1.14
            elif travel_style == "rocket":
                scale_x = 0.92
                scale_y = 1.10
        elif state == "HAPPY":
            bob_y = -abs(math.sin(anim_t * 14.0)) * (self.scale * 1.4)
        elif state == "DANCE":
            bob_y = -abs(math.sin(anim_t * 7.2)) * (self.scale * 0.72)
            scale_x = 1.0 + math.sin(anim_t * 7.2) * 0.06
            scale_y = 1.0 - math.sin(anim_t * 7.2) * 0.05
        elif state == "MUSIC_DANCE":
            # Cozy lying/lounging chill pose nestled into the cushion (gentle slow breathing nod, NO jumping!)
            bob_y = math.sin(anim_t * 2.6) * (self.scale * 0.22) + (self.scale * 0.9)
            scale_x = 1.07
            scale_y = 0.88
        elif state == "STRETCH":
            stretch = (math.sin(anim_t * 2.6 - math.pi / 2.0) + 1.0) * 0.5
            scale_x = 1.0 - stretch * 0.16
            scale_y = 1.0 + stretch * 0.28
            bob_y = -h * stretch * 0.14
        elif state == "SQUISH":
            # Elastic jello squish & rebound when clicked or landing hard!
            wave = math.sin(anim_t * 26.0)
            scale_x = 1.0 + wave * 0.28
            scale_y = 1.0 - wave * 0.24
            bob_y = h * max(0.0, wave) * 0.16
        elif state == "REFUSE":
            # Stubborn little stomp & puff-up while shaking head no!
            bob_y = -abs(math.sin(anim_t * 18.0)) * (self.scale * 0.55)
            scale_x = 1.06
            scale_y = 0.96
        elif state == "MORTAR" and is_airborne:
            # Jetpack hovering bob in mid-air!
            bob_y = math.sin(anim_t * 5.2) * (self.scale * 1.15)
        elif state == "CHASE_BONE":
            if is_airborne:
                bob_y = math.sin(anim_t * 6.5) * (self.scale * 1.0)
            else:
                bob_y = -abs(math.sin(anim_t * 15.0)) * (self.scale * 0.65)
        elif state == "KITE_FLYING":
            if kite_phase == "run_launch":
                bob_y = -abs(math.sin(anim_t * 14.0)) * (self.scale * 0.55)
            else:
                bob_y = math.sin(anim_t * 3.8) * (self.scale * 0.25)
        elif state == "BALL_PLAY":
            bob_y = -abs(math.sin(anim_t * 15.0)) * (self.scale * 0.72)
        elif state == "DIZZY":
            bob_y = math.sin(anim_t * 6.0) * (self.scale * 0.25)
            scale_x = 1.05
            scale_y = 0.94
        elif state == "THROWN":
            scale_x = 0.90
            scale_y = 1.14
        elif state == "DRAGGED":
            # Stretched slightly vertically while dangling from mouse cursor
            scale_x = 0.94
            scale_y = 1.08
        elif state == "SNACK":
            chew = abs(math.sin(anim_t * 10.0))
            scale_x = 1.0 + chew * 0.06
            scale_y = 1.0 - chew * 0.05
        elif state == "COFFEE":
            bob_y = math.sin(anim_t * 2.2) * (self.scale * 0.15)
        elif state == "CODE_LAPTOP":
            bob_y = math.sin(anim_t * 18.0) * (self.scale * 0.18)
        elif state == "GAMING":
            bob_y = math.sin(anim_t * 16.0) * (self.scale * 0.35)
        elif state == "HEADPHONES":
            bob_y = math.sin(anim_t * 4.5) * (self.scale * 0.45)
        elif state == "WORKOUT":
            lift = (math.sin(anim_t * 7.0) + 1.0) * 0.5
            scale_x = 1.0 + lift * 0.08
            scale_y = 1.0 - lift * 0.06
        elif state == "PARTY":
            bob_y = -abs(math.sin(anim_t * 13.0)) * (self.scale * 1.1)
        elif state == "SKATEBOARD":
            bob_y = -self.scale * 1.6 + math.sin(anim_t * 20.0) * (self.scale * 0.18)
        elif state == "WIZARD":
            bob_y = math.sin(anim_t * 3.5) * (self.scale * 0.5)
        elif state == "SLEEP":
            if at_work_desk:
                # Nestled cozily inside the wooden 'Clawd Bed' icon, head resting on pillow!
                scale_x = 0.82
                scale_y = 0.76
                bob_y = h * 0.14 + math.sin(anim_t * 2.0) * (self.scale * 0.12)
            else:
                scale_x = 1.08
                scale_y = 0.82
                bob_y = h * 0.16 + math.sin(anim_t * 2.0) * (self.scale * 0.15)
        elif state == "STARTLED":
            bob_y = -self.scale * 0.8

        cx = lx + w / 2.0
        cy = ly + h / 2.0 + bob_y

        painter.translate(cx, cy)
        if tilt_deg:
            painter.rotate(tilt_deg)
        # Mirror props/character horizontally when facing left (keeps rods/wands/mortar inside screen)
        flip_x = -1.0 if (facing < 0 and state in ("FISHING", "COFFEE", "SNACK", "WIZARD", "CURIOUS_SCAN", "RAIN_CLOUD", "MORTAR")) else 1.0
        painter.scale(scale_x * flip_x, scale_y)
        painter.translate(-w / 2.0, -h / 2.0)

        s = self.scale

        def px(col: float, row: float, cw: float = 1.0, ch: float = 1.0, color: QColor = CLAWD_MAIN) -> None:
            painter.fillRect(QRectF(col * s, row * s, cw * s, ch * s), color)

        # --- PARACHUTE / KITE CANOPY (drawn above Clawd when gliding down) ---
        if (state == "HOP" and travel_style == "parachute" and travel_phase == "air") or (
            state == "FALL" and travel_style == "parachute"
        ):
            self._draw_parachute(painter, s)

        # --- ROCKET PACK & FLAME (drawn behind/under Clawd when blasting off, braking, or jetpack-hovering!) ---
        if (
            (state == "HOP" and travel_style == "rocket" and travel_phase in ("windup", "air"))
            or (state == "FALL" and travel_style == "rocket")
            or (state in ("MORTAR", "CHASE_BONE") and is_airborne)
        ):
            self._draw_rocket_thruster(painter, s, anim_t, "air" if state in ("FALL", "MORTAR", "CHASE_BONE") else travel_phase)

        # --- SLEEP PILLOW (only draw portable pillow if NOT already sleeping in the permanent cat-bed) ---
        if state == "SLEEP" and not at_work_desk:
            px(0.5, 6.2, 13.0, 3.2, PILLOW_COLOR)
            px(1.5, 5.7, 11.0, 0.7, QColor("#BFDBFE"))

        # --- ARMS ---
        left_arm_y = 2.0
        right_arm_y = 2.0
        if state in ("FALL", "DRAGGED", "STARTLED", "THROWN"):
            if state == "FALL" and travel_style == "parachute":
                left_arm_y = 0.2
                right_arm_y = 0.2
            else:
                wave = math.sin(anim_t * 26.0) * 1.0
                left_arm_y = 0.3 + wave
                right_arm_y = 0.3 - wave
        elif state == "DIZZY":
            left_arm_y = 2.8 + math.sin(anim_t * 5.0) * 0.5
            right_arm_y = 2.8 - math.sin(anim_t * 5.0) * 0.5
        elif state == "SQUISH":
            left_arm_y = 1.4
            right_arm_y = 1.4
        elif state == "REFUSE":
            # Stubborn arms flapping indignantly!
            fl = math.sin(anim_t * 22.0) * 0.8
            left_arm_y = 1.2 + fl
            right_arm_y = 1.2 - fl
        elif state == "MORTAR":
            left_arm_y = 2.4
            right_arm_y = 1.5
        elif state == "DANCE":
            beat = math.sin(anim_t * 11.0)
            left_arm_y = 1.2 + beat * 1.4
            right_arm_y = 1.2 - beat * 1.4
        elif state == "STRETCH":
            left_arm_y = -0.3
            right_arm_y = -0.3
        elif state == "CODE_LAPTOP":
            tap_freq = min(44.0, 18.0 + typing_cps * 3.5)
            tap = math.sin(anim_t * tap_freq) * 0.75
            left_arm_y = 3.2 + tap
            right_arm_y = 3.2 - tap
        elif state == "COFFEE":
            if at_work_desk and water_elapsed >= 2.4:
                # Actively drinking! Raise arm up toward mouth in gulps
                gulp = math.sin(anim_t * 9.0) * 0.45
                left_arm_y = 2.5
                right_arm_y = 0.4 + gulp
            else:
                sip = 1.0 if math.sin(anim_t * 1.6) > 0.65 else 0.0
                left_arm_y = 2.5
                right_arm_y = 1.2 if sip else 2.2
        elif state == "SNACK":
            bite = math.sin(anim_t * 6.0) * 0.7
            left_arm_y = 2.6
            right_arm_y = 1.5 + bite
        elif state == "CURIOUS_SCAN":
            left_arm_y = 2.3
            right_arm_y = 1.0 + math.sin(anim_t * 3.2) * 0.8
        elif state == "BACKFLIP":
            left_arm_y = 0.4
            right_arm_y = 0.4
        elif state == "GAMING":
            mash = math.sin(anim_t * 32.0) * 0.5
            left_arm_y = 3.0 + mash
            right_arm_y = 3.0 - mash
        elif state == "HEADPHONES":
            left_arm_y = 2.4 + math.sin(anim_t * 4.5) * 0.4
            right_arm_y = 2.4 - math.sin(anim_t * 4.5) * 0.4
        elif state == "FISHING":
            left_arm_y = 2.5
            right_arm_y = 1.8 + math.sin(anim_t * 2.5) * 0.45
        elif state == "WIZARD":
            left_arm_y = 2.2
            right_arm_y = 0.4 + math.sin(anim_t * 8.0) * 0.9
        elif state == "READING":
            left_arm_y = 3.0
            right_arm_y = 2.7 + (math.sin(anim_t * 5.2) * 0.55 if at_work_desk else 0.0)
        elif state == "WORKOUT":
            lift = (math.sin(anim_t * 7.0) + 1.0) * 0.5
            left_arm_y = 2.6 - lift * 2.8
            right_arm_y = 2.6 - lift * 2.8
        elif state == "SUNGLASSES":
            left_arm_y = 2.8
            right_arm_y = 2.8
        elif state == "PARTY":
            beat = math.sin(anim_t * 13.0)
            left_arm_y = 0.5 + beat * 0.9
            right_arm_y = 0.5 - beat * 0.9
        elif state == "RAIN_CLOUD":
            left_arm_y = 2.4
            right_arm_y = 0.4
        elif state == "SKATEBOARD":
            left_arm_y = 1.5
            right_arm_y = 1.5
        elif state == "HOP" and travel_style == "parachute" and travel_phase == "air":
            # Both arms raised holding the parachute/kite strings!
            left_arm_y = 0.2
            right_arm_y = 0.2
        elif state == "HOP" and travel_style == "rocket":
            # Superman / rocket pose!
            left_arm_y = 0.8
            right_arm_y = 0.8
        elif state == "HOP" and travel_style == "run_jump" and travel_phase == "air":
            left_arm_y = 0.6
            right_arm_y = 0.6
        elif state == "CLIMB":
            climb_phase = math.sin(anim_t * 14.0)
            left_arm_y = 1.5 + climb_phase * 1.2
            right_arm_y = 1.5 - climb_phase * 1.2
        elif state == "HAPPY":
            left_arm_y = 0.8
            right_arm_y = 0.8
        elif state == "CHASE_BONE":
            # Excited reaching arms waving toward the bone!
            wv = math.sin(anim_t * 16.0) * 0.65
            left_arm_y = 0.6 + wv
            right_arm_y = 0.6 - wv
        elif state == "KITE_FLYING":
            # One arm raised holding the kite string spool, tugging gently!
            tug = math.sin(anim_t * (10.0 if kite_phase == "falling" else 4.5)) * 0.55
            left_arm_y = 0.4 + tug if facing >= 0 else 2.2
            right_arm_y = 2.2 if facing >= 0 else 0.4 + tug
        elif state == "BALL_PLAY":
            wv = math.sin(anim_t * 18.0) * 0.75
            left_arm_y = 0.5 + wv
            right_arm_y = 0.5 - wv
        elif state in ("SLEEP", "MUSIC_DANCE"):
            left_arm_y = 3.5
            right_arm_y = 3.5

        # Left arm & right arm (tucked snugly under the blanket when sleeping inside the wooden bed!)
        if not (state == "SLEEP" and at_work_desk):
            px(0, left_arm_y, 2, 2, CLAWD_MAIN)
            px(0, left_arm_y + 1.5, 2, 0.5, CLAWD_SHADOW)
            px(12, right_arm_y, 2, 2, CLAWD_MAIN)
            px(12, right_arm_y + 1.5, 2, 0.5, CLAWD_SHADOW)

        # --- UNLOCKABLE LEVEL 2+ RED SUPERHERO CAPE (behind body) ---
        if (
            show_accessories
            and level >= 2
            and not (state == "SLEEP" and at_work_desk)
            and not (state == "HOP" and travel_style == "rocket")
            and not is_airborne
        ):
            wave = math.sin(anim_t * 6.5) * 0.85
            cape_dir = -1 if facing >= 0 else 1
            cx0 = 1.2 if cape_dir < 0 else 10.2
            px(cx0 + cape_dir * 0.8, 2.2, 3.2, 5.4, QColor("#DC2626"))
            px(cx0 + cape_dir * (1.5 + wave * 0.4), 5.6, 3.0, 2.6, QColor("#B91C1C"))
            px(cx0 + cape_dir * 0.4, 1.4, 2.4, 0.9, QColor("#FACC15"))

        # --- MAIN BODY ---
        px(2, 0, 10, 7, CLAWD_MAIN)
        # Subtle top highlight & bottom shading for crisp pixel depth
        px(2, 0, 10, 0.6, CLAWD_HIGHLIGHT)
        px(2, 6.4, 10, 0.6, CLAWD_SHADOW)

        # --- 4 PIXEL LEGS (hidden under the blanket when in bed, or behind table when dining!) ---
        if not ((state == "SLEEP" or state == "SNACK" or state == "READING") and at_work_desk):
            leg_cols = [2.5, 4.7, 8.1, 10.3]
            for idx, lc in enumerate(leg_cols):
                leg_h = 3.0
                leg_y = 7.0
                if state in ("WALK", "RUN", "CHASE_MOUSE", "BALL_PLAY") or (state == "HOP" and travel_style == "run_to") or (state == "CHASE_BONE" and not is_airborne) or (state == "KITE_FLYING" and kite_phase == "run_launch"):
                    freq = 8.5 if state == "WALK" else 13.5
                    phase = anim_t * freq + (0.0 if idx % 2 == 0 else math.pi)
                    lift = max(0.0, math.sin(phase)) * 0.95
                    leg_h = max(1.7, 3.0 - lift)
                elif state == "SIT":
                    swing = math.sin(anim_t * 4.5 + idx * 0.9) * 0.45
                    leg_h = 2.6 + swing
                elif state in ("FALL", "DRAGGED", "THROWN"):
                    kick = math.sin(anim_t * 24.0 + idx * 1.4) * 0.95
                    leg_h = 2.3 + kick
                elif state in ("MORTAR", "CHASE_BONE") and is_airborne:
                    # Gently dangling/kicking legs while hovering with jetpack!
                    kick = math.sin(anim_t * 10.0 + idx * 1.3) * 0.65
                    leg_h = 2.1 + kick
                elif state == "SLEEP":
                    leg_h = 1.5
                elif state == "MUSIC_DANCE":
                    leg_h = 1.1
                px(lc, leg_y, 1.2, leg_h, CLAWD_MAIN)
                px(lc, leg_y + leg_h - 0.45, 1.2, 0.45, CLAWD_SHADOW)

        # --- EYES (expressive + look toward cursor) ---
        dx = look_target[0] - (x + w / 2.0)
        dy = look_target[1] - (y + h / 2.0)
        dist = math.hypot(dx, dy) or 1.0
        eye_off_x = max(-0.45, min(0.45, (dx / dist) * 0.45))
        eye_off_y = max(-0.35, min(0.35, (dy / dist) * 0.35))

        is_blinking = (int(anim_t * 10) % 43 == 0) and state not in ("FALL", "STARTLED", "SLEEP", "MORTAR")

        if state == "SLEEP":
            # Closed sleepy lines
            px(4.0, 2.3, 1.6, 0.5, CLAWD_EYE)
            px(8.4, 2.3, 1.6, 0.5, CLAWD_EYE)
        elif state == "MORTAR" or expression == "angry":
            # Fierce angry furrowed V-brows + intense dark eyes with fiery red glint + anger vein!
            px(3.9 + eye_off_x * 0.5, 2.1 + eye_off_y * 0.4, 1.6, 1.4, CLAWD_EYE)
            px(8.5 + eye_off_x * 0.5, 2.1 + eye_off_y * 0.4, 1.6, 1.4, CLAWD_EYE)
            # Tiny glowing red glint inside eyes
            px(4.3 + eye_off_x * 0.5, 2.4 + eye_off_y * 0.4, 0.55, 0.55, QColor("#EF4444"))
            px(8.9 + eye_off_x * 0.5, 2.4 + eye_off_y * 0.4, 0.55, 0.55, QColor("#EF4444"))
            # Sharp downward-slanted V eyebrows
            px(3.3, 0.9, 1.6, 0.65, CLAWD_EYE)
            px(4.5, 1.4, 1.4, 0.65, CLAWD_EYE)
            px(9.1, 0.9, 1.6, 0.65, CLAWD_EYE)
            px(8.1, 1.4, 1.4, 0.65, CLAWD_EYE)
            # Cute anime anger mark on upper-left temple
            px(2.4, 0.3, 0.6, 1.2, QColor("#EF4444"))
            px(2.1, 0.6, 1.2, 0.5, QColor("#EF4444"))
        elif is_blinking:
            px(4.0 + eye_off_x, 2.2, 1.4, 0.45, CLAWD_EYE)
            px(8.6 + eye_off_x, 2.2, 1.4, 0.45, CLAWD_EYE)
        elif (
            state in ("HAPPY", "DANCE", "SNACK", "STRETCH", "PARTY", "CHASE_BONE", "BALL_PLAY")
            or (state == "KITE_FLYING" and kite_phase == "hover_play")
            or (expression == "happy" and state not in ("MORTAR", "REFUSE", "DIZZY", "THROWN", "FALL", "STARTLED", "DRAGGED", "KITE_FLYING", "MUSIC_DANCE"))
            or (state == "COFFEE" and at_work_desk and water_elapsed >= 2.4)
        ):
            # Happy ^ ^ eyes + blush
            px(4.0, 1.6, 1.4, 0.5, CLAWD_EYE)
            px(3.7, 2.0, 0.5, 0.5, CLAWD_EYE)
            px(5.2, 2.0, 0.5, 0.5, CLAWD_EYE)
            px(8.6, 1.6, 1.4, 0.5, CLAWD_EYE)
            px(8.3, 2.0, 0.5, 0.5, CLAWD_EYE)
            px(9.8, 2.0, 0.5, 0.5, CLAWD_EYE)
            px(2.8, 3.2, 1.3, 0.7, CLAWD_BLUSH)
            px(9.9, 3.2, 1.3, 0.7, CLAWD_BLUSH)
        elif state in ("HEADPHONES", "MUSIC_DANCE"):
            # Relaxed chill closed-happy eyes
            px(4.0, 2.2, 1.5, 0.5, CLAWD_EYE)
            px(8.5, 2.2, 1.5, 0.5, CLAWD_EYE)
            px(2.9, 3.2, 1.1, 0.6, CLAWD_BLUSH)
            px(10.0, 3.2, 1.1, 0.6, CLAWD_BLUSH)
        elif state == "READING":
            # Eyes scanning left-to-right across the book!
            scan_x = math.sin(anim_t * 3.5) * 0.6
            px(4.1 + scan_x, 2.4, 1.4, 1.2, CLAWD_EYE)
            px(8.5 + scan_x, 2.4, 1.4, 1.2, CLAWD_EYE)
        elif state == "WORKOUT":
            # Straining > < eyes + flushed cheeks
            px(4.0, 1.8, 1.4, 0.6, CLAWD_EYE)
            px(4.6, 2.3, 0.8, 0.6, CLAWD_EYE)
            px(8.6, 1.8, 1.4, 0.6, CLAWD_EYE)
            px(8.6, 2.3, 0.8, 0.6, CLAWD_EYE)
            px(2.6, 3.1, 1.5, 0.8, QColor("#FB7185"))
            px(9.9, 3.1, 1.5, 0.8, QColor("#FB7185"))
        elif state == "SUNGLASSES":
            # Iconic pixel Deal-With-It sunglasses with animated glint!
            px(2.4, 1.3, 9.2, 0.6, CLAWD_EYE)
            px(3.2, 1.8, 3.1, 1.8, CLAWD_EYE)
            px(7.7, 1.8, 3.1, 1.8, CLAWD_EYE)
            px(6.3, 1.8, 1.4, 0.6, CLAWD_EYE)
            glint = (anim_t * 2.5) % 2.5
            if glint < 1.0:
                gx = 3.5 + glint * 2.0
                px(gx, 2.0, 0.7, 1.2, QColor("#F8FAFC"))
                px(gx + 4.5, 2.0, 0.7, 1.2, QColor("#F8FAFC"))
        elif state == "DIZZY" or (state == "DRAGGED" and expression == "dizzy") or state == "THROWN":
            # Spinning X / spiral dizzy eyes!
            px(3.9, 1.5, 0.7, 0.7, CLAWD_EYE)
            px(4.9, 1.5, 0.7, 0.7, CLAWD_EYE)
            px(4.4, 2.0, 0.7, 0.7, CLAWD_EYE)
            px(3.9, 2.5, 0.7, 0.7, CLAWD_EYE)
            px(4.9, 2.5, 0.7, 0.7, CLAWD_EYE)
            px(8.4, 1.5, 0.7, 0.7, CLAWD_EYE)
            px(9.4, 1.5, 0.7, 0.7, CLAWD_EYE)
            px(8.9, 2.0, 0.7, 0.7, CLAWD_EYE)
            px(8.4, 2.5, 0.7, 0.7, CLAWD_EYE)
            px(9.4, 2.5, 0.7, 0.7, CLAWD_EYE)
        elif state in ("SQUISH", "REFUSE"):
            # Cute squished / stubborn pouting > < eyes + blush!
            px(4.0, 1.7, 1.3, 0.5, CLAWD_EYE)
            px(4.6, 2.2, 0.8, 0.5, CLAWD_EYE)
            px(8.7, 1.7, 1.3, 0.5, CLAWD_EYE)
            px(8.6, 2.2, 0.8, 0.5, CLAWD_EYE)
            px(2.8, 3.2, 1.3, 0.7, CLAWD_BLUSH)
            px(9.9, 3.2, 1.3, 0.7, CLAWD_BLUSH)
        elif state in ("FALL", "STARTLED", "DRAGGED"):
            # Wide surprised eyes
            px(3.9, 1.4, 1.7, 1.8, CLAWD_EYE)
            px(8.4, 1.4, 1.7, 1.8, CLAWD_EYE)
        elif state in ("CODE_LAPTOP", "GAMING"):
            # Focused eyes
            px(4.1, 2.2, 1.45, 1.2, CLAWD_EYE)
            px(8.45, 2.2, 1.45, 1.2, CLAWD_EYE)
        else:
            # Classic Clawd square pixel eyes tracking the cursor
            px(4.1 + eye_off_x, 1.6 + eye_off_y, 1.45, 1.5, CLAWD_EYE)
            px(8.45 + eye_off_x, 1.6 + eye_off_y, 1.45, 1.5, CLAWD_EYE)

        # --- PROPS DRAWN IN FRONT / AROUND CLAWD ---
        if state == "CODE_LAPTOP" and not at_work_desk:
            px(3.2, 4.4, 7.6, 4.4, LAPTOP_BODY)
            px(3.8, 4.9, 6.4, 3.1, LAPTOP_SCREEN)
            line_w = 2.0 + (math.sin(anim_t * 14.0) + 1.0) * 1.4
            px(4.3, 5.5, min(5.0, line_w), 0.6, LAPTOP_CODE)
            px(4.3, 6.6, 3.8, 0.6, QColor("#4ADE80"))
            px(2.6, 8.6, 8.8, 0.8, QColor("#CBD5E1"))
        elif state == "COFFEE":
            if at_work_desk:
                # 1-cup drinking action (2.4..5.4s): Clawd lifts the black-rimmed glass to its mouth
                # and tilts it as the blue water level drains from 100% down to 0%!
                if 2.4 <= water_elapsed <= 5.5:
                    drink_t = min(1.0, (water_elapsed - 2.4) / 2.8)
                    remain = max(0.0, 1.0 - drink_t)
                    painter.save()
                    # Position glass near Clawd's mouth & tilt it while gulping!
                    gx = 10.6 * s
                    gy = (right_arm_y + 0.4) * s
                    painter.translate(gx, gy)
                    painter.rotate(-34.0 * math.sin(min(1.0, drink_t * 1.4) * math.pi * 0.5))
                    gw, gh = 2.4 * s, 3.2 * s
                    painter.fillRect(QRectF(-gw / 2, -gh / 2, gw, gh), QColor(255, 255, 255, 160))
                    if remain > 0.04:
                        wh_px = (gh - 1.6) * remain
                        painter.fillRect(
                            QRectF(-gw / 2 + 0.8, gh / 2 - 0.8 - wh_px, gw - 1.6, wh_px),
                            QColor("#38BDF8"),
                        )
                    painter.setPen(QPen(QColor("#0F172A"), 1.1))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(QRectF(-gw / 2, -gh / 2, gw, gh))
                    painter.restore()
            else:
                cup_y = right_arm_y - 0.6
                px(13.2, cup_y, 3.0, 3.0, COFFEE_CUP)
                px(13.6, cup_y + 0.3, 2.2, 0.8, COFFEE_LIQUID)
                px(16.0, cup_y + 0.6, 0.9, 1.6, COFFEE_CUP)
                steam_shift = math.sin(anim_t * 5.0) * 0.5
                px(13.9 + steam_shift, cup_y - 1.6, 0.6, 1.1, QColor(240, 244, 248, 175))
                px(15.0 - steam_shift, cup_y - 2.3, 0.6, 1.2, QColor(240, 244, 248, 145))
        elif state == "SNACK":
            if not at_work_desk:
                ck_y = right_arm_y - 0.5
                px(12.8, ck_y, 3.2, 3.2, COOKIE_BASE)
                px(13.3, ck_y + 0.6, 0.7, 0.7, COOKIE_CHIP)
                px(14.8, ck_y + 1.1, 0.7, 0.7, COOKIE_CHIP)
                px(13.7, ck_y + 2.0, 0.7, 0.7, COOKIE_CHIP)
        elif state == "CURIOUS_SCAN":
            sw = math.sin(anim_t * 3.2) * 1.4
            gx = 12.6 + sw
            gy = right_arm_y - 1.4
            px(gx + 0.5, gy + 0.5, 3.0, 3.0, GLASS_LENS)
            px(gx, gy, 4.0, 0.6, GLASS_RIM)
            px(gx, gy + 3.4, 4.0, 0.6, GLASS_RIM)
            px(gx, gy, 0.6, 4.0, GLASS_RIM)
            px(gx + 3.4, gy, 0.6, 4.0, GLASS_RIM)
            px(gx + 0.2, gy + 3.8, 0.9, 2.0, QColor("#64748B"))
        elif state == "GAMING":
            # Pixel game controller in front of Clawd
            px(3.2, 4.6, 7.6, 3.0, GAMEPAD_BODY)
            px(2.6, 5.4, 1.6, 2.8, GAMEPAD_BODY)
            px(9.8, 5.4, 1.6, 2.8, GAMEPAD_BODY)
            # D-pad & colorful ABXY buttons
            px(4.2, 5.5, 1.5, 0.6, QColor("#94A3B8"))
            px(4.65, 5.05, 0.6, 1.5, QColor("#94A3B8"))
            px(8.4, 5.2, 0.8, 0.8, QColor("#EF4444"))
            px(9.3, 5.9, 0.8, 0.8, QColor("#22C55E"))
        elif state in ("HEADPHONES", "MUSIC_DANCE"):
            # Over-ear cyan headphones band + ear cups!
            px(2.4, -1.5, 9.2, 1.1, HEADPHONE_BAND)
            px(1.5, -0.6, 1.1, 3.2, HEADPHONE_BAND)
            px(11.4, -0.6, 1.1, 3.2, HEADPHONE_BAND)
            px(0.8, 0.6, 1.6, 3.0, QColor("#0F172A"))
            px(11.6, 0.6, 1.6, 3.0, QColor("#0F172A"))
            if state == "MUSIC_DANCE":
                bars = music_eq_bars if (music_eq_bars and len(music_eq_bars) >= 5) else [0.3, 0.6, 0.8, 0.5, 0.4]
                eq_cols = [QColor("#38BDF8"), QColor("#4ADE80"), QColor("#FACC15"), QColor("#FB923C"), QColor("#F43F5E")]
                for bi in range(5):
                    bh = max(0.8, min(4.8, 0.7 + float(bars[bi]) * 4.2))
                    px(2.4 + bi * 2.0, -2.4 - bh, 1.4, bh, eq_cols[bi])
        elif state == "FISHING":
            # Pixel fishing rod + hanging line + bobbing red/white float!
            rod_tip_x = 19.5 * s
            rod_tip_y = (right_arm_y - 3.8) * s
            bob = math.sin(anim_t * 4.5) * 1.4 * s
            painter.save()
            painter.setPen(QPen(QColor("#A16207"), max(1.6, s * 0.55)))
            painter.drawLine(QPointF(13.0 * s, (right_arm_y + 0.8) * s), QPointF(rod_tip_x, rod_tip_y))
            painter.setPen(QPen(QColor(226, 232, 240, 210), max(1.0, s * 0.3)))
            painter.drawLine(QPointF(rod_tip_x, rod_tip_y), QPointF(rod_tip_x, 15.5 * s + bob))
            painter.restore()
            px(18.7, 14.8 + bob / s, 1.6, 1.0, QColor("#EF4444"))
            px(18.7, 15.8 + bob / s, 1.6, 0.9, QColor("#F8FAFC"))
        elif state == "WIZARD":
            # Pointed wizard hat + magic wand!
            px(1.0, -1.0, 12.0, 1.2, WIZARD_HAT)
            px(3.0, -3.2, 8.0, 2.2, WIZARD_HAT)
            px(4.5, -5.2, 5.0, 2.0, WIZARD_HAT)
            px(6.0, -6.8, 2.2, 1.6, WIZARD_HAT)
            px(3.0, -1.8, 8.0, 0.7, WIZARD_TRIM)
            # Wand in right hand
            wy = right_arm_y - 0.8
            px(13.2, wy + 1.0, 3.2, 0.7, QColor("#78350F"))
            px(16.0, wy + 0.5, 1.4, 1.4, WIZARD_TRIM)
        elif state == "READING":
            # Open pixel book held in front
            px(2.8, 4.4, 4.1, 3.8, BOOK_COVER)
            px(7.1, 4.4, 4.1, 3.8, BOOK_COVER)
            px(3.2, 4.8, 3.5, 3.0, BOOK_PAGE)
            px(7.3, 4.8, 3.5, 3.0, BOOK_PAGE)
            px(3.7, 5.4, 2.4, 0.4, QColor("#94A3B8"))
            px(3.7, 6.2, 2.0, 0.4, QColor("#94A3B8"))
            px(7.8, 5.4, 2.4, 0.4, QColor("#94A3B8"))
            px(7.8, 6.2, 2.2, 0.4, QColor("#94A3B8"))
        elif state == "WORKOUT":
            # Two pixel dumbbells lifted up and down!
            px(-2.2, left_arm_y - 0.6, 1.3, 2.8, DUMBBELL_METAL)
            px(-0.9, left_arm_y + 0.4, 2.0, 0.8, QColor("#CBD5E1"))
            px(1.1, left_arm_y - 0.6, 1.1, 2.8, DUMBBELL_METAL)
            px(11.8, right_arm_y - 0.6, 1.1, 2.8, DUMBBELL_METAL)
            px(12.9, right_arm_y + 0.4, 2.0, 0.8, QColor("#CBD5E1"))
            px(14.9, right_arm_y - 0.6, 1.3, 2.8, DUMBBELL_METAL)
        elif state == "PARTY":
            # Striped party cone hat!
            px(4.2, -1.6, 5.6, 1.6, QColor("#EC4899"))
            px(5.2, -3.2, 3.6, 1.6, QColor("#FACC15"))
            px(6.1, -4.6, 1.8, 1.4, QColor("#38BDF8"))
            px(6.3, -5.6, 1.4, 1.1, QColor("#F8FAFC"))
        elif state == "RAIN_CLOUD":
            # Cute umbrella held overhead + tiny rain cloud dripping above!
            px(12.8, -5.8, 0.7, 6.8, QColor("#64748B"))
            px(2.2, -6.5, 11.4, 1.5, UMBRELLA_TOP)
            px(4.0, -7.8, 7.8, 1.4, QColor("#FBBF24"))
            # Tiny gray cloud floating above the umbrella
            cx_off = math.sin(anim_t * 2.5) * 0.8
            px(3.5 + cx_off, -11.5, 7.0, 2.0, CLOUD_GRAY)
            px(5.0 + cx_off, -12.7, 4.0, 1.4, QColor("#CBD5E1"))
            for i in range(3):
                ry = -9.2 + ((anim_t * 6.0 + i * 1.1) % 2.6)
                px(4.6 + i * 2.2 + cx_off, ry, 0.5, 0.9, RAIN_DROP)
        elif state == "SKATEBOARD":
            # Pixel skateboard with rolling wheels under Clawd's feet!
            px(0.5, 9.7, 13.0, 1.2, SKATE_DECK)
            px(-0.6, 9.2, 1.3, 1.1, SKATE_DECK)
            px(13.3, 9.2, 1.3, 1.1, SKATE_DECK)
            px(2.4, 10.9, 1.8, 1.6, SKATE_WHEEL)
            px(9.8, 10.9, 1.8, 1.6, SKATE_WHEEL)
        elif state == "MORTAR":
            if is_airborne:
                # Cool shoulder-mounted pixel Bazooka / Rocket Launcher while jetpack-hovering!
                painter.save()
                painter.translate(12.2 * s, 2.2 * s)
                painter.rotate(-22.0)
                # Flared exhaust cone at back
                painter.fillRect(QRectF(-5.8 * s, -1.7 * s, 1.5 * s, 3.4 * s), QColor("#334155"))
                painter.fillRect(QRectF(-6.3 * s, -2.0 * s, 0.8 * s, 4.0 * s), QColor("#1E293B"))
                # Main olive-drab launcher tube + highlight & dark bottom shade
                painter.fillRect(QRectF(-4.3 * s, -1.4 * s, 9.6 * s, 2.8 * s), QColor("#3F6212"))
                painter.fillRect(QRectF(-4.3 * s, -1.4 * s, 9.6 * s, 0.7 * s), QColor("#65A30D"))
                painter.fillRect(QRectF(-4.3 * s, 0.8 * s, 9.6 * s, 0.6 * s), QColor("#1A2E05"))
                # Hazard yellow band & steel muzzle collar
                painter.fillRect(QRectF(2.5 * s, -1.5 * s, 1.2 * s, 3.0 * s), QColor("#FACC15"))
                painter.fillRect(QRectF(4.6 * s, -1.75 * s, 1.1 * s, 3.5 * s), QColor("#475569"))
                # Red-white warhead nose peeking out of muzzle!
                pulse = 0.25 * math.sin(anim_t * 14.0)
                painter.fillRect(QRectF((5.7 + pulse) * s, -1.0 * s, 1.3 * s, 2.0 * s), QColor("#F8FAFC"))
                painter.fillRect(QRectF((6.8 + pulse) * s, -0.75 * s, 1.1 * s, 1.5 * s), QColor("#EF4444"))
                painter.fillRect(QRectF((7.8 + pulse) * s, -0.4 * s, 0.6 * s, 0.8 * s), QColor("#F97316"))
                # Top optical red-dot sight & bottom grip
                painter.fillRect(QRectF(0.2 * s, -2.6 * s, 2.2 * s, 1.0 * s), QColor("#1E293B"))
                painter.fillRect(QRectF(2.1 * s, -2.4 * s, 0.5 * s, 0.6 * s), QColor("#EF4444"))
                painter.fillRect(QRectF(0.6 * s, 1.4 * s, 1.1 * s, 1.6 * s), QColor("#1E293B"))
                painter.restore()
            else:
                # Heavy grounded military pixel mortar cannon with A-frame legs, brass gear & spare shell!
                painter.save()
                painter.translate(15.2 * s, 6.2 * s)
                painter.rotate(-40.0)
                # Reinforced breech cap
                painter.fillRect(QRectF(-1.7 * s, 0.8 * s, 3.4 * s, 1.4 * s), QColor("#1E293B"))
                # Thick multi-tone barrel
                painter.fillRect(QRectF(-1.6 * s, -5.2 * s, 3.2 * s, 6.2 * s), QColor("#334155"))
                painter.fillRect(QRectF(-1.6 * s, -5.2 * s, 0.9 * s, 6.2 * s), QColor("#64748B"))  # metallic highlight
                painter.fillRect(QRectF(0.9 * s, -5.2 * s, 0.7 * s, 6.2 * s), QColor("#0F172A"))    # shadow
                # Yellow warning stripe & flared muzzle ring
                painter.fillRect(QRectF(-1.7 * s, -3.2 * s, 3.4 * s, 0.9 * s), QColor("#FACC15"))
                painter.fillRect(QRectF(-2.1 * s, -5.8 * s, 4.2 * s, 1.2 * s), QColor("#475569"))
                # Glowing orange muzzle bore
                painter.fillRect(QRectF(-1.1 * s, -5.4 * s, 2.2 * s, 0.65 * s), QColor("#F97316"))
                painter.restore()
                # Heavy steel baseplate + angled bipod struts + brass elevation wheel
                px(12.2, 8.6, 6.4, 1.3, QColor("#1E293B"))
                px(12.8, 8.2, 5.2, 0.6, QColor("#475569"))
                px(13.6, 5.8, 1.1, 2.8, QColor("#475569"))
                px(16.6, 6.2, 1.1, 2.4, QColor("#334155"))
                px(14.7, 5.5, 1.4, 1.4, QColor("#F59E0B"))  # brass elevation gear
                # Tiny spare mortar shell standing next to the base!
                px(19.0, 7.2, 1.3, 2.6, QColor("#4D7C0F"))
                px(19.2, 6.5, 0.9, 0.8, QColor("#EF4444"))
        elif state == "SLEEP":
            b_rad = (1.1 + 0.55 * math.sin(anim_t * 2.4)) * s
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setBrush(BUBBLE_SNOT)
            painter.setPen(QPen(QColor("#E0F2FE"), 1.0))
            painter.drawEllipse(QPointF(10.6 * s, 3.8 * s), b_rad, b_rad)

        # --- UNLOCKABLE LEVEL 4+ GOLDEN CROWN & LEVEL 6+ STAR HALO ---
        if show_accessories and state not in ("WIZARD", "PARTY", "RAIN_CLOUD", "SLEEP"):
            if level >= 4 and state not in ("HEADPHONES", "MUSIC_DANCE"):
                px(4.2, -1.6, 5.6, 1.6, QColor("#FACC15"))
                px(4.2, -2.7, 1.3, 1.2, QColor("#FDE047"))
                px(6.35, -3.1, 1.3, 1.6, QColor("#FDE047"))
                px(8.5, -2.7, 1.3, 1.2, QColor("#FDE047"))
                px(6.6, -1.2, 0.8, 0.8, QColor("#EF4444"))
                px(4.8, -1.2, 0.6, 0.6, QColor("#38BDF8"))
                px(8.6, -1.2, 0.6, 0.6, QColor("#38BDF8"))
            if level >= 6:
                hy = -4.6 + math.sin(anim_t * 4.0) * 0.45
                px(4.2, hy, 5.6, 0.65, QColor("#FEF08A"))
                px(3.6, hy + 0.3, 0.8, 0.45, QColor("#FACC15"))
                px(9.6, hy + 0.3, 0.8, 0.45, QColor("#FACC15"))

        painter.restore()

        # --- PARTICLES (Hearts, Zzz, Music, Code, Sparkles, Gaming, Magic, Confetti, Sweat) ---
        if state == "HAPPY":
            self._draw_hearts(painter, lx + w / 2.0, ly - 6, anim_t)
        elif state in ("DANCE", "HEADPHONES", "MUSIC_DANCE"):
            self._draw_music_notes(painter, lx + w / 2.0, ly - 8, anim_t)
        elif state == "CODE_LAPTOP":
            self._draw_code_sparks(painter, lx + w / 2.0, ly - 6, anim_t)
        elif state == "BACKFLIP":
            self._draw_sparkles(painter, lx + w / 2.0, ly + h / 2.0, anim_t)
        elif state == "GAMING":
            self._draw_gaming_sparks(painter, lx + w / 2.0, ly - 6, anim_t)
        elif state == "WIZARD":
            self._draw_magic_stars(painter, lx + w + 8, ly, anim_t)
        elif state == "PARTY":
            self._draw_confetti(painter, lx + w / 2.0, ly - 10, anim_t)
        elif state == "WORKOUT" or (state == "DRAGGED" and expression == "dizzy"):
            self._draw_sweat(painter, lx + w / 2.0, ly, anim_t)
        elif state == "DIZZY":
            self._draw_dizzy_stars(painter, lx + w / 2.0, ly - 6, anim_t)
        elif state == "SQUISH":
            self._draw_sparkles(painter, lx + w / 2.0, ly + h / 2.0, anim_t)
        elif state == "SLEEP":
            self._draw_zzz(painter, lx + w + 2, ly - 2, anim_t)
        elif state == "STARTLED":
            self._draw_exclamation(painter, lx + w / 2.0, ly - 10)

        # --- SPEECH BUBBLE (auto-lifted above tall props like parachute, rain cloud, wizard/party hat) ---
        if show_speech and speech_text:
            extra_lift = 0.0
            if (state in ("HOP", "FALL") and travel_style == "parachute") or state == "RAIN_CLOUD":
                extra_lift = self.scale * 13.0
            elif state in ("WIZARD", "PARTY"):
                extra_lift = self.scale * 6.5
            elif state == "HEADPHONES":
                extra_lift = self.scale * 2.5
            self._draw_speech_bubble(
                painter, lx + w / 2.0, ly - 8.0 - extra_lift, speech_text, canvas_size
            )
