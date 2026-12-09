"""Local (no-AI) detection of human-verification and authentication indicators."""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from vision import capture

PATTERNS: dict[str, list[str]] = {
    "captcha": [r"captcha", r"i'?m not a robot", r"verify you are human", r"recaptcha", r"select all images"],
    "otp": [r"verification code", r"one[- ]time (code|password)", r"\botp\b", r"enter the code", r"2-step verification"],
    "qr": [r"scan (the|this) qr", r"qr code"],
    "google_auth": [r"sign in - google accounts", r"accounts\.google\.com", r"choose an account",
                    r"verify it'?s you", r"sign in to continue", r"google accounts"],
    "human_confirmation": [r"are you (still )?there", r"confirm you are", r"prove you'?re not", r"human verification",
                           r"verify your identity", r"unusual traffic"],
}


@dataclass
class VerificationResult:
    required: bool
    kind: str = "none"
    evidence: str = ""


def detect_from_text(text: str) -> VerificationResult:
    low = (text or "").lower()
    for kind, pats in PATTERNS.items():
        for p in pats:
            m = re.search(p, low)
            if m:
                return VerificationResult(True, kind, f"Matched '{m.group(0)}'")
    return VerificationResult(False)


def detect(img: np.ndarray | None = None, texts: list[str] | None = None) -> VerificationResult:
    """texts: window title, page URL/title/body text. img: used for QR detection."""
    r = detect_from_text("\n".join(t for t in (texts or []) if t))
    if r.required:
        return r
    if img is not None and capture.detect_qr(img):
        return VerificationResult(True, "qr", "QR code pattern visible on screen")
    return VerificationResult(False)
