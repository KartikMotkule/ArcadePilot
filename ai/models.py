"""Structured AI response models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class VerificationInfo(BaseModel):
    required: bool = False
    kind: Literal["none", "qr", "captcha", "otp", "human_confirmation", "google_auth"] = "none"
    evidence: str = ""


class SuggestedCommand(BaseModel):
    command: str = ""
    explanation: str = ""
    arguments: list[str] = Field(default_factory=list, description="'--flag: meaning' strings")


class ClickTarget(BaseModel):
    label: str = Field("", description="Name/text of the UI element, e.g. 'Start Lab button'")
    action: str = Field("click", description="click | type | scroll | open | read")
    where: str = Field("", description="Plain-language location, e.g. 'top-right of the page, blue button'")
    box_2d: list[int] = Field(default_factory=list,
                              description="[ymin, xmin, ymax, xmax] normalised 0-1000 over the screenshot; empty if unsure")
    reason: str = ""


class ScreenAnalysis(BaseModel):
    page_description: str = ""
    observed_facts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    current_task: str = ""
    instructions_summary: str = ""
    steps: list[str] = Field(default_factory=list)
    suggested_next_step: str = ""
    click_targets: list[ClickTarget] = Field(default_factory=list, description="Ordered UI elements the USER should act on next")
    suggested_command: SuggestedCommand = Field(default_factory=SuggestedCommand)
    errors_detected: list[str] = Field(default_factory=list)
    terminal_visible: bool = False
    potential_risks: list[str] = Field(default_factory=list)
    verification: VerificationInfo = Field(default_factory=VerificationInfo)
    progress_indicators: list[str] = Field(default_factory=list)
    confidence: float = Field(0.0, ge=0.0, le=1.0)


class DiscoveredActivity(BaseModel):
    name: str
    kind: str = "unknown"
    points: float | None = None
    points_observed: bool = False
    est_minutes: int | None = None
    difficulty: int = 3
    requirements: str = ""


class ActivityList(BaseModel):
    activities: list[DiscoveredActivity] = Field(default_factory=list)
    notes: str = ""


class ErrorExplanation(BaseModel):
    explanation: str = ""
    likely_causes: list[str] = Field(default_factory=list)
    troubleshooting: list[str] = Field(default_factory=list)
    corrected_command: SuggestedCommand = Field(default_factory=SuggestedCommand)
    confidence: float = 0.0


class CopilotAnswer(BaseModel):
    answer: str = ""
    commands: list[SuggestedCommand] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    confidence: float = 0.0
