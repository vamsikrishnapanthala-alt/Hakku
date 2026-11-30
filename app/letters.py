"""Drafts the paperwork: the compensation claim, the CGRF complaint and the
National Consumer Helpline message. Each draft quotes the clause it relies on."""
from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from . import rules

NCH_WHATSAPP = "918800001915"


def _fmt(iso: str) -> str:
    return rules.parse_time(iso).astimezone(rules.IST).strftime("%d %b %Y, %I:%M %p")


def _blank(value: str | None, label: str) -> str:
    return value.strip() if value and value.strip() else f"[{label}]"


def claim_letter(case: dict, a: dict) -> dict:
    """Claim under clause 4 and Schedule II of APERC Regulation 7 of 2004."""
    r = a["rule"]
    name = _blank(case.get("name"), "Your name")
    service = _blank(case.get("service_number"), "Service number from your bill")
    complaint = _blank(case.get("complaint_number"), "1912 complaint number")
    place = _blank(case.get("place"), "Village")
    phone = _blank(case.get("phone"), "Phone")
    amount = a["amount_due"] or a["rate"]
    today = datetime.now(rules.IST).strftime("%d %b %Y")
    area_en = "rural areas" if a["area"] == "rural" else "towns and cities"
    area_te = "గ్రామీణ ప్రాంతాల్లో" if a["area"] == "rural" else "పట్టణాల్లో"
    per_day_en = f" (₹{a['rate']} for each day of delay)" if a["per_day"] else ""

    en = f"""To
The Designated Officer (Standards of Performance)
Andhra Pradesh Southern Power Distribution Company Ltd (APSPDCL)
Corporate Office, Tirupati

Date: {today}

Subject: Claim for compensation under APERC Regulation No. 7 of 2004 – {r['name_en']} – Service No. {service}

Sir/Madam,

I am a consumer of APSPDCL, Service Connection No. {service}, at {place}. On {_fmt(a['registered_at'])} I registered a complaint about {r['name_en'].lower()} (complaint no. {complaint}).

Under {r['clause']} of the Regulation, this must be set right within {a['limit_text']['en']} in {area_en}. The deadline was {_fmt(a['deadline'])}, and it was not met.

Under clause 4 and {r['schedule_ii']} of Schedule II, I am entitled to compensation of ₹{amount}{per_day_en}. Please adjust this amount in my electricity bill within 90 days of the violation, as the Regulation requires. This claim is made within 30 days of the violation.

Yours faithfully,
{name}
Phone: {phone}
"""
    te = f"""విషయం: APERC నియంత్రణ నం. 7/2004 ప్రకారం పరిహారం కోసం దరఖాస్తు

సర్వీస్ నంబర్: {service}, ఊరు: {place}.
{_fmt(a['registered_at'])} న {r['name_te']} గురించి ఫిర్యాదు చేశాను (ఫిర్యాదు నం. {complaint}).
నియమం {r['clause']} ప్రకారం {area_te} {a['limit_text']['te']} లోపు సరిచేయాలి. గడువు {_fmt(a['deadline'])} తో ముగిసింది, కానీ సరిచేయలేదు.
కాబట్టి Schedule II, {r['schedule_ii']} ప్రకారం ₹{amount} పరిహారాన్ని నా కరెంట్ బిల్లులో సర్దుబాటు చేయాలని కోరుతున్నాను.

{name}
"""
    return {"en": en, "te": te, "amount": amount}


def cgrf_complaint(case: dict, a: dict) -> dict:
    """Escalation when the bill shows no adjustment after the 90-day window."""
    r = a["rule"]
    service = _blank(case.get("service_number"), "Service number")
    name = _blank(case.get("name"), "Your name")
    claimed_on = _blank(case.get("claimed_on"), "Date you sent the claim")
    en = f"""To
The Chairperson
Consumer Grievance Redressal Forum (CGRF), APSPDCL

Subject: Compensation not paid – {r['name_en']} – Service No. {service}

I claimed compensation of ₹{a['amount_due'] or a['rate']} on {claimed_on} under {r['clause']} and {r['schedule_ii']} of Schedule II of APERC Regulation No. 7 of 2004. The Regulation requires payment by bill adjustment within 90 days of the violation (by {_fmt(a['pay_by'])}). It has not been paid.

I request the Forum to direct APSPDCL to pay the compensation. Copies of my complaint number, claim and bills are attached.

{name}
"""
    te = f"""విషయం: పరిహారం చెల్లించలేదు – సర్వీస్ నంబర్ {service}
APERC నియంత్రణ 7/2004 ప్రకారం 90 రోజుల్లోపు బిల్లులో సర్దుబాటు చేయాలి ({_fmt(a['pay_by'])} లోపు). చేయలేదు. పరిహారం చెల్లించేలా ఆదేశించమని వేదికను కోరుతున్నాను.
{name}
"""
    return {"en": en, "te": te}


def nch_link(text: str) -> dict:
    """WhatsApp link to the National Consumer Helpline with the complaint typed in."""
    body = (
        "Consumer complaint (drafted with Hakku)\n"
        f"What happened: {text.strip()}\n"
        "Company / shop name: \nInvoice or order number: \nAmount paid: \n"
        "What I want: repair, replacement or refund"
    )
    return {"url": f"https://wa.me/{NCH_WHATSAPP}?text={quote(body)}", "message": body, "phone": "1915"}


# ---------------------------------------------------------------- any other public problem
PGRS_CALL = "1100"                                   # Meekosam / PGRS toll-free call centre
PGRS_WEB = "https://meekosam.ap.gov.in"              # Public Grievance Redressal System
PGRS_WHATSAPP = "919552300009"                       # AP government's WhatsApp Governance number

CIVIC_KINDS = {
    "garbage": ("చెత్త తీయడం లేదు, వీధులు శుభ్రంగా లేవు", "garbage is not cleared and the streets are not cleaned"),
    "drainage": ("కాలువలు / మురుగు నీరు సమస్య", "the drains are blocked or overflowing"),
    "water": ("మంచినీటి సరఫరా సమస్య", "drinking water is not being supplied properly"),
    "streetlight": ("వీధి దీపాలు వెలగడం లేదు", "the street lights are not working"),
    "road": ("రోడ్డు పాడైంది / గుంతలు", "the road is damaged, with potholes"),
    "animals": ("వీధి కుక్కలు / జంతువుల సమస్య", "stray dogs or animals are a danger"),
}
# Section 45 of the AP Panchayat Raj Act, 1994 makes these the Gram Panchayat's duty.
PANCHAYAT_DUTIES = {"garbage", "drainage", "water", "streetlight", "road"}


def _since(hours_ago: float | None) -> tuple:
    if not hours_ago:
        return "", ""
    if hours_ago >= 24:
        days = round(hours_ago / 24)
        return f" ({days} రోజులుగా)", f" for {days} day{'s' if days != 1 else ''}"
    hours = round(hours_ago)
    return f" ({hours} గంటలుగా)", f" for {hours} hour{'s' if hours != 1 else ''}"


def civic_complaint(kind: str | None, text: str, place: str | None, place_te: str | None,
                    area: str = "rural", hours_ago: float | None = None) -> dict:
    """A ready-to-send complaint for any public problem, and where it goes.

    Civic problems (garbage, drains, water, street lights, roads) belong to the Gram Panchayat in
    villages and the municipality in towns. Everything goes to AP's grievance system (PGRS)."""
    town = area == "town"
    if kind in CIVIC_KINDS:
        office_te = "మున్సిపాలిటీ (వార్డు సచివాలయం)" if town else "గ్రామ పంచాయతీ (పంచాయతీ కార్యదర్శి / గ్రామ సచివాలయం)"
        office_en = "Municipality (Ward Secretariat)" if town else "Gram Panchayat (Panchayat Secretary / Village Secretariat)"
        problem_te, problem_en = CIVIC_KINDS[kind]
    else:
        office_te, office_en = "సంబంధిత ప్రభుత్వ శాఖ", "the department concerned"
        problem_te, problem_en = "ప్రభుత్వ సేవ అందడం లేదు", "a public service problem"
    if kind in PANCHAYAT_DUTIES and not town:
        law_te = "ఆంధ్రప్రదేశ్ పంచాయతీ రాజ్ చట్టం 1994, సెక్షన్ 45 ప్రకారం ఇది గ్రామ పంచాయతీ విధి."
        law_en = "Under Section 45 of the AP Panchayat Raj Act, 1994, this is a duty of the Gram Panchayat."
    elif kind in PANCHAYAT_DUTIES:
        law_te = "పట్టణాల్లో పారిశుద్ధ్యం, నీరు, కాలువలు, వీధి దీపాలు, రోడ్లు మున్సిపాలిటీ బాధ్యత."
        law_en = "In towns, sanitation, water, drains, street lights and roads are the municipality's responsibility."
    else:
        law_te = law_en = ""

    since_te, since_en = _since(hours_ago)
    where_te = place_te or place or "మా ఊరు"
    where_en = place or "our village"
    words = text.strip()
    te = (f"విషయం: {problem_te} — {where_te}\n\n"
          f"అయ్యా/అమ్మా,\n{where_te}లో {problem_te}{since_te}. "
          f"{law_te + ' ' if law_te else ''}దయచేసి వెంటనే చర్య తీసుకోగలరు.\n\n"
          f"నా మాటల్లో: \"{words}\"")
    en = (f"Subject: Complaint: {problem_en}, {where_en}\n\n"
          f"Sir/Madam,\nIn {where_en}, {problem_en}{since_en}. "
          f"{law_en + ' ' if law_en else ''}Please take action at the earliest.\n\n"
          f"In my words: \"{words}\"")
    return {
        "kind": kind or "general",
        "office_te": office_te, "office_en": office_en,
        "law_te": law_te, "law_en": law_en,
        "te": te, "en": en,
        "call": PGRS_CALL, "web": PGRS_WEB,
        "whatsapp": f"https://wa.me/{PGRS_WHATSAPP}?text={quote(te + chr(10) + chr(10) + en)}",
    }
