# ArcadePilot

Local Windows desktop assistant for **legitimately** completing Google Cloud Arcade / Skills Boost labs. You do the
labs; ArcadePilot observes (only when you ask), explains, suggests commands, and tracks your progress.

## Quick start (3 steps)
```
git clone https://github.com/KartikMotkule/ArcadePilot.git
cd ArcadePilot
run.bat
```
`run.bat` creates a local `.venv`, installs everything and launches the app (first run takes a few minutes).
Then open **Settings**, paste your Gemini API key (optional) and press **Save**.

## What it will never do
- Run commands for you (commands are only shown / copied to the clipboard).
- Bypass or automate QR, CAPTCHA, OTP, human confirmation or Google sign-in. When detected, it **pauses**, shows a
  desktop notification and a modal, and waits until you press *Resume*.
- Invent points or badges. Points change only when you record a completion with evidence (or adjust manually).
- Record the screen secretly, read cookies, or store passwords/OTPs/tokens.

## Install
1. Install Python 3.11+ (tick "Add to PATH").
2. Double-click `run.bat` (creates `.venv`, installs `requirements.txt`, launches the app).
   Manual: `python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt && python main.py`

## Gemini API setup
1. Create a key at https://aistudio.google.com/apikey.
2. In ArcadePilot -> **Settings** paste it, choose a model (default `gemini-2.0-flash`), **Save**.
   (Alternatively set env var `GEMINI_API_KEY`.)
3. A local Ollama-compatible vision model can be used by choosing provider `local` (endpoint/model in Settings).

Without a key the app still offers: screenshot preview, local verification detection (QR via OpenCV, text/title
patterns), a built-in gcloud error knowledge base, manual activity/points tracking.

## Usage
- **Settings**: set current verified points (35), target (100), theme, interval.
- **Live Screen**: pick a window or the screen -> *Refresh* (capture) or *Capture & Analyze with AI*. Optional
  auto-observe at a configurable interval (visible, stoppable). Facts and assumptions are listed separately.
- **Browser integration (optional)**: Settings -> *Launch debuggable browser*; sign in yourself in that window; tick
  *Use browser integration* on Live Screen. Only page title/URL/visible text/screenshot are read via Chrome DevTools
  Protocol; no cookies or credentials.
- **AI Copilot**: chat with lab context, Terminal Assistant (paste errors or use the last screenshot), command history
  with copy buttons.
- **Activity Explorer**: *Discover from current screen* on a public Arcade page, or add manually. Ranked short and
  high-value first; unknown points last. Nothing is submitted for you.
- **Progress Tracker**: start timing, record completion (evidence required), add milestones. The ETA is computed only
  from your own completed, timed activities.

Data lives in `%APPDATA%\ArcadePilot` (`arcadepilot.db`, `settings.json`, `arcadepilot.log`).

## Tests / packaging
- `python -m pytest tests`
- `build_exe.bat` -> `dist\ArcadePilot\ArcadePilot.exe`

Note: use the app in line with the Google Cloud Skills Boost / Arcade terms; you remain responsible for your actions.
