from __future__ import annotations

import datetime
import os
import threading
import requests


LATITUDE = os.environ.get("CLAWD_LATITUDE", "")
LONGITUDE = os.environ.get("CLAWD_LONGITUDE", "")


class WeatherService:
    """Lightweight background weather fetcher (no API key needed) to reflect real outside
    weather & day/night atmosphere softly on the Desktop."""

    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.condition: str = "clear"  # "clear" | "rain" | "cloudy"
        self.temp_c: int = 26
        self.city: str = "Khu vực này"
        self.desc: str = "Khu vực này: Trời đẹp"

    @property
    def is_night(self) -> bool:
        h = datetime.datetime.now().hour
        return h >= 19 or h < 5

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _fetch_once(self) -> bool:
        """Update the weather; False when neither service answered (e.g. Wi-Fi is not up yet at startup)."""
        # 1) Primary: Open-Meteo, when CLAWD_LATITUDE and CLAWD_LONGITUDE are set
        try:
            if not (LATITUDE and LONGITUDE):
                raise ValueError("no coordinates set")
            resp = requests.get(
                f"https://api.open-meteo.com/v1/forecast?latitude={LATITUDE}&longitude={LONGITUDE}&current=temperature_2m,weather_code&timezone=auto",
                timeout=8,
                headers={"User-Agent": "ClawdDesktopPet/2.0"},
            )
            if resp.status_code == 200:
                cur = (resp.json().get("current") or {})
                if "weather_code" in cur:
                    self.temp_c = int(round(float(cur.get("temperature_2m", 26))))
                    wmo = int(cur.get("weather_code", 0))
                    self.city = "Khu vực này"
                    if wmo >= 51:  # Drizzle, rain, showers, thunderstorm (WMO 51..99)
                        self.condition = "rain"
                        self.desc = f"Khu vực này đang mưa ({self.temp_c}°C)"
                    elif wmo in (2, 3, 45, 48):  # Partly cloudy, overcast, fog
                        self.condition = "cloudy"
                        self.desc = f"Khu vực này nhiều mây ({self.temp_c}°C)"
                    else:  # 0 (clear) or 1 (mainly clear)
                        self.condition = "clear"
                        self.desc = f"Khu vực này trời quang ({self.temp_c}°C)"
                    return True
        except Exception:
            pass

        # 2) Fallback: wttr.in, which finds the area by itself
        try:
            resp = requests.get(
                "https://wttr.in/?format=j1",
                timeout=8,
                headers={"User-Agent": "ClawdDesktopPet/2.0"},
            )
            if resp.status_code != 200:
                return False
            data = resp.json()
            cur = (data.get("current_condition") or [{}])[0]
            self.temp_c = int(cur.get("temp_C", 26))
            code = int(cur.get("weatherCode", 113))
            desc_raw = ((cur.get("weatherDesc") or [{}])[0].get("value") or "").lower()
            self.city = "Khu vực này"
            if code >= 176 or any(k in desc_raw for k in ("rain", "drizzle", "shower", "thunder", "storm")):
                self.condition = "rain"
                self.desc = f"Khu vực này đang mưa ({self.temp_c}°C)"
            elif code in (116, 119, 122, 143, 248, 260) or any(k in desc_raw for k in ("cloud", "overcast", "mist", "fog")):
                self.condition = "cloudy"
                self.desc = f"Khu vực này nhiều mây ({self.temp_c}°C)"
            else:
                self.condition = "clear"
                self.desc = f"Khu vực này trời quang ({self.temp_c}°C)"
            return True
        except Exception:
            return False

    def _loop(self) -> None:
        while not self._stop.is_set():
            ok = self._fetch_once()
            self._stop.wait(1800.0 if ok else 60.0)
