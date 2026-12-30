"""Automated unit and integrity tests for Clawd Desktop Pet (zero GUI dependencies required)."""
from __future__ import annotations

import datetime
import glob
import importlib.util
import os
import re
import struct
import sys
import types
import unittest
from types import SimpleNamespace

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _load_module(mod_name: str, rel_path: str):
    full_path = os.path.join(REPO_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(mod_name, full_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


# Load pure-logic modules cleanly without triggering Win32/PySide6/mss imports from package __init__.py
reminder_parser = _load_module("clawd_test_reminder_parser", os.path.join("clawd", "brain", "reminder_parser.py"))
parse_reminder = reminder_parser.parse_reminder

from clawd.config import PetConfig, _clean_value  # noqa: E402

# Load local_fallback.py with lightweight stubs for directive & world so it runs headlessly on Ubuntu & Windows CI
if "clawd.brain" not in sys.modules:
    pkg_brain = types.ModuleType("clawd.brain")
    pkg_brain.__path__ = [os.path.join(REPO_ROOT, "clawd", "brain")]
    sys.modules["clawd.brain"] = pkg_brain
if "clawd.system" not in sys.modules:
    pkg_sys = types.ModuleType("clawd.system")
    pkg_sys.__path__ = [os.path.join(REPO_ROOT, "clawd", "system")]
    sys.modules["clawd.system"] = pkg_sys

directive_mod = _load_module("clawd.brain.directive", os.path.join("clawd", "brain", "directive.py"))
world_mod = types.ModuleType("clawd.system.world")
world_mod.WorldSnapshot = object
sys.modules["clawd.system.world"] = world_mod
local_fallback_mod = _load_module("clawd_test_local_fallback", os.path.join("clawd", "ai", "local_fallback.py"))
LocalFallbackMixin = local_fallback_mod.LocalFallbackMixin


class TestConfigValidation(unittest.TestCase):
    def test_defaults_are_valid(self):
        cfg = PetConfig()
        self.assertGreaterEqual(cfg.pet_scale, 1.2)
        self.assertLessEqual(cfg.pet_scale, 6.0)
        self.assertEqual(cfg.ai_provider, "gemini")

    def test_clean_value_clamps_and_sanitizes(self):
        self.assertEqual(_clean_value("pet_scale", 99.0, 2.4), 6.0)
        self.assertEqual(_clean_value("pet_scale", 0.1, 2.4), 1.2)
        self.assertEqual(_clean_value("pet_scale", "bad", 2.4), 2.4)
        self.assertEqual(_clean_value("pet_scale", float("nan"), 2.4), 2.4)
        self.assertEqual(_clean_value("pet_scale", float("inf"), 2.4), 2.4)
        self.assertEqual(_clean_value("pomodoro_minutes", 500, 50), 180)
        self.assertEqual(_clean_value("pomodoro_minutes", True, 50), 50)
        self.assertEqual(_clean_value("focus_mode", "yes", False), False)
        self.assertEqual(_clean_value("focus_mode", True, False), True)


class TestReminderParser(unittest.TestCase):
    def setUp(self):
        self.now = datetime.datetime(2026, 12, 30, 10, 0, 0)

    def test_relative_minutes(self):
        req = parse_reminder("nhắc tôi sau 15 phút uống nước", self.now)
        self.assertIsNotNone(req)
        self.assertEqual(req.problem, "")
        self.assertAlmostEqual(req.seconds, 15 * 60, delta=1.0)
        self.assertIn("uống nước", req.label.lower())

    def test_clock_time_today(self):
        req = parse_reminder("hẹn giờ 14:30 họp team", self.now)
        self.assertIsNotNone(req)
        self.assertTrue(req.is_clock)
        self.assertEqual(req.problem, "")
        self.assertAlmostEqual(req.seconds, 4.5 * 3600, delta=1.0)

    def test_ignores_music_and_negations(self):
        self.assertIsNone(parse_reminder("nghe nhạc 10 phút cho thư giãn", self.now))
        self.assertIsNone(parse_reminder("đừng nhắc sau 5 phút nữa", self.now))

    def test_rejects_repeating_and_too_far(self):
        rep = parse_reminder("nhắc mỗi 30 phút uống nước", self.now)
        self.assertIsNotNone(rep)
        self.assertTrue(bool(rep.problem))

        far = parse_reminder("nhắc sau 999 giờ kiểm tra", self.now)
        self.assertIsNotNone(far)
        self.assertTrue(bool(far.problem))


class _DummyDirector(LocalFallbackMixin):
    def __init__(self, provider="local_only"):
        self.cfg = SimpleNamespace(ai_provider=provider)
        self.last_status = ""


class TestLocalFallbackDirector(unittest.TestCase):
    def test_sleeps_when_idle(self):
        d = _DummyDirector()
        world = SimpleNamespace(idle_seconds=300, popups=[], foreground_window=None, desktop_icons=[])
        res = d._local_smart_fallback(world)
        self.assertEqual(res.action, "SLEEP")

    def test_reacts_to_code_editor(self):
        d = _DummyDirector()
        fg = SimpleNamespace(id="w1", process_name="Code.exe", title="main.py - Visual Studio Code")
        world = SimpleNamespace(idle_seconds=5, popups=[], foreground_window=fg, desktop_icons=[])
        res = d._local_smart_fallback(world)
        self.assertTrue(bool(res.action))
        self.assertEqual(res.target_id, "w1")

    def test_reacts_to_youtube(self):
        d = _DummyDirector()
        fg = SimpleNamespace(id="w2", process_name="chrome.exe", title="Lo-Fi Beats - YouTube")
        world = SimpleNamespace(idle_seconds=5, popups=[], foreground_window=fg, desktop_icons=[])
        res = d._local_smart_fallback(world)
        self.assertIn(res.action, {"SNACK", "DANCE", "HEADPHONES", "GAMING", "PARTY", "SKATEBOARD", "SUNGLASSES"})


class TestRepoAssetsAndDocs(unittest.TestCase):
    def test_ico_files_valid(self):
        icos = glob.glob(os.path.join(REPO_ROOT, "assets", "icons", "*.ico"))
        self.assertGreaterEqual(len(icos), 1)
        for path in icos:
            with open(path, "rb") as f:
                hdr = f.read(6)
            self.assertEqual(len(hdr), 6, f"Short ICO file: {path}")
            reserved, img_type, count = struct.unpack("<HHH", hdr)
            self.assertEqual(reserved, 0, path)
            self.assertEqual(img_type, 1, path)
            self.assertGreaterEqual(count, 1, path)

    def test_required_files_and_readme_images(self):
        for fname in ("LICENSE", ".env.example", "requirements.txt", "run.bat", "main.py", "README.md"):
            self.assertTrue(os.path.exists(os.path.join(REPO_ROOT, fname)), f"Missing {fname}")
        readme = open(os.path.join(REPO_ROOT, "README.md"), encoding="utf-8").read()
        for rel_img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme):
            if not rel_img.startswith("http"):
                self.assertTrue(os.path.exists(os.path.join(REPO_ROOT, rel_img)), f"Broken README image: {rel_img}")


if __name__ == "__main__":
    unittest.main()
