from __future__ import annotations

from dataclasses import dataclass

from ai.service import AIService
from config.settings import Settings
from database.db import Database
from notifications.notifier import Notifier
from services.observer import Observer
from tracker.tracker import Tracker


@dataclass
class Context:
    settings: Settings
    db: Database
    tracker: Tracker
    ai: AIService
    notifier: Notifier
    observer: Observer
