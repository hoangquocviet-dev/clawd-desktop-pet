"""Gọi Gemini hoặc API tương thích OpenAI, tự đổi khóa khi hết lượt."""

from __future__ import annotations

import base64
import json
import os
import re
import sys
from pathlib import Path
from typing import Optional

import mss
import requests
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

from clawd.ai.prompts import STUDY_SYSTEM_PROMPT, SYSTEM_PROMPT
from clawd.brain.directive import AIDirective
from clawd.system.world import WorldSnapshot


_SHARED_KEY_MGR = None
_KEY_POOL_DIR = (os.environ.get("CLAWD_KEY_POOL_DIR") or "").strip()
if _KEY_POOL_DIR and (Path(_KEY_POOL_DIR) / "gemini_key_manager.py").exists():
    if _KEY_POOL_DIR not in sys.path:
        sys.path.insert(0, _KEY_POOL_DIR)
    try:
        import gemini_key_manager as _SHARED_KEY_MGR  # type: ignore
    except Exception:
        _SHARED_KEY_MGR = None


def _capture_downscaled_jpeg_b64(max_width: int = 512) -> Optional[str]:
    try:
        with mss.mss() as sct:
            raw = sct.grab(sct.monitors[1])
        img = QImage(raw.bgra, raw.width, raw.height, raw.width * 4, QImage.Format.Format_RGB32)
        if img.width() > max_width:
            img = img.scaledToWidth(max_width, Qt.TransformationMode.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        if not img.save(buf, "JPEG", 62):
            return None
        return base64.b64encode(buf.data().data()).decode("ascii")
    except Exception:
        return None


def _is_unaccented_vietnamese(text: str) -> bool:
    """Detect when the LLM accidentally outputs ASCII unaccented Vietnamese (e.g. 'Minh dang bay...')."""
    s = text.strip()
    if len(s) < 8 or len(s.split()) < 3:
        return False
    # If there are NO non-ASCII characters at all in a 3+ word sentence, it's missing Vietnamese diacritics!
    return all(ord(ch) < 128 for ch in s)


def _extract_json(text: str) -> Optional[dict]:
    """First JSON object found in a model reply, or None."""
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        return None
    try:
        parsed = json.loads(m.group(0))
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


class ProvidersMixin:
    """Gọi Gemini hoặc API tương thích OpenAI, tự đổi khóa khi hết lượt."""

    def _openai_key(self) -> str:
        """Key for the OpenAI-compatible server; a local server (Ollama) needs none."""
        key = self.cfg.resolved_api_key()
        if not key and ("localhost" in self.cfg.ai_base_url or "127.0.0.1" in self.cfg.ai_base_url):
            return "ollama"
        return key

    def _post_openai(self, messages: list[dict], max_tokens: int, temperature: float, timeout: float) -> str:
        resp = requests.post(
            f"{self.cfg.ai_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self._openai_key()}", "Content-Type": "application/json"},
            json={
                "model": self.cfg.ai_model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": messages,
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        text = str(resp.json()["choices"][0]["message"]["content"] or "")
        self.last_status = f"OpenAI API OK ({self.cfg.ai_model})"
        return text

    def _ask_long_text(self, prompt: str, max_tokens: int) -> Optional[str]:
        """Ask for a long JSON answer, only from the provider chosen in Settings."""
        if self.cfg.ai_provider == "gemini":
            return self._call_gemini_text(prompt, max_tokens=max_tokens, json_mode=True)
        if self.cfg.ai_provider == "openai_compatible" and self._openai_key():
            return self._post_openai([{"role": "user", "content": prompt}], max_tokens, 1.0, 35)
        return None

    def _ask_chat_text(self, prompt: str, json_mode: bool = False) -> Optional[str]:
        """Ask for a chat reply, only from the provider chosen in Settings."""
        if self.cfg.ai_provider == "gemini":
            return self._call_gemini_text_with_rotation(prompt, json_mode=json_mode)
        if self.cfg.ai_provider == "openai_compatible" and self._openai_key():
            return self._post_openai([{"role": "user", "content": prompt}], 220, 0.7, 14)
        return None

    def _call_gemini_text(self, prompt_text: str, max_tokens: int = 800, json_mode: bool = False) -> Optional[str]:
        def _run_once(api_key: str, key_type: str) -> tuple[Optional[str], bool]:
            is_ve = key_type == "vertex_express" or api_key.startswith("AQ.")
            models = ["gemini-3.5-flash-lite", self.cfg.ai_model] if is_ve else [self.cfg.ai_model, "gemini-flash-lite-latest", "gemini-2.5-flash"]
            headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
            gen_cfg: dict = {"temperature": 1.0, "maxOutputTokens": max_tokens}
            if json_mode:
                gen_cfg["responseMimeType"] = "application/json"
            payload = {"contents": [{"role": "user", "parts": [{"text": prompt_text}]}], "generationConfig": gen_cfg}
            for model in dict.fromkeys(m for m in models if m):
                try:
                    resp = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        headers=headers,
                        json=payload,
                        timeout=35,
                    )
                    if resp.status_code in (400, 404):
                        continue
                    if resp.status_code in (429, 403):
                        return None, True
                    resp.raise_for_status()
                    txt = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                    if txt:
                        return txt, False
                except Exception:
                    continue
            return None, False

        manual_key = self.cfg.ai_api_key.strip()
        if manual_key:
            kt = "vertex_express" if manual_key.startswith("AQ.") else "ai_studio"
            txt, _ = _run_once(manual_key, kt)
            return txt

        if self.cfg.ai_use_shared_pool and _SHARED_KEY_MGR is not None:
            tool_name = self.cfg.ai_tool_name or "clawd-desktop-pet"
            key_obj = _SHARED_KEY_MGR.acquire_key_for_tool(tool_name, prefer_key_type="ai_studio")
            for _ in range(3):
                if not key_obj or not key_obj.get("key"):
                    break
                api_key = str(key_obj["key"])
                kt = _SHARED_KEY_MGR.infer_key_type(key_obj)
                txt, rate_limited = _run_once(api_key, kt)
                if txt:
                    return txt
                if rate_limited:
                    key_obj = _SHARED_KEY_MGR.rotate_key_on_exhausted(tool_name, api_key, prefer_key_type="ai_studio")
                    continue
                break

        fb = self.cfg.resolved_api_key()
        if fb:
            kt = "vertex_express" if fb.startswith("AQ.") else "ai_studio"
            txt, _ = _run_once(fb, kt)
            return txt
        return None

    def _call_gemini_text_with_rotation(self, prompt: str, json_mode: bool = False) -> Optional[str]:
        manual_key = self.cfg.ai_api_key.strip()
        if manual_key:
            kt = "vertex_express" if manual_key.startswith("AQ.") else "ai_studio"
            return self._call_gemini_plain_text(prompt, manual_key, key_type=kt, label="Manual Key", json_mode=json_mode)

        if self.cfg.ai_use_shared_pool and _SHARED_KEY_MGR is not None:
            tool_name = self.cfg.ai_tool_name or "clawd-desktop-pet"
            key_obj = _SHARED_KEY_MGR.acquire_key_for_tool(tool_name, prefer_key_type="ai_studio")
            for _ in range(3):
                if not key_obj or not key_obj.get("key"):
                    break
                api_key = str(key_obj["key"])
                kt = _SHARED_KEY_MGR.infer_key_type(key_obj)
                label = str(key_obj.get("label") or "Pool Key")
                try:
                    return self._call_gemini_plain_text(prompt, api_key, key_type=kt, label=label, json_mode=json_mode)
                except requests.HTTPError as http_err:
                    status = http_err.response.status_code if http_err.response is not None else 0
                    if status in (429, 403):
                        key_obj = _SHARED_KEY_MGR.rotate_key_on_exhausted(
                            tool_name, api_key, prefer_key_type="ai_studio"
                        )
                        continue
                    raise

        fallback_key = self.cfg.resolved_api_key()
        if fallback_key:
            kt = "vertex_express" if fallback_key.startswith("AQ.") else "ai_studio"
            return self._call_gemini_plain_text(prompt, fallback_key, key_type=kt, label="Shared .env", json_mode=json_mode)
        return None

    def _call_gemini_plain_text(
        self,
        prompt: str,
        api_key: str,
        key_type: str = "ai_studio",
        label: str = "",
        json_mode: bool = False,
    ) -> Optional[str]:
        is_ve = key_type == "vertex_express" or api_key.startswith("AQ.")
        candidate_models = (
            ["gemini-3.5-flash-lite", self.cfg.ai_model]
            if is_ve
            else [self.cfg.ai_model, "gemini-flash-lite-latest", "gemini-2.5-flash"]
        )
        seen: set[str] = set()
        models = [m for m in candidate_models if m and not (m in seen or seen.add(m))]
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        gen_cfg: dict = {"temperature": 0.7, "maxOutputTokens": 220}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = requests.post(url, headers=headers, json=payload, timeout=14)
            if resp.status_code in (400, 404):
                continue
            if resp.status_code in (429, 403):
                resp.raise_for_status()
            resp.raise_for_status()
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            if text:
                self.last_status = f"Gemini Chat OK ({model} | {label})"
                return text
        return None

    def _call_gemini_with_rotation(self, world: WorldSnapshot) -> Optional[AIDirective]:
        """Acquire Gemini key from Settings, optional external key pool, or .env / OS env."""
        # 1. If user manually pasted a key in Settings, use that first
        manual_key = self.cfg.ai_api_key.strip()
        if manual_key:
            key_type = "vertex_express" if manual_key.startswith("AQ.") else "ai_studio"
            return self._call_gemini(world, manual_key, key_type=key_type, label="Manual Key")

        # 2. Optional external key pool plugin (when CLAWD_KEY_POOL_DIR is configured)
        if self.cfg.ai_use_shared_pool and _SHARED_KEY_MGR is not None:
            tool_name = self.cfg.ai_tool_name or "clawd-desktop-pet"
            key_obj = _SHARED_KEY_MGR.acquire_key_for_tool(tool_name, prefer_key_type="ai_studio")
            for _attempt in range(3):
                if not key_obj or not key_obj.get("key"):
                    break
                api_key = str(key_obj["key"])
                key_type = _SHARED_KEY_MGR.infer_key_type(key_obj)
                label = str(key_obj.get("label") or "Pool Key")
                try:
                    return self._call_gemini(world, api_key, key_type=key_type, label=label)
                except requests.HTTPError as http_err:
                    status = http_err.response.status_code if http_err.response is not None else 0
                    if status in (429, 403):
                        # Rotate exhausted key back to pool and grab next available key
                        key_obj = _SHARED_KEY_MGR.rotate_key_on_exhausted(
                            tool_name, api_key, prefer_key_type="ai_studio"
                        )
                        continue
                    raise

        # 3. Fallback to local .env or OS environment variable (GEMINI_API_KEY)
        fallback_key = self.cfg.resolved_api_key()
        if fallback_key:
            key_type = "vertex_express" if fallback_key.startswith("AQ.") else "ai_studio"
            return self._call_gemini(world, fallback_key, key_type=key_type, label="Env Key")

        return None

    def _active_prompt(self) -> str:
        if self.study_mode:
            return STUDY_SYSTEM_PROMPT
        if self.learned_persona:
            return (
                f"{SYSTEM_PROMPT}\n\nPHONG CÁCH VỪA HỌC ĐƯỢC "
                f"(BẮT BUỘC NÓI THEO CHẤT NÀY, DÙNG TỪ NGỮ MỚI): {self.learned_persona}"
            )
        return SYSTEM_PROMPT

    def _call_gemini(
        self,
        world: WorldSnapshot,
        api_key: str,
        key_type: str = "ai_studio",
        label: str = "",
    ) -> Optional[AIDirective]:
        context_text = self._build_context_summary(world)
        parts: list[dict] = [{"text": f"{self._active_prompt()}\n\nNgữ cảnh hiện tại:\n{context_text}"}]

        if self.cfg.ai_vision_screenshot:
            b64 = _capture_downscaled_jpeg_b64(512)
            if b64:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})

        is_vertex_express = key_type == "vertex_express" or api_key.startswith("AQ.")
        candidate_models = (
            ["gemini-3.5-flash-lite", self.cfg.ai_model]
            if is_vertex_express
            else [self.cfg.ai_model, "gemini-flash-lite-latest", "gemini-2.5-flash"]
        )
        # Deduplicate while preserving order
        seen: set[str] = set()
        models = [m for m in candidate_models if m and not (m in seen or seen.add(m))]

        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.9,
                "maxOutputTokens": 200,
                "responseMimeType": "application/json",
            },
        }

        last_http_err: Optional[requests.HTTPError] = None
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = requests.post(url, headers=headers, json=payload, timeout=14)
            if resp.status_code in (400, 404):
                # Model not supported for this key type; try next candidate
                continue
            try:
                resp.raise_for_status()
            except requests.HTTPError as err:
                last_http_err = err
                if resp.status_code in (429, 403):
                    raise
                continue

            data = resp.json()
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            parsed = _extract_json(raw_text)
            if parsed:
                self.last_status = f"Gemini OK ({model} | {label})"
                return self._dict_to_directive(parsed, drop_unaccented=True)

        if last_http_err is not None:
            raise last_http_err
        return None

    def _call_openai_compat(self, world: WorldSnapshot) -> Optional[AIDirective]:
        context_text = self._build_context_summary(world)
        user_content: list[dict] = [{"type": "text", "text": f"Ngữ cảnh hiện tại:\n{context_text}"}]

        if self.cfg.ai_vision_screenshot:
            b64 = _capture_downscaled_jpeg_b64(512)
            if b64:
                user_content.append(
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                )

        messages = [
            {"role": "system", "content": self._active_prompt()},
            {"role": "user", "content": user_content},
        ]
        parsed = _extract_json(self._post_openai(messages, 200, 0.9, 14))
        return self._dict_to_directive(parsed) if parsed else None

    def _build_context_summary(self, world: WorldSnapshot) -> str:
        fg = world.foreground_window
        hg, th, en = self.vital_stats
        share_titles = self.cfg.ai_vision_screenshot
        fg_title = (fg.title[:60] if share_titles else "(ẩn)") if fg else "Desktop"
        lines = [
            f"clawd_stats: Ăn={int(round(hg))}% | Nước={int(round(th))}% | Ngủ={int(round(en))}%",
            f"foreground_app: {fg.process_name if fg else 'Desktop'} | title: {fg_title}",
            f"idle_seconds: {int(world.idle_seconds)}",
            f"mouse_pos: {world.mouse_pos}",
            "objects:",
        ]
        for obj in (world.popups[:3] + world.ui_elements[:8] + world.windows[:4] + world.desktop_icons[:5]):
            r = obj.rect
            label = obj.title[:35] if share_titles else obj.process_name
            lines.append(
                f"  - id={obj.id} kind={obj.kind} title='{label}' rect=({r.left},{r.top},{r.right},{r.bottom})"
            )
        return "\n".join(lines)

    def _dict_to_directive(self, d: dict, drop_unaccented: bool = False) -> AIDirective:
        bubble = str(d.get("speech_bubble") or "").strip()
        try:
            duration = float(d.get("duration_sec") or 9.0)
        except (TypeError, ValueError):
            duration = 9.0
        if drop_unaccented and bubble and _is_unaccented_vietnamese(bubble):
            bubble = ""
        return AIDirective(
            action=str(d.get("action") or "WALK"),
            target_id=d.get("target_id"),
            side=str(d.get("side") or "auto"),
            expression=str(d.get("expression") or "normal"),
            speech_bubble=bubble,
            duration_sec=duration,
        )
