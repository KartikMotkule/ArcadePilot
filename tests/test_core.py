import numpy as np
import pytest

from ai.providers import AIError, GeminiProvider, extract_json
from ai.models import ScreenAnalysis
from terminal import assistant as term
from vision import verification


def test_points_math(tracker):
    assert tracker.current_points() == 35
    assert tracker.remaining() == 65
    aid = tracker.add_activity("Lab A", points=2, verified=True, est_minutes=30)
    with pytest.raises(ValueError):
        tracker.complete_activity(aid, "", 2)  # evidence required
    tracker.complete_activity(aid, "badge url", 2)
    assert tracker.current_points() == 37
    tracker.complete_activity(aid, "badge url", 2)  # idempotent
    assert tracker.current_points() == 37


def test_duplicate_activity_and_ranking(tracker):
    assert tracker.add_activity("A", points=2, est_minutes=10)
    assert tracker.add_activity("a") is None
    tracker.add_activity("B", points=1, est_minutes=60)
    tracker.add_activity("C")
    names = [a["name"] for a in tracker.ranked_pending()]
    assert names == ["A", "B", "C"]


def test_estimate_uses_real_data(tracker):
    assert tracker.estimate_remaining_minutes()[0] is None
    aid = tracker.add_activity("X", points=5)
    tracker.add_time(aid, 3600)
    tracker.complete_activity(aid, "e", 5)
    mins, _ = tracker.estimate_remaining_minutes()
    assert round(mins) == round(60 * 60 / 5 * 60 / 60)  # 60 remaining pts at 12 min/pt


def test_memory(db):
    db.mem_set("k", "v")
    db.mem_set("k", "v2")
    assert db.mem_get("k") == "v2"


def test_verification_text():
    assert verification.detect_from_text("Sign in - Google Accounts").kind == "google_auth"
    assert verification.detect_from_text("Please complete the reCAPTCHA").kind == "captcha"
    assert not verification.detect_from_text("Cloud Shell - lab 1").required


def test_qr_detection():
    import cv2
    enc = cv2.QRCodeEncoder.create()
    qr = enc.encode("https://example.com")
    img = cv2.cvtColor(cv2.resize(qr, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
    canvas = np.full((600, 800, 3), 255, np.uint8)
    canvas[50:50 + img.shape[0], 50:50 + img.shape[1]] = img
    assert verification.detect(canvas).kind == "qr"


def test_terminal_diagnose():
    d = term.diagnose("ERROR: (gcloud.x) PERMISSION_DENIED: caller does not have permission")
    assert d and d[0].title == "Permission denied"
    assert term.find_error_lines("ok\nERROR: boom")


def test_extract_json():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('noise {"a": 2} tail') == {"a": 2}


def test_gemini_requires_key():
    with pytest.raises(AIError):
        GeminiProvider("", "m").generate("x", ScreenAnalysis)
