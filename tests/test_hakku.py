"""Checks for the built-in engine, the rules maths and the API, with no API keys."""
import os

os.environ.pop("SARVAM_API_KEY", None)
os.environ.pop("ANTHROPIC_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import classifier, rules  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_transformer_in_telugu_script():
    u = classifier.understand("మా ఊరి ట్రాన్స్‌ఫార్మర్ కాలిపోయింది, రెండు రోజులైంది")
    assert u["route"] == "electricity"
    assert u["problem_type"] == "transformer_failure"
    assert u["hours_ago"] == 48
    assert u["affected"] == "many"


def test_transformer_romanised_with_village():
    u = classifier.understand("Yerpedu lo maa oori transformer kaalipoyindi, rendu rojulaindi")
    assert u["problem_type"] == "transformer_failure"
    assert u["place"]["name"] == "Yerpedu" and u["place"]["area"] == "rural"


def test_no_power_needs_a_follow_up_question():
    assert classifier.understand("Current poyindi")["problem_type"] == "no_supply"
    assert classifier.parse_scope("maa intlo maatrame") == "single"
    assert classifier.parse_scope("veedhi antha") == "many"


def test_company_complaint_goes_to_consumer_helpline():
    u = classifier.understand("KTM service centre lo bike repair ki 50,000 kattanu, problem fix kaaledu")
    assert u["route"] == "consumer"


def test_fraud_is_caught_and_otp_flagged():
    text = "Evaro call chesi KYC ani OTP adigaru, account nundi 20,000 rupees debit ayyayi"
    u = classifier.understand(text)
    assert u["route"] == "fraud"
    assert u["secret_warning"] is True
    assert "482913" not in classifier.redact_secrets("I gave OTP 482913")


def test_off_topic_is_unknown():
    assert classifier.understand("the weather is nice today")["route"] == "unknown"


def test_spoken_digits_and_yes_no():
    assert classifier.parse_digits("okati rendu moodu naalugu aidu") == "12345"
    assert classifier.parse_digits("ఒకటి రెండు మూడు నాలుగు") == "1234"
    assert classifier.parse_yes_no("avunu") is True
    assert classifier.parse_yes_no("కాదు") is False


def test_durations():
    assert classifier.parse_hours_ago("ninna nunchi") == 24
    assert classifier.parse_hours_ago("since 5 hours") == 5
    assert classifier.parse_hours_ago("మూడు రోజులు") == 72


def test_transformer_deadline_and_amount():
    a = rules.assess("transformer_failure", "rural", "2026-11-28T10:00:00+05:30", "many", "2026-11-30T15:00:00+05:30")
    assert a["missed"] is True
    assert a["amount_due"] == 100  # ₹100 for each affected consumer
    assert a["mode"] == "claim"
    assert rules.parse_time(a["deadline"]) == rules.parse_time("2026-11-30T10:00:00+05:30")


def test_per_day_compensation_for_meter():
    a = rules.assess("meter", "rural", "2026-10-01T10:00:00+05:30", "single", "2026-11-03T10:00:00+05:30")
    assert a["per_day"] is True
    assert a["amount_due"] == 300  # 3 days late at ₹100 a day


def test_fuse_off_is_automatic_in_towns_within_4_hours():
    a = rules.assess("fuse_off", "town", "2026-11-30T09:00:00+05:30", "single", "2026-11-30T12:00:00+05:30")
    assert a["missed"] is False and a["mode"] == "automatic" and a["hours_left"] == 1


def test_app_starts_without_keys():
    assert client.get("/").status_code == 200
    cfg = client.get("/api/config").json()
    assert cfg["keys"] == {"sarvam": False, "anthropic": False}


def test_key_features_say_key_not_set():
    r = client.post("/api/speak", json={"text": "నమస్కారం"})
    assert r.status_code == 503 and r.json()["error"] == "key_not_set"


def test_claim_letter_quotes_the_clause():
    case = {"problem_type": "transformer_failure", "area": "rural", "affected": "many",
            "registered_at": "2026-11-28T10:00:00+05:30", "service_number": "123456789",
            "complaint_number": "456789", "place": "Yerpedu", "name": "Test User"}
    r = client.post("/api/letter", json={"case": case, "now": "2026-11-30T15:00:00+05:30"}).json()
    assert "Schedule I, 1.4" in r["en"] and "₹100" in r["en"] and "123456789" in r["en"]
    assert "పరిహారం" in r["te"]


def test_nch_link_is_prefilled():
    r = client.post("/api/nch", json={"text": "bike repair not done"}).json()
    assert r["url"].startswith("https://wa.me/918800001915?text=")


def test_audio_type_is_plain_for_speech_api():
    from app import ai

    assert ai.audio_type("speech.wav", "audio/wav") == "audio/wav"
    assert ai.audio_type("speech.webm", "audio/webm;codecs=opus") == "audio/webm"
    assert ai.audio_type("blob", "audio/webm;codecs=opus") == "audio/webm"
    assert ai.audio_type("", "") == "application/octet-stream"


def test_provider_error_message_is_kept():
    import httpx
    import pytest
    from app import ai

    req = httpx.Request("POST", ai.SARVAM_STT_URL)
    res = httpx.Response(400, json={"error": {"message": "Invalid file type", "code": "invalid_request_error"}}, request=req)
    with pytest.raises(httpx.HTTPStatusError) as caught:
        ai._check(res, "Sarvam speech-to-text")
    assert str(caught.value) == "Sarvam speech-to-text answered 400: Invalid file type"
    assert caught.value.response.status_code == 400


def test_any_public_problem_gets_routed():
    from app import classifier

    assert classifier.understand("మా వీధిలో చెత్త తీయడం లేదు")["civic_type"] == "garbage"
    assert classifier.understand("street lights not working for a week")["route"] == "civic"   # not APSPDCL
    assert classifier.understand("maa ooru lo current ledu")["route"] == "electricity"
    assert classifier.understand("ration card ki apply chesanu, inka raaledu")["route"] == "general"
    assert classifier.understand("pension raavadam ledu, rendu nelalu")["route"] == "general"
    assert classifier.understand("hello")["route"] == "unknown"


def test_civic_complaint_names_the_office_and_where_to_send():
    from app import letters

    village = letters.civic_complaint("garbage", "chetta theeyadam ledu", "Yerpedu", "ఏర్పేడు", "rural", 72)
    assert "Gram Panchayat" in village["office_en"] and "Section 45" in village["law_en"]
    assert "for 3 days" in village["en"] and "ఏర్పేడు" in village["te"]
    assert village["call"] == "1100" and village["whatsapp"].startswith("https://wa.me/919552300009?text=")
    town = letters.civic_complaint("drainage", "drains overflowing", "Tirupati", "తిరుపతి", "town")
    assert "Municipality" in town["office_en"] and "Section 45" not in town["law_en"]
    other = letters.civic_complaint(None, "pension raavadam ledu", None, None)
    assert other["kind"] == "general" and other["law_en"] == ""
