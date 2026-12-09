"""Optional user-authorised browser observation via Chrome DevTools Protocol.

The user starts their own browser with --remote-debugging-port. We only read page title, URL, visible text
and a screenshot. No cookies or credentials are read or stored. Falls back to window screenshots otherwise.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


@dataclass
class PageSnapshot:
    url: str = ""
    title: str = ""
    text: str = ""
    png: bytes | None = None
    tabs: list[str] = field(default_factory=list)


def find_browser() -> str | None:
    for p in CHROME_CANDIDATES:
        if Path(p).exists():
            return p
    return shutil.which("chrome") or shutil.which("msedge")


def is_port_open(host: str, port: int) -> bool:
    import socket
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def launch_debuggable_browser(port: int, profile_dir: Path) -> str:
    """Start a browser with remote debugging in a dedicated profile. The user signs in manually there."""
    exe = find_browser()
    if not exe:
        raise RuntimeError("Chrome/Edge not found")
    profile_dir.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([exe, f"--remote-debugging-port={port}", "--remote-debugging-address=127.0.0.1",
                      f"--user-data-dir={profile_dir}", "--no-first-run", "--new-window",
                      "https://www.cloudskillsboost.google/"],
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    import time
    for _ in range(20):
        if is_port_open("127.0.0.1", port):
            return exe
        time.sleep(0.5)
    raise RuntimeError("Browser started but the debugging port did not open. Close ALL windows of that browser "
                       "(including background processes in the tray) and try again, or use Edge/Chrome that is "
                       "fully closed.")


def snapshot(cdp_url: str, want_screenshot: bool = True, full_page: bool = False,
             timeout_ms: int = 8000) -> PageSnapshot:
    """Read the active tab. Must be called from the thread that uses it (creates its own Playwright)."""
    try:
        from playwright.sync_api import Error as PWError
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError("Playwright not installed") from e
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.connect_over_cdp(cdp_url, timeout=timeout_ms)
        except PWError as e:
            raise RuntimeError(f"Cannot connect to browser at {cdp_url}. Start it via Settings > "
                               f"'Launch debuggable browser'. ({str(e)[:120]})") from e
        try:
            pages = [pg for ctx in browser.contexts for pg in ctx.pages if not pg.url.startswith("devtools:")]
            if not pages:
                raise RuntimeError("No open tabs found")
            tabs = [f"{pg.title()} - {pg.url}" for pg in pages]
            page = next((pg for pg in pages if _is_visible(pg)), pages[0])
            snap = PageSnapshot(url=page.url, title=page.title(), tabs=tabs)
            snap.text = _all_frames_text(page, timeout_ms)
            if want_screenshot:
                try:
                    snap.png = page.screenshot(timeout=timeout_ms * 2, full_page=full_page)
                except PWError:
                    log.debug("screenshot failed", exc_info=True)
            return snap
        finally:
            browser.close()  # detaches only; user's browser keeps running


def _all_frames_text(page, timeout_ms: int, limit: int = 60000) -> str:
    """Visible text of the whole tab including iframes (lab instructions are often in an iframe)."""
    parts: list[str] = []
    for i, fr in enumerate(page.frames):
        try:
            txt = fr.inner_text("body", timeout=timeout_ms).strip()
        except Exception:  # noqa: BLE001 - cross-origin/detached frames
            continue
        if txt:
            parts.append(txt if i == 0 else f"--- iframe {fr.url[:80]} ---\n{txt}")
    return "\n\n".join(parts)[:limit]


def _is_visible(page) -> bool:
    try:
        return bool(page.evaluate("document.visibilityState === 'visible'"))
    except Exception:  # noqa: BLE001
        return False
