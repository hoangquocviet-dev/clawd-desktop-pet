# Clawd Desktop Pet

An interactive pixel desktop companion for Windows built with Python, PySide6, Win32 APIs, and Windows UI Automation. Runs smoothly at 60 FPS on top of application windows, popups, and desktop icons with click-through transparent rendering.

## Key Features
- **Always-on-top 60 FPS Overlay**: Transparent click-through rendering with DPI scaling support (100% / 125% / 150%) and no `Alt+Tab` focus stealing.
- **Full-Desktop Spatial Awareness**: Walks, sits, and climbs along active window edges, popups, and desktop icons, tracking windows smoothly as you drag them.
- **Virtual Occlusion & Peeking**: Hides behind window borders, taskbar, or screen edges and peeks out to follow your cursor.
- **Rich Animations & Mini-Activities**: Rocket launch, running jump, parachute glide, typing-speed sync (count-only, never logs keystrokes), system audio dancing, weather effects, sticky notes, reminders, and Pomodoro break nudges.
- **Hybrid AI Director (Optional)**: Supports Google Gemini (`GEMINI_API_KEY`), any OpenAI-compatible endpoint (including local Ollama), or works completely offline in **Local Smart Mode**.

## Quick Start

### 1. Install Dependencies
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Optional AI Configuration
Copy `.env.example` to `.env` and add your API key (or configure it inside the in-app **Settings** dialog):
```bash
copy .env.example .env
```
If no key is provided, Clawd automatically runs in **Local Smart Mode**.

### 3. Run
```bash
python main.py
```
Or double-click `run.bat`. Right-click Clawd or the System Tray icon to open Settings, toggle startup with Windows, or exit.

## Project Structure
- `main.py` — Entry point (`clawd/app.py`).
- `clawd/brain/` — State machine, autonomy loop, stats, reminders, notes, and mini-games (`ball.py`, `bone.py`, `kite.py`, `puppy.py`).
- `clawd/render/` — Pixel-art renderer, palette, furniture, toys, HUD panels, and effects.
- `clawd/ui/` — Frameless transparent overlay, input handling, quick chat, settings dialog, and tray menu.
- `clawd/system/` — Win32 API wrapper, UI Automation scanner, window/icon geometry, audio meter, typing cadence meter, weather, and startup integration.
- `clawd/ai/` — Pluggable AI director (Gemini, OpenAI-compatible, and offline fallback).
- `clawd/config.py`, `clawd/paths.py`, `clawd/storage.py` — Typed config with automatic backup recovery (`config.backup.json`) and background file persistence.

## Build Standalone Executable
```bash
.venv\Scripts\python.exe -m PyInstaller --noconfirm ClawdPet.spec
```

## License
MIT License — see [LICENSE](LICENSE) for details.
