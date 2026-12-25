from __future__ import annotations

import ctypes
import math
import threading
import time
from ctypes import POINTER, c_float, c_uint, c_void_p

try:
    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
except Exception:
    comtypes = None  # type: ignore


if comtypes is not None:
    CLSID_MMDeviceEnumerator = GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    IID_IMMDeviceEnumerator = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    IID_IAudioMeterInformation = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")

    class IAudioMeterInformation(IUnknown):
        _iid_ = IID_IAudioMeterInformation
        _methods_ = [
            COMMETHOD([], HRESULT, "GetPeakValue", (["out"], POINTER(c_float), "pfPeak")),
            COMMETHOD([], HRESULT, "GetMeteringChannelCount", (["out"], POINTER(c_uint), "pnChannelCount")),
            COMMETHOD([], HRESULT, "GetChannelsPeakValues", (["in"], c_uint, "u32ChannelCount"), (["out"], POINTER(c_float), "afPeakValues")),
            COMMETHOD([], HRESULT, "QueryHardwareSupport", (["out"], POINTER(c_uint), "pdwHardwareSupportMask")),
        ]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [
            COMMETHOD(
                [],
                HRESULT,
                "Activate",
                (["in"], POINTER(GUID), "iid"),
                (["in"], c_uint, "dwClsCtx"),
                (["in"], c_void_p, "pActivationParams"),
                (["out"], POINTER(POINTER(IUnknown)), "ppInterface"),
            ),
        ]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = IID_IMMDeviceEnumerator
        _methods_ = [
            COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint, "dataFlow"), (["in"], c_uint, "dwStateMask"), (["out"], POINTER(c_void_p), "ppDevices")),
            COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint, "dataFlow"), (["in"], c_uint, "role"), (["out"], POINTER(POINTER(IMMDevice)), "ppEndpoint")),
        ]


DEVICE_RECHECK_SEC = 4.0


class SystemAudioMeter:
    """Reads live Windows speaker output peak level (0..1) via CoreAudio IAudioMeterInformation.
    Never records audio — only reads peak amplitude so Clawd dances to your real music!"""

    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._enabled: bool = True
        self.peak: float = 0.0
        self.smooth_peak: float = 0.0
        self.is_music_playing: bool = False
        self._active_streak: float = 0.0
        self._quiet_streak: float = 0.0
        self.eq_bars: list[float] = [0.1, 0.1, 0.1, 0.1, 0.1]

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.peak = 0.0
            self.smooth_peak = 0.0
            self.is_music_playing = False

    def start(self) -> None:
        if comtypes is None or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    @staticmethod
    def _open_default_meter():
        enum = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_ALL)
        dev = enum.GetDefaultAudioEndpoint(0, 1)  # eRender=0, eMultimedia=1
        iface = dev.Activate(ctypes.byref(IID_IAudioMeterInformation), comtypes.CLSCTX_ALL, None)
        return iface.QueryInterface(IAudioMeterInformation)

    def _loop(self) -> None:
        try:
            comtypes.CoInitialize()
        except Exception:
            return
        meter = None
        last_init_try = 0.0
        try:
            while not self._stop.is_set():
                if not self._enabled:
                    self._stop.wait(0.25)
                    continue
                now = time.monotonic()
                if (now - last_init_try) > DEVICE_RECHECK_SEC:
                    last_init_try = now
                    try:
                        meter = self._open_default_meter()
                    except Exception:
                        meter = None

                raw_peak = 0.0
                if meter is not None:
                    try:
                        raw_peak = max(0.0, min(1.0, float(meter.GetPeakValue())))
                    except Exception:
                        meter = None
                        raw_peak = 0.0

                self.peak = raw_peak
                self.smooth_peak = self.smooth_peak * 0.65 + raw_peak * 0.35

                # Adaptive polling: 15Hz (65ms) while audio is active, ~4.5Hz (220ms) during extended silence
                sleep_s = 0.065 if (self.is_music_playing or self._active_streak > 0.0 or raw_peak >= 0.02) else 0.22
                # Require ~1.4s of real audio before entering music-dance, and ~2.2s of silence to stop
                if raw_peak >= 0.035:
                    self._active_streak += sleep_s
                    self._quiet_streak = 0.0
                    if self._active_streak >= 1.4:
                        self.is_music_playing = True
                else:
                    self._quiet_streak += sleep_s
                    self._active_streak = max(0.0, self._active_streak - 0.04)
                    if self._quiet_streak >= 2.2:
                        self.is_music_playing = False

                # Synthesize 5 lively pixel equalizer bars driven by live audio peak!
                if self.is_music_playing or raw_peak >= 0.02:
                    t = now * 11.0
                    base = min(1.0, self.smooth_peak * 2.2)
                    self.eq_bars = [
                        max(0.08, min(1.0, base * (0.55 + 0.45 * abs(math.sin(t + i * 1.15)))))
                        for i in range(5)
                    ]
                self._stop.wait(sleep_s)
        finally:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass
