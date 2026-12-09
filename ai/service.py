"""High-level AI tasks built on a provider, with local-memory context."""
from __future__ import annotations

import logging

from ai.models import ActivityList, CopilotAnswer, ErrorExplanation, ScreenAnalysis
from ai.providers import AIProvider
from database.db import Database

log = logging.getLogger(__name__)


class AIService:
    def __init__(self, provider: AIProvider, db: Database):
        self.provider = provider
        self.db = db
        self.history: list[tuple[str, str]] = []

    def set_provider(self, provider: AIProvider) -> None:
        self.provider = provider

    @property
    def available(self) -> bool:
        return self.provider.is_configured()

    def memory_context(self) -> str:
        act = self.db.mem_get("current_activity", "unknown")
        step = self.db.mem_get("current_step", "unknown")
        errs = [e["message"] for e in self.db.recent_events("error", 5)]
        cmds = [c["command"] for c in self.db.command_history(8)]
        ms = [f"{m['activity']}: {m['description']}" for m in self.db.milestones()[-8:]]
        return (f"[Local session memory]\nCurrent activity: {act}\nCurrent lab step: {step}\n"
                f"Previously observed errors: {errs}\nCommands already suggested: {cmds}\n"
                f"User-confirmed milestones: {ms}")

    def analyze_screen(self, png: bytes | None, extra_text: str = "") -> ScreenAnalysis:
        prompt = (
            f"{self.memory_context()}\n\nAnalyze this screenshot of a Google Cloud / Arcade lab session. "
            "Identify current page, lab instructions, terminal/Cloud Shell, errors, progress indicators and any "
            "human verification (QR, CAPTCHA, OTP, human confirmation, Google sign-in). List only what is "
            "visible in observed_facts; anything inferred goes in assumptions. Provide a suggested next step "
            "and, if useful, one gcloud command with argument explanations. Also fill click_targets: the ordered "
            "UI elements the user should click/type into next (max 5), each with a plain-language location and "
            "box_2d [ymin,xmin,ymax,xmax] normalised 0-1000 relative to the screenshot (empty if unsure). "
            "The user performs every click; never claim you will click for them."
            + (f"\nAdditional page text from the browser:\n{extra_text[:20000]}" if extra_text else ""))
        res = self.provider.generate(prompt, ScreenAnalysis, png, self.history)
        if res.current_task:
            self.db.mem_set("current_task", res.current_task)
        if res.suggested_next_step:
            self.db.mem_set("current_step", res.suggested_next_step)
        for e in res.errors_detected:
            self.db.log_event("error", e)
        sc = res.suggested_command
        if sc.command:
            self.db.add_command(sc.command, sc.explanation, self.db.mem_get("current_activity"))
        return res

    def ask(self, question: str, png: bytes | None = None) -> CopilotAnswer:
        prompt = f"{self.memory_context()}\n\nUser question: {question}\nAnswer concisely. Offer gcloud commands " \
                 "only for the user to review and run themselves."
        ans = self.provider.generate(prompt, CopilotAnswer, png, self.history)
        self.history += [("user", question), ("model", ans.answer)]
        self.history = self.history[-20:]
        for c in ans.commands:
            if c.command:
                self.db.add_command(c.command, c.explanation, self.db.mem_get("current_activity"))
        return ans

    def explain_error(self, error_text: str, png: bytes | None = None) -> ErrorExplanation:
        prompt = (f"{self.memory_context()}\n\nExplain this error from a Google Cloud lab terminal, give likely "
                  f"causes, troubleshooting steps and a corrected command (for user review).\n\n{error_text}")
        res = self.provider.generate(prompt, ErrorExplanation, png, self.history)
        if res.corrected_command.command:
            self.db.add_command(res.corrected_command.command, res.corrected_command.explanation,
                                self.db.mem_get("current_activity"))
        return res

    def discover_activities(self, png: bytes | None, page_text: str = "") -> ActivityList:
        prompt = ("Extract publicly visible Google Cloud Arcade quests/games/labs from this content. For each give "
                  "name, kind, requirements, and points ONLY if a point value or badge value is explicitly "
                  "visible (set points_observed true), otherwise leave points null. Estimate difficulty 1-5 and "
                  "est_minutes only if shown (e.g. lab duration).\n" + page_text[:8000])
        return self.provider.generate(prompt, ActivityList, png, None)
