"""Hakku web server. Starts with no API keys and no .env file."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, classifier, letters, rules
from .version import code_version

ai.load_dotenv()
log = logging.getLogger("hakku")
STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_IMAGE_BYTES = 8 * 1024 * 1024

app = FastAPI(title="Hakku", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def key_not_set(name: str) -> JSONResponse:
    return JSONResponse({"error": "key_not_set", "key": name, "message": f"{name} is not set"}, status_code=503)


# ---------------------------------------------------------------- pages
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


VERSION = code_version()


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "version": VERSION}


@app.get("/api/config")
def config() -> dict:
    data = rules.load()
    return {"keys": ai.status(), "source": data["source"], "verify_note": data["verify_note"]}


@app.get("/api/rules")
def get_rules() -> dict:
    return rules.load()


@app.get("/api/selftest")
async def selftest() -> dict:
    """Open this in a browser to check that each configured key really works."""
    report = {}
    try:
        heard = await ai.voice_check()
        report["sarvam"] = "ok"
        report["sarvam_speech_to_text"] = f"ok (heard: {heard})"
    except ai.KeyNotSet:
        report["sarvam"] = "key not set"
    except ai.SpeechToTextFailed as exc:
        report["sarvam"] = "ok"
        report["sarvam_speech_to_text"] = f"error: {exc}"
    except Exception as exc:
        report["sarvam"] = f"error: {exc}"
    try:
        u = await ai.understand("maa oori transformer kaalipoyindi")
        report["anthropic"] = "ok" if u.get("route") == "electricity" else f"unexpected reply: {u}"
    except ai.KeyNotSet:
        report["anthropic"] = "key not set"
    except Exception as exc:
        report["anthropic"] = f"error: {exc}"
    return report


# ---------------------------------------------------------------- understanding
class TextIn(BaseModel):
    text: str


class ParseIn(BaseModel):
    text: str
    expect: str


@app.post("/api/understand")
async def understand(body: TextIn) -> dict:
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "empty text")
    local = classifier.understand(text)
    result = local
    if ai.status()["anthropic"]:
        try:
            remote = await ai.understand(classifier.redact_secrets(text))
            place = remote.get("place")
            remote["place"] = classifier.parse_place(place) if place else local["place"]
            for field in ("hours_ago", "affected", "complaint_number", "civic_type"):
                if remote.get(field) in (None, ""):
                    remote[field] = local[field]
            remote["secret_warning"] = local["secret_warning"]
            result = remote
        except Exception as exc:  # fall back to the built-in engine
            log.warning("Claude understanding failed, using built-in: %s", exc)
            local["engine_note"] = "AI model unavailable, used built-in engine"
    result["text"] = classifier.redact_secrets(text)
    return result


@app.post("/api/parse")
def parse(body: ParseIn) -> dict:
    """Parse a short answer to the question the agent just asked."""
    t, expect = body.text, body.expect
    parsers = {
        "place": classifier.parse_place,
        "since": classifier.parse_hours_ago,
        "yesno": classifier.parse_yes_no,
        "scope": classifier.parse_scope,
        "street_kind": classifier.parse_street_kind,
        "digits": lambda s: classifier.parse_digits(s, 4),
    }
    if expect == "complaint":
        digits = classifier.parse_digits(t, 4)
        value = digits if digits else (False if classifier.parse_yes_no(t) is False else None)
    elif expect in parsers:
        value = parsers[expect](t)
    else:
        raise HTTPException(400, f"unknown expect: {expect}")
    return {"expect": expect, "value": value, "ok": value is not None,
            "secret_warning": classifier.has_secret(t)}


# ---------------------------------------------------------------- rules and paperwork
class AssessIn(BaseModel):
    problem_type: str
    area: str = "rural"
    registered_at: str
    affected: Optional[str] = None
    now: Optional[str] = None


class LetterIn(BaseModel):
    kind: str = "claim"
    case: dict
    now: Optional[str] = None


@app.post("/api/assess")
def assess(body: AssessIn) -> dict:
    try:
        return rules.assess(body.problem_type, body.area, body.registered_at, body.affected, body.now)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/letter")
def letter(body: LetterIn) -> dict:
    c = body.case
    try:
        a = rules.assess(c["problem_type"], c.get("area", "rural"), c["registered_at"], c.get("affected"), body.now)
    except (KeyError, ValueError) as exc:
        raise HTTPException(400, f"incomplete case: {exc}")
    if body.kind == "cgrf":
        return letters.cgrf_complaint(c, a)
    return letters.claim_letter(c, a)


@app.post("/api/nch")
def nch(body: TextIn) -> dict:
    return letters.nch_link(classifier.redact_secrets(body.text))


class CivicIn(BaseModel):
    text: str
    civic_type: Optional[str] = None
    place: Optional[str] = None
    place_te: Optional[str] = None
    area: str = "rural"
    hours_ago: Optional[float] = None


@app.post("/api/civic")
def civic(body: CivicIn) -> dict:
    """Any other public problem: who is responsible, the complaint, and where to send it (PGRS)."""
    return letters.civic_complaint(body.civic_type, classifier.redact_secrets(body.text), body.place,
                                   body.place_te, body.area, body.hours_ago)


# ---------------------------------------------------------------- optional cloud features
@app.post("/api/transcribe")
async def transcribe(audio: UploadFile = File(...), language: str = Form("te-IN")):
    data = await audio.read()
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "audio too long; keep it under 30 seconds")
    try:
        return await ai.transcribe(data, audio.filename, audio.content_type, language)
    except ai.KeyNotSet as exc:
        return key_not_set(str(exc))
    except Exception as exc:
        log.warning("transcription failed: %s", exc)
        return JSONResponse({"error": "stt_failed", "message": str(exc)}, status_code=502)


class SpeakIn(BaseModel):
    text: str
    language: str = "te-IN"


@app.post("/api/speak")
async def speak(body: SpeakIn):
    try:
        return await ai.speak(body.text, body.language)
    except ai.KeyNotSet as exc:
        return key_not_set(str(exc))
    except Exception as exc:
        log.warning("speech failed: %s", exc)
        return JSONResponse({"error": "tts_failed", "message": str(exc)}, status_code=502)


@app.post("/api/bill")
async def bill(image: UploadFile = File(...)):
    data = await image.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "image too large")
    try:
        return await ai.read_bill(data, image.content_type or "image/jpeg")
    except ai.KeyNotSet as exc:
        return key_not_set(str(exc))
    except Exception as exc:
        log.warning("bill reading failed: %s", exc)
        return JSONResponse({"error": "bill_failed", "message": str(exc)}, status_code=502)
