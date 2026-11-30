"""Optional cloud services. Every function here has a no-key fallback elsewhere:
- Sarvam (speech in and out)  -> browser speech, or typing
- Anthropic (understanding)   -> the built-in classifier
- Anthropic (bill photo)      -> the user types or speaks the service number
"""
from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path

import httpx

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class KeyNotSet(Exception):
    """Raised when a feature needs an API key that has not been configured."""


def _check(res: httpx.Response, service: str) -> None:
    """Raise on an HTTP error, keeping the provider's own explanation in the message."""
    if res.status_code < 400:
        return
    detail = ""
    try:
        body = res.json()
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            detail = err.get("message") or err.get("code") or ""
        elif err:
            detail = err
        elif isinstance(body, dict):
            detail = body.get("message") or body.get("detail") or ""
    except ValueError:
        detail = res.text[:200]
    message = f"{service} answered {res.status_code}" + (f": {detail}" if detail else "")
    raise httpx.HTTPStatusError(message, request=res.request, response=res)


AUDIO_TYPES = {".wav": "audio/wav", ".webm": "audio/webm", ".ogg": "audio/ogg",
               ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".mp3": "audio/mpeg"}


def audio_type(filename: str, content_type: str) -> str:
    """A plain MIME type: browsers send 'audio/webm;codecs=opus', which speech APIs may refuse."""
    suffix = Path(filename or "").suffix.lower()
    if suffix in AUDIO_TYPES:
        return AUDIO_TYPES[suffix]
    return (content_type or "").split(";")[0].strip().lower() or "application/octet-stream"


def load_dotenv(path: str = ".env") -> None:
    """Read KEY=VALUE lines from .env if it exists. The app runs fine without it."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _key(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or value.startswith("your-"):
        raise KeyNotSet(name)
    return value


def status() -> dict:
    def has(name: str) -> bool:
        try:
            _key(name)
            return True
        except KeyNotSet:
            return False
    return {"sarvam": has("SARVAM_API_KEY"), "anthropic": has("ANTHROPIC_API_KEY")}


# ---------------------------------------------------------------- Sarvam
async def transcribe(audio: bytes, filename: str, content_type: str, language: str = "te-IN") -> dict:
    key = _key("SARVAM_API_KEY")
    data = {
        "model": os.getenv("SARVAM_STT_MODEL", "saaras:v4"),
        "mode": os.getenv("SARVAM_STT_MODE", "codemix"),
        "language_code": language or "unknown",
    }
    name = filename or "speech.wav"
    files = {"file": (name, audio, audio_type(name, content_type))}
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        res = await client.post(SARVAM_STT_URL, headers={"api-subscription-key": key}, data=data, files=files)
    _check(res, "Sarvam speech-to-text")
    body = res.json()
    return {
        "transcript": (body.get("transcript") or "").strip(),
        "language_code": body.get("language_code"),
        "language_probability": body.get("language_probability"),
        "provider": "sarvam",
    }


async def speak(text: str, language: str = "te-IN") -> dict:
    key = _key("SARVAM_API_KEY")
    payload = {
        "text": text[:2500],
        "language_code": language,
        "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": os.getenv("SARVAM_TTS_SPEAKER", "ishita"),
        "pace": 0.95,
    }
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        res = await client.post(SARVAM_TTS_URL, headers={"api-subscription-key": key}, json=payload)
    _check(res, "Sarvam text-to-speech")
    audios = res.json().get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam returned no audio")
    return {"audio": audios[0], "mime": "audio/wav", "provider": "sarvam"}


class SpeechToTextFailed(Exception):
    """Text-to-speech worked with the key, but speech-to-text did not."""


async def voice_check() -> str:
    """Sarvam end to end: speak one Telugu word, then transcribe that audio back.
    Returns what speech-to-text heard; raises if either step fails."""
    spoken = await speak("నమస్కారం", "te-IN")
    try:
        heard = await transcribe(base64.b64decode(spoken["audio"]), "check.wav", "audio/wav", "te-IN")
    except Exception as exc:
        raise SpeechToTextFailed(str(exc)) from exc
    return heard["transcript"]


# ---------------------------------------------------------------- Anthropic
UNDERSTAND_PROMPT = """You turn a spoken complaint from a rural Andhra Pradesh resident into JSON.
The text may mix Telugu script, romanised Telugu and English. Return ONLY a JSON object with:
"route": "electricity" | "consumer" | "fraud" | "civic" | "general" | "unknown"
  electricity = a power problem with APSPDCL (not street lights); consumer = a problem with a private company, shop or service centre;
  fraud = money lost to a scam call, link, UPI or OTP trick; civic = a village or town problem such as garbage,
  drains, drinking water, street lights, roads or stray animals; general = any other complaint about a public service;
  unknown = not a complaint, or too unclear.
"civic_type": for civic only, one of "garbage", "drainage", "water", "streetlight", "road", "animals"; otherwise null.
"problem_type": for electricity only, one of "fuse_off", "line_breakdown", "transformer_failure",
  "scheduled_outage", "voltage", "meter", "bill", "no_supply" (no power but cause unclear); otherwise null.
"place": the village or town named, in English letters, or null.
"hours_ago": how many hours ago the problem started, as a number, or null.
"affected": "single" if only their house, "many" if the street or village, or null.
"complaint_number": a 1912 complaint number if spoken, digits only, or null.
Never invent details that were not said."""


async def _claude(messages: list, system: str, max_tokens: int = 400) -> str:
    key = _key("ANTHROPIC_API_KEY")
    payload = {
        "model": os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"),
        "max_tokens": max_tokens,
        "system": system,
        "messages": messages,
    }
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        res = await client.post(ANTHROPIC_URL, headers=headers, json=payload)
    _check(res, "Anthropic")
    return "".join(b.get("text", "") for b in res.json().get("content", []))


def _json_from(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("no JSON in model reply")
    return json.loads(match.group(0))


async def understand(text: str) -> dict:
    reply = await _claude([{"role": "user", "content": text}], UNDERSTAND_PROMPT)
    data = _json_from(reply)
    allowed = {"electricity", "consumer", "fraud", "unknown"}
    if data.get("route") not in allowed:
        data["route"] = "unknown"
    data["engine"] = "claude"
    return data


BILL_PROMPT = """This is a photo of an Indian electricity bill. Return ONLY JSON:
{"service_number": digits of the service / USC number or null, "consumer_name": string or null,
 "village": string or null}. Do not guess digits you cannot read."""


async def read_bill(image: bytes, media_type: str) -> dict:
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                       "data": base64.b64encode(image).decode()}},
        {"type": "text", "text": "Read this bill."},
    ]
    reply = await _claude([{"role": "user", "content": content}], BILL_PROMPT, 200)
    data = _json_from(reply)
    sn = re.sub(r"\D", "", str(data.get("service_number") or ""))
    data["service_number"] = sn or None
    return data
