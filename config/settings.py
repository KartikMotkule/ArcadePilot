"""Application settings stored locally as JSON. No passwords/tokens/cookies other than the Gemini API key."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "ArcadePilot"


def data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home() / ".config") / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(data_dir() / "arcadepilot.log", encoding="utf-8"),
                  logging.StreamHandler()],
    )


@dataclass
class Settings:
    api_key: str = ""
    model: str = "gemini-2.5-flash"
    provider: str = "gemini"
    local_endpoint: str = "http://localhost:11434"
    local_model: str = "llava"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    theme: str = "dark"
    observe_interval_sec: int = 15
    api_timeout_sec: int = 60
    api_retries: int = 3
    current_points: int = 35
    target_points: int = 100
    daily_target_note: str = ""
    cdp_url: str = "http://localhost:9222"
    notifications: bool = True

    @property
    def path(self) -> Path:
        return data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        p = data_dir() / "settings.json"
        s = cls()
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                for k, v in raw.items():
                    if hasattr(s, k):
                        setattr(s, k, v)
                if s.model == "gemini-2.0-flash":  # old default, rejected for many keys
                    s.model = "gemini-2.5-flash"
            except (OSError, ValueError):
                logging.getLogger(__name__).exception("Bad settings file; using defaults")
        env = os.environ.get("GEMINI_API_KEY")
        if env and not s.api_key:
            s.api_key = env
        return s

    def save(self) -> None:
        self.path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
