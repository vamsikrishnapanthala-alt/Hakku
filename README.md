# హక్కు Hakku — your right, in your language

**India Runs on Voice · Theme: Public infrastructure and civic services**

Hakku's purpose is that every citizen of India knows the powers the law already gives them, and can use them without a law degree. People say their problem in their own language, starting with Telugu. Hakku tells them their right (the law, whose duty it is, the deadline) and then helps them use it. Electricity is the first worked example: there, Hakku turns a complaint into a compensation claim.

In Andhra Pradesh, the regulator (APERC) sets deadlines for fixing power faults. It also makes the power company pay compensation when a deadline is missed. Take a failed transformer in a village: it must be replaced within 48 hours, or every affected household is owed ₹100. Most of that money is only paid if the consumer claims it within 30 days, and almost nobody does: APSPDCL's automatic compensation for January–March 2026 came to about ₹2 lakh across the whole company.

With Hakku, a farmer says what happened in Telugu. The agent tells him the rule, clause by clause, and watches the deadline. When the deadline is missed, it drafts the claim. If the claim isn't paid, it drafts the escalation to the grievance forum. Any other complaint is taken too. Garbage, drains, drinking water, street lights and roads are the Gram Panchayat's duty under Section 45 of the AP Panchayat Raj Act, 1994, or the municipality's in towns. For these, Hakku names the office, writes the complaint in Telugu and English, and sends it through AP's grievance system (PGRS): call 1100, WhatsApp 9552300009, or meekosam.ap.gov.in. Problems with a company go to the National Consumer Helpline, and fraud goes to 1930.

## Run it

```bash
docker compose up --build
```

Then open **http://localhost:3000**. No keys and no `.env` file are needed.

Without Docker:

- **Windows, no typing:** double-click `start-windows.bat`. It finds Python (Anaconda or python.org), downloads the app's parts into `.deps` on the first run, and asks once for the Sarvam key. It checks the key by having Sarvam speak a Telugu word and transcribe it back, then keeps the key in `.env` and opens the app in Chrome. On each start it also refreshes `app/` and `static/` from this repo (skipped when offline). Keep its window open while you use the app.
- **Any computer with Python 3.8 or newer:** `python -m app.launch` does the same.
- **By hand:**

```bash
pip install -r requirements.txt
uvicorn app.main:app --port 3000
```

> The microphone needs a secure page: use `http://localhost:3000` (not an IP address) or deploy behind https. On a plain-http IP address, type instead.

## What works without keys, and what keys add

| Feature | Without keys | With keys |
|---|---|---|
| Speech in | Browser speech recognition in Chrome (`te-IN`), or typing | **Sarvam Saaras v4**: Telugu with English mixed in (`SARVAM_API_KEY`) |
| Voice replies | Browser Telugu voice if the device has one; text is always shown | **Sarvam Bulbul v3** Telugu voice (`SARVAM_API_KEY`) |
| Understanding | Built-in Telugu / romanised Telugu / English engine | **Claude** extracts the details (`ANTHROPIC_API_KEY`); the built-in engine is the fallback |
| Bill photo | "key not set": say or type the service number | Claude reads the service number from the photo |
| Rules, deadlines, money, letters | Always on: from the rules table, never from a model | Same |

Copy `.env.example` to `.env` and fill in the keys you have. Missing keys show **key not set**, and the app keeps working.

## Try it (60 seconds)

Open `http://localhost:3000/?demo` for one-tap example complaints and the full demo clock (+12 h, +2 days, +30 days). The plain page shows one question, a mic and, once a complaint exists, a +2 days button.

1. Tap the **⚡ ట్రాన్స్‌ఫార్మర్** example, or hold the mic and say *"maa oori transformer kaalipoyindi, rendu rojulaindi"*.
2. Answer the questions: village (*Yerpedu*), complaint number (*okati rendu moodu…*), then confirm.
3. Hakku states the rule (Schedule I, clause 1.4: 48 hours in rural areas) and starts the clock.
4. Use the **demo clock** (+12 h / +2 days / +30 days) to pass the deadline. Hakku says APSPDCL missed it and offers to draft the claim, as a printable letter in Telugu and English.
5. Try **🏍 Bike repair** (routed to the National Consumer Helpline on WhatsApp) and **🚨 Fraud call** (routed to 1930).

## The voice flow

1. One big mic button: hold to talk, or tap once to start and again to stop.
2. Speech goes to text (Sarvam, or the browser).
3. The text is routed: electricity, company (consumer), fraud, or not covered yet.
4. For electricity, Hakku fills in what's missing, one question per turn:
   - only your house or the whole street;
   - transformer or line;
   - village;
   - since when;
   - 1912 complaint number.

   Then it reads the facts back for a yes or no.
5. The rules table gives the deadline, the amount, and whether it is paid automatically or must be claimed.
6. A countdown runs. When the deadline is missed, Hakku alerts the user by voice and, on a spoken "yes", drafts the claim to APSPDCL's designated officer.
7. After the 90-day payment window, Hakku drafts the complaint to the Consumer Grievance Redressal Forum (CGRF).

## Noise, accents and mixed languages

- **Push-to-talk**, never always-on, with the browser's noise suppression, echo cancellation and gain control.
- A **level meter** shows the user they're being heard. Clips that are too short or too quiet are rejected before they're sent.
- **No forced language:** Sarvam's `codemix` mode keeps English words like *current*, *transformer* and *bill* in English. The built-in engine matches Telugu script, romanised Telugu and English: *current poyindi*, *power ledu* and *కరెంట్ లేదు* all mean no supply.
- **Two failures → picture buttons:** transformer, line, house, meter, bill, voltage.
- **Numbers are read back digit by digit.** Spoken digit words (*okati rendu moodu*, *ఒకటి రెండు*) are understood.
- **Never an OTP.** Hakku never asks for an OTP, PIN or password. If one is spoken, it warns the user and masks it before anything leaves the device.

## How it's built

```
static/           phone-first web app (vanilla JS): voice capture, the conversation, countdowns, letters
app/main.py       FastAPI server and API
app/classifier.py built-in Telugu / English understanding engine (no keys)
app/rules.py      deadline and compensation maths
app/data/rules.json  APERC Regulation 7 of 2004 (consolidated to 2025): limits, amounts, clauses
app/letters.py    claim letter, CGRF complaint, National Consumer Helpline message
app/ai.py         optional Sarvam (speech) and Anthropic (understanding, bill photo) calls
app/launch.py     one-command start: installs parts, checks the Sarvam key, opens the browser
start-windows.bat double-click starter for Windows (runs app/launch.py)
tests/            pytest suite (runs with no keys)
```

Run the tests with `pip install -r requirements-dev.txt && pytest`.

## Honest limits

- **Prototype values.** The rules were read from APERC's consolidated PDF. Check every row against the official gazette before real use. "Working hours" are counted as clock hours.
- **Drafting only.** Hakku drafts claims and opens the official channels (1912, NCH WhatsApp, 1930). It does not submit anything in the user's name.
- **Data stays on the phone.** Complaints are kept in the browser's local storage.

Built by voice with Wispr Flow for *India Runs on Voice* (Scaler × Wispr Flow), 2026.
