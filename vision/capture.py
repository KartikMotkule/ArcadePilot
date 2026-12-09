"""Screen capture (on demand, user-initiated) and local OpenCV analysis."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging
from dataclasses import dataclass

import cv2
import mss
import numpy as np

log = logging.getLogger(__name__)


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    rect: tuple[int, int, int, int]  # left, top, width, height


def list_windows() -> list[WindowInfo]:
    """Visible top-level windows with titles (Windows only; empty elsewhere)."""
    if not hasattr(ctypes, "windll"):
        return []
    user32 = ctypes.windll.user32
    out: list[WindowInfo] = []
    proto = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        r = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if w > 200 and h > 150 and not buf.value.startswith("ArcadePilot"):
            out.append(WindowInfo(int(hwnd), buf.value, (r.left, r.top, w, h)))
        return True

    user32.EnumWindows(proto(cb), 0)
    return out


def window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    if not hasattr(ctypes, "windll"):
        return None
    r = wt.RECT()
    if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def capture(hwnd: int | None = None, monitor: int = 1) -> np.ndarray:
    """Capture a window region (by hwnd) or a full monitor. Returns BGR image."""
    with mss.mss() as sct:
        full = sct.monitors[0]  # virtual screen (all monitors)
        if hwnd:
            rect = window_rect(hwnd)
            if not rect or rect[2] <= 0 or rect[3] <= 0:
                raise RuntimeError("Selected window is no longer available - press 'Reload windows'")
            l, t, w, h = rect
            # clip to the virtual screen (maximised windows have negative offsets)
            l2, t2 = max(l, full["left"]), max(t, full["top"])
            r2 = min(l + w, full["left"] + full["width"])
            b2 = min(t + h, full["top"] + full["height"])
            if r2 - l2 < 50 or b2 - t2 < 50:
                raise RuntimeError("Selected window is off-screen or minimised - restore it and retry")
            region = {"left": l2, "top": t2, "width": r2 - l2, "height": b2 - t2}
        else:
            mons = sct.monitors
            region = mons[monitor] if monitor < len(mons) else mons[1]
        shot = sct.grab(region)
        return cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)


def to_png(img: np.ndarray, max_width: int = 1400, max_height: int = 3000,
           max_bytes: int = 2_500_000) -> bytes:
    """Compress for upload (JPEG despite the name, kept for callers). Shrinks until under max_bytes so
    providers with ~4 MB request limits don't answer 413 Payload Too Large."""
    h, w = img.shape[:2]
    scale = min(1.0, max_width / w, max_height / h)
    quality = 80
    while True:
        cur = img if scale >= 1.0 else cv2.resize(
            img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", cur, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if not ok:
            raise RuntimeError("Image encoding failed")
        if buf.nbytes <= max_bytes or (scale < 0.15 and quality <= 40):
            return buf.tobytes()
        scale *= 0.8
        quality = max(40, quality - 5)


def detect_qr(img: np.ndarray) -> bool:
    try:
        det = cv2.QRCodeDetector()
        found, pts = det.detect(img)
        return bool(found and pts is not None)
    except cv2.error:
        log.debug("QR detection failed", exc_info=True)
        return False


def terminal_like_regions(img: np.ndarray) -> bool:
    """Heuristic: large dark, low-colour-variance area with many thin text-like edges."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (320, max(1, int(gray.shape[0] * 320 / gray.shape[1]))))
    dark = small < 60
    if dark.mean() < 0.15:
        return False
    edges = cv2.Canny(small, 80, 160)
    return bool(edges[dark].mean() > 5) if dark.any() else False


def image_changed(a: np.ndarray | None, b: np.ndarray, threshold: float = 0.02) -> bool:
    if a is None or a.shape != b.shape:
        return True
    d = cv2.absdiff(cv2.resize(a, (160, 90)), cv2.resize(b, (160, 90)))
    return float(d.mean()) / 255.0 > threshold
