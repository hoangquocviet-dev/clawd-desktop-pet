from __future__ import annotations

import json
import math
import os
import shutil
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, ClassVar, Optional

from clawd import paths
from clawd.storage import save_text

LIMITS = {
    "pet_scale": (1.2, 6.0),
    "speech_gap_sec": (0, 600),
    "pomodoro_minutes": (5, 180),
    "ai_interval_sec": (15, 300),
    "hud_x": (-32768, 32767),
    "hud_y": (-32768, 32767),
}


def _clean_value(name: str, value: Any, default: Any) -> Any:
    """Value of the right type and range for a setting, or its default when it cannot be used."""
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(number):
        return default
    low, high = LIMITS[name]
    number = max(low, min(high, number))
    return int(number) if isinstance(default, int) else number


def _read_settings(path: Path) -> Optional[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


@dataclass
class PetConfig:
    load_warning: ClassVar[str] = ""

    # Appearance
    pet_scale: float = 2.4  # Pixel size multiplier (~80% of 3.0 -> ~34x24px)
    show_speech_bubbles: bool = True
    speech_gap_sec: int = 60  # Minimum seconds between two self-initiated lines (0 = no limit)
    show_status_hud: bool = True  # Compact Hunger/Thirst/Energy bar on Desktop
    hud_x: int = -1  # Custom saved X position on Desktop (-1 = default top-right)
    hud_y: int = -1  # Custom saved Y position on Desktop (-1 = default top-right)

    # Behavior
    focus_mode: bool = False  # Tuck quietly into corner
    enable_desktop_icons: bool = True
    enable_hiding: bool = True
    enable_typing_sync: bool = True  # Sync Clawd's mini laptop with your typing speed (count-only, never logs keys)
    enable_pomodoro: bool = True  # Gentle break/water reminder
    pomodoro_minutes: int = 50
    enable_music_dance: bool = True  # Dance with equalizer when system audio/music plays
    enable_weather_fx: bool = True  # Soft real-weather rain / night fireflies & stars on Desktop
    enable_mini_cat: bool = True  # Cute pixel kitten companion following Clawd
    show_accessories: bool = True  # Show unlocked Level accessories (cape, crown, halo)

    # AI Director
    ai_enabled: bool = True
    ai_provider: str = "gemini"  # "gemini" | "openai_compatible" | "local_only"
    ai_api_key: str = ""
    ai_tool_name: str = "clawd-desktop-pet"  # Optional tool identifier for custom key pool plugins
    ai_use_shared_pool: bool = False  # Opt-in external key pool via CLAWD_KEY_POOL_DIR env var
    ai_model: str = "gemini-2.5-flash"
    ai_base_url: str = "https://api.openai.com/v1"  # Used when ai_provider == "openai_compatible"
    ai_vision_screenshot: bool = False  # Opt-in: send downscaled screenshot + window titles to AI
    ai_interval_sec: int = 38

    def resolved_api_key(self) -> str:
        """Return manually configured API key or fall back to OS env / local .env file."""
        if self.ai_api_key.strip():
            return self.ai_api_key.strip()
        if self.ai_provider == "gemini":
            env_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
            if env_key:
                return env_key
            return self._read_local_dotenv_key("GEMINI_API_KEY") or self._read_local_dotenv_key("GOOGLE_API_KEY")
        if self.ai_provider == "openai_compatible":
            env_key = (os.environ.get("OPENAI_API_KEY") or "").strip()
            return env_key or self._read_local_dotenv_key("OPENAI_API_KEY")
        return ""

    @staticmethod
    def _read_local_dotenv_key(key_name: str) -> str:
        candidates = []
        custom_env = (os.environ.get("CLAWD_ENV_FILE") or "").strip()
        if custom_env:
            candidates.append(Path(custom_env))
        candidates.append(paths.CONFIG_PATH.with_name(".env"))
        candidates.append(Path.cwd() / ".env")
        for dotenv_path in candidates:
            if not dotenv_path.exists():
                continue
            try:
                for line in dotenv_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    if k.strip() == key_name:
                        val = v.strip().strip('"').strip("'")
                        if val:
                            return val
            except Exception:
                pass
        return ""

    @classmethod
    def load(cls) -> "PetConfig":
        data = _read_settings(paths.CONFIG_PATH)
        if data is not None:
            cfg = cls._from_dict(data)
            save_text(cls._backup_path(), cfg._as_text())
            return cfg
        if not paths.CONFIG_PATH.exists():
            cfg = cls()
            cfg.save()
            return cfg

        broken_copy = paths.CONFIG_PATH.with_name("config.loi.json")
        try:
            shutil.copyfile(paths.CONFIG_PATH, broken_copy)
        except OSError:
            pass
        backup = _read_settings(cls._backup_path())
        cfg = cls._from_dict(backup or {})
        cfg.load_warning = (
            "File cài đặt bị hỏng, tui đã lấy lại bản lưu gần nhất."
            if backup is not None
            else f"File cài đặt bị hỏng nên tui dùng cài đặt mặc định. File cũ được giữ ở {broken_copy.name}."
        )
        cfg.save()
        return cfg

    @classmethod
    def _from_dict(cls, data: dict) -> "PetConfig":
        return cls(**{f.name: _clean_value(f.name, data[f.name], f.default) for f in fields(cls) if f.name in data})

    @staticmethod
    def _backup_path() -> Path:
        return paths.CONFIG_PATH.with_name("config.backup.json")

    def _as_text(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)

    def save(self) -> None:
        save_text(paths.CONFIG_PATH, self._as_text())
        save_text(self._backup_path(), self._as_text())
