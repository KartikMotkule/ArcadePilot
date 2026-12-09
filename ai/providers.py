"""AI provider abstraction: Gemini (REST) and a local Ollama-compatible provider."""
from __future__ import annotations

import base64
import json
import logging
import re
import time
from abc import ABC, abstractmethod
from typing import Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

SYSTEM_PROMPT = (
    "You are ArcadePilot, an assistant helping a human complete legitimate Google Cloud Skills Boost / "
    "Arcade labs themselves. You observe, explain and guide. Rules: (1) Separate OBSERVED FACTS (visible "
    "in the input) from ASSUMPTIONS. (2) Never claim points or badges were earned unless visibly shown. "
    "(3) Commands are only suggestions for the user to review and run; never imply they run automatically. "
    "(4) If a QR code, CAPTCHA, OTP, human confirmation or Google sign-in is visible set verification.required "
    "true and never suggest bypassing it. (5) Do not request or output passwords, OTPs or tokens. "
    "(6) Do not suggest anything that violates Arcade rules (sharing answers to graded checks, faking "
    "progress, automating verification). Respond ONLY with JSON matching the schema."
)


class AIError(Exception):
    def __init__(self, msg: str, code: int = 0):
        super().__init__(msg)
        self.code = code


FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-latest"]


class AIProvider(ABC):
    name = "base"

    @abstractmethod
    def generate(self, prompt: str, schema: Type[T], image_png: bytes | None = None,
                 history: list[tuple[str, str]] | None = None) -> T: ...

    @abstractmethod
    def is_configured(self) -> bool: ...


def extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def _with_retry(fn, retries: int):
    delay = 1.5
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return fn()
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else 0
            if code in (400, 401, 402, 403, 404):
                raise AIError(f"API rejected request ({code}): {e.response.text[:300]}", code) from e
            if code == 429 and attempt >= 2:
                raise AIError(f"Rate/quota limit (429): {e.response.text[:200]}", code) from e
            last = e
        except (requests.ConnectionError, requests.Timeout) as e:
            last = e
        log.warning("AI call failed (attempt %d/%d): %s", attempt, retries, last)
        if attempt < retries:
            time.sleep(delay)
            delay *= 2
    raise AIError(f"AI request failed after {retries} attempts: {last}")


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: int = 60, retries: int = 3):
        self.api_key, self.model, self.timeout, self.retries = api_key, model, timeout, retries

    def is_configured(self) -> bool:
        return bool(self.api_key.strip())

    def generate(self, prompt, schema, image_png=None, history=None):
        if not self.is_configured():
            raise AIError("Gemini API key not configured (Settings).")
        contents = []
        for role, text in (history or [])[-10:]:
            contents.append({"role": "user" if role == "user" else "model", "parts": [{"text": text}]})
        parts: list[dict] = [{"text": f"{prompt}\n\nJSON schema:\n{json.dumps(schema.model_json_schema())}"}]
        if image_png:
            parts.append({"inline_data": {"mime_type": "image/jpeg",
                                          "data": base64.b64encode(image_png).decode()}})
        contents.append({"role": "user", "parts": parts})
        body = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        def call(model: str):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            r = requests.post(url, json=body, headers={"x-goog-api-key": self.api_key}, timeout=self.timeout)
            r.raise_for_status()
            return r.json()

        # If the chosen model is unavailable for this key (billing/quota/not found), try other Flash models.
        candidates = [self.model] + [m for m in FALLBACK_MODELS if m != self.model]
        data, last_err = None, None
        for m in candidates:
            try:
                data = _with_retry(lambda m=m: call(m), self.retries)
                if m != self.model:
                    log.warning("Model %s unavailable; used fallback %s", self.model, m)
                    self.model = m
                break
            except AIError as e:
                last_err = e
                if e.code not in (0, 402, 404, 429):
                    raise
        if data is None:
            raise AIError(f"All Gemini models failed. Last error: {last_err}. If this is a billing/quota "
                          "error, create a new key at aistudio.google.com/apikey (free tier) or enable billing.")
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return schema.model_validate(extract_json(text))
        except (KeyError, IndexError, ValueError, ValidationError) as e:
            raise AIError(f"Unusable AI response: {e}") from e


class LocalProvider(AIProvider):
    """Ollama-compatible local model (/api/chat)."""
    name = "local"

    def __init__(self, endpoint: str, model: str, timeout: int = 120, retries: int = 2):
        self.endpoint, self.model, self.timeout, self.retries = endpoint.rstrip("/"), model, timeout, retries

    def is_configured(self) -> bool:
        return bool(self.endpoint and self.model)

    def generate(self, prompt, schema, image_png=None, history=None):
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for role, text in (history or [])[-10:]:
            msgs.append({"role": "user" if role == "user" else "assistant", "content": text})
        user = {"role": "user", "content": f"{prompt}\n\nJSON schema:\n{json.dumps(schema.model_json_schema())}"}
        if image_png:
            user["images"] = [base64.b64encode(image_png).decode()]
        msgs.append(user)
        body = {"model": self.model, "messages": msgs, "stream": False, "format": "json"}

        def call():
            r = requests.post(f"{self.endpoint}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
            return r.json()

        data = _with_retry(call, self.retries)
        try:
            return schema.model_validate(extract_json(data["message"]["content"]))
        except (KeyError, ValueError, ValidationError) as e:
            raise AIError(f"Unusable local model response: {e}") from e


class OpenAICompatProvider(AIProvider):
    """Any OpenAI-compatible /chat/completions API (OpenAI, XKiro, OpenRouter, Groq, ...)."""
    name = "openai"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 60, retries: int = 3):
        self.base_url, self.api_key, self.model = base_url.rstrip("/"), api_key.strip(), model.strip()
        self.timeout, self.retries = timeout, retries

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def generate(self, prompt, schema, image_png=None, history=None):
        if not self.is_configured():
            raise AIError("OpenAI-compatible provider not configured (Settings).")
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for role, text in (history or [])[-10:]:
            msgs.append({"role": "user" if role == "user" else "assistant", "content": text})
        text = f"{prompt}\n\nReply with JSON matching this schema:\n{json.dumps(schema.model_json_schema())}"
        if image_png:
            b64 = base64.b64encode(image_png).decode()
            content = [{"type": "text", "text": text},
                       {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]
        else:
            content = text
        msgs.append({"role": "user", "content": content})
        body = {"model": self.model, "messages": msgs, "temperature": 0.2,
                "response_format": {"type": "json_object"}}

        def call():
            r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout,
                              headers={"Authorization": f"Bearer {self.api_key}"})
            if r.status_code == 400 and "response_format" in r.text:
                body.pop("response_format", None)  # some providers don't support JSON mode
                r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout,
                                  headers={"Authorization": f"Bearer {self.api_key}"})
            r.raise_for_status()
            return r.json()

        data = None
        try:
            data = _with_retry(call, self.retries)
        except AIError as e:
            if e.code not in (400, 404):
                raise
            alt = self._pick_available_model()
            if not alt or alt == self.model:
                raise AIError(f"{e} - Model '{self.model}' is not available for this key/URL. Make sure the base "
                              "URL and API key belong to the same provider, then choose a model it lists.", e.code)
            log.warning("Model %s unavailable; switching to %s", self.model, alt)
            self.model = body["model"] = alt
            data = _with_retry(call, self.retries)
        try:
            return schema.model_validate(extract_json(data["choices"][0]["message"]["content"]))
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as e:
            raise AIError(f"Unusable AI response: {e}") from e

    PREFERRED = ("gpt-4o-mini", "gpt-4.1-mini", "gpt-4o", "llama-4-scout", "llama-4-maverick", "gemini-2.5-flash",
                 "gemini-2.0-flash", "qwen", "vl", "vision")

    def _pick_available_model(self) -> str | None:
        """Ask the provider which models this key can use and choose a likely vision-capable one."""
        try:
            r = requests.get(f"{self.base_url}/models", timeout=self.timeout,
                             headers={"Authorization": f"Bearer {self.api_key}"})
            r.raise_for_status()
            ids = [m.get("id", "") for m in r.json().get("data", [])]
        except (requests.RequestException, ValueError):
            return None
        for pref in self.PREFERRED:
            for mid in ids:
                if pref in mid.lower():
                    return mid
        return None


def build_provider(settings) -> AIProvider:
    if settings.provider == "openai":
        return OpenAICompatProvider(settings.openai_base_url, settings.openai_api_key, settings.openai_model,
                                    settings.api_timeout_sec, settings.api_retries)
    if settings.provider == "local":
        return LocalProvider(settings.local_endpoint, settings.local_model, retries=settings.api_retries)
    return GeminiProvider(settings.api_key, settings.model, settings.api_timeout_sec, settings.api_retries)
