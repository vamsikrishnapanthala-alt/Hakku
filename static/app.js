'use strict';
/* Hakku client: voice in, the conversation, the deadline clock and the paperwork. */

const $ = (sel, root = document) => root.querySelector(sel);
const store = {
  get(key, fallback) {
    try { const v = localStorage.getItem(key); return v === null ? fallback : JSON.parse(v); } catch { return fallback; }
  },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ } },
};

const state = {
  keys: { sarvam: false, anthropic: false },
  rulesById: {},
  expect: 'describe',
  draft: null,
  failures: 0,
  cases: store.get('hakku.cases', []),
  offsetMs: store.get('hakku.offset', 0),
  speakerOn: store.get('hakku.speaker', true),
  pendingClaimId: null,
  serviceCaseId: null,
  letterCase: null,
  letterKind: 'claim',
  speakChain: Promise.resolve(),
  recording: false,
};
const DEMO = new URLSearchParams(location.search).has('demo'); // ?demo shows example buttons and the full demo clock
if (DEMO) document.body.classList.add('demo');
const now = () => new Date(Date.now() + state.offsetMs);
const iso = (d = now()) => d.toISOString();
const spaced = (digits) => String(digits).split('').join(' ');

// ------------------------------------------------------------------ what Hakku says
const T = {
  greet: { te: 'నమస్కారం! మీ సమస్య ఏంటి? చట్టం ప్రకారం మీ హక్కు ఏంటో చెబుతాను.', en: 'Hello! What is your problem? I will tell you your right under the law.' },
  unclear: { te: 'సరిగా వినిపించలేదు. ఫోన్ దగ్గరగా పెట్టుకుని మళ్ళీ చెప్పండి.', en: "I couldn't hear that clearly. Hold the phone closer and say it again." },
  pictures: { te: 'ఈ బొమ్మల్లో మీ సమస్య ఏదో నొక్కండి.', en: 'Tap the picture that shows your problem.' },
  unknownTopic: { te: 'మీ ఫిర్యాదు కొంచెం వివరంగా చెప్పండి: ఏం జరిగింది, ఎక్కడ?', en: 'Please tell me a little more: what happened, and where?' },
  askScope: { te: 'కరెంట్ మీ ఇంట్లో మాత్రమే పోయిందా, లేక వీధి మొత్తం పోయిందా?', en: 'Is the power off only in your house, or in the whole street?' },
  askStreetKind: { te: 'ట్రాన్స్‌ఫార్మర్ కాలిపోయిందా, లేక లైన్ తెగిపోయిందా?', en: 'Did the transformer burn out, or did a line break?' },
  askPlace: { te: 'మీ ఊరి పేరు చెప్పండి.', en: 'What is the name of your village?' },
  askSince: { te: 'ఈ సమస్య ఎప్పటి నుండి ఉంది?', en: 'Since when has this been happening?' },
  askComplaint: { te: '1912 కి ఫిర్యాదు చేశారా? చేస్తే ఫిర్యాదు నంబర్ చెప్పండి. లేకపోతే "లేదు" అనండి.', en: 'Did you complain to 1912? If yes, tell me the complaint number. If not, say "no".' },
  call1912: { te: 'సరే. 1912 కి కాల్ చేసి ఫిర్యాదు నమోదు చేయండి. గడువు ఇప్పటి నుండి లెక్కిస్తాను.', en: 'OK. Call 1912 to register the complaint. I will count the deadline from now.' },
  restart: { te: 'సరే, మళ్ళీ మొదటి నుండి చెప్పండి.', en: "OK, let's start again. Tell me what happened." },
  askService: { te: 'క్లెయిమ్ లేఖ కోసం మీ కరెంట్ సర్వీస్ నంబర్ ఒక్కో అంకె చెప్పండి (బిల్లు మీద ఉంటుంది).', en: 'For the claim letter, say your electricity service number digit by digit (it is on your bill).' },
  civic: (r) => (r.law_te
    ? { te: `మీ హక్కు: ఇది ${r.office_te} విధి. మీ ఫిర్యాదు సిద్ధంగా ఉంది. 1100 కి కాల్ చేయండి, లేదా WhatsApp లో పంపండి.`, en: `Your right: this is the duty of the ${r.office_en}. Your complaint is ready. Call 1100, or send it on WhatsApp.` }
    : { te: `ఇది ${r.office_te} పని. మీ ఫిర్యాదు సిద్ధంగా ఉంది. 1100 కి కాల్ చేయండి, లేదా WhatsApp లో పంపండి.`, en: `This is for ${r.office_en}. Your complaint is ready. Call 1100, or send it on WhatsApp.` }),
  watching: { te: 'గడువు నేను గమనిస్తాను. సరిచేస్తే "సరిచేశారు" నొక్కండి. ఇంకో ఫిర్యాదు ఉంటే చెప్పండి.', en: 'I will watch the deadline. Tap "Fixed" when it is fixed. Tell me if you have another complaint.' },
  claimReady: { te: 'మీ క్లెయిమ్ సిద్ధంగా ఉంది. ప్రింట్ చేయండి లేదా WhatsApp లో పంపండి. 30 రోజుల్లోపు పంపాలి.', en: 'Your claim is ready. Print it or share it on WhatsApp. It must be sent within 30 days.' },
  claimLater: { te: 'సరే. క్లెయిమ్ కావాలంటే "క్లెయిమ్ లేఖ" బటన్ నొక్కండి. 30 రోజుల గడువు గుర్తుంచుకోండి.', en: 'OK. When you want it, tap "Claim letter". Remember the 30-day limit.' },
  fixed: { te: 'సమస్య పరిష్కారమైంది. మంచిది!', en: 'Problem fixed. Good!' },
  consumer: { te: 'మీ హక్కు: వినియోగదారుల రక్షణ చట్టం 2019 ప్రకారం పరిష్కారం కోరే హక్కు మీకు ఉంది. కంపెనీ మీద ఫిర్యాదు జాతీయ వినియోగదారుల హెల్ప్‌లైన్ 1915 కి వెళ్తుంది. WhatsApp లో మీ ఫిర్యాదు సిద్ధంగా ఉంది.', en: 'Your right: under the Consumer Protection Act, 2019 you can seek redressal. Complaints about a company go to the National Consumer Helpline, 1915. Your complaint is ready on WhatsApp.' },
  fraud: { te: 'ఇది మోసం. వెంటనే 1930 కి కాల్ చేయండి, మీ బ్యాంక్‌కి కూడా చెప్పండి. OTP, PIN ఎవరికీ చెప్పకండి.', en: 'This is fraud. Call 1930 right now and tell your bank. Never share your OTP or PIN.' },
  secret: { te: 'నేను OTP, PIN, పాస్‌వర్డ్ ఎప్పుడూ అడగను. అవి ఎవరికీ చెప్పకండి.', en: 'I never ask for an OTP, PIN or password. Do not share them with anyone.' },
  noMic: { te: 'ఈ పేజీలో మైక్ పని చేయదు. దయచేసి టైప్ చేయండి.', en: "The microphone isn't available on this page (it needs https or localhost). Please type instead." },
  billNoKey: { te: 'బిల్లు ఫోటో చదవడానికి కీ సెట్ కాలేదు. సర్వీస్ నంబర్ చెప్పండి లేదా టైప్ చేయండి.', en: 'Bill reading needs an API key that is not set. Please say or type the service number.' },
  confirm: (d) => ({
    te: `${d.place_te || 'మీ ఊరి'}లో ${ruleName(d.problem_type, 'te')}, ${sinceText(d.hours_ago, 'te')}. అవునా?`,
    en: `${ruleName(d.problem_type, 'en')} in ${d.place || 'your village'}, ${sinceText(d.hours_ago, 'en')}. Is that right?`,
  }),
  complaintGot: (n) => ({ te: `ఫిర్యాదు నంబర్ ${spaced(n)}. నోట్ చేసుకున్నాను.`, en: `Complaint number ${spaced(n)}. Saved.` }),
  serviceGot: (n) => ({ te: `సర్వీస్ నంబర్ ${spaced(n)}. సరైనదేనా?`, en: `Service number ${spaced(n)}. Is that right?` }),
  rule: (a) => {
    const r = a.rule;
    const areaTe = a.area === 'rural' ? 'గ్రామాల్లో' : 'పట్టణాల్లో';
    const perDayTe = a.per_day ? ' రోజుకు' : '';
    const perDayEn = a.per_day ? ' per day of delay' : '';
    const te = `మీ హక్కు: నియమం ${r.clause} ప్రకారం, ${areaTe} ఈ సమస్యను ${a.limit_text.te} లోపు సరిచేయాలి. ` + (a.mode === 'automatic'
      ? `లేకపోతే ₹${a.rate}${perDayTe} మీ బిల్లులో ఆటోమేటిక్‌గా రావాలి.`
      : `లేకపోతే మీకు ₹${a.rate}${perDayTe} పరిహారం రావాలి. దానికి 30 రోజుల్లోపు క్లెయిమ్ చేయాలి. గడువు నేను గమనిస్తాను.`);
    const en = `Your right: under rule ${r.clause}, in ${a.area === 'rural' ? 'rural areas' : 'towns'} this must be fixed within ${a.limit_text.en}. ` + (a.mode === 'automatic'
      ? `If not, ₹${a.rate}${perDayEn} should come automatically in your bill.`
      : `If not, you are owed ₹${a.rate}${perDayEn}, but you must claim it within 30 days. I will watch the deadline.`);
    return { te, en };
  },
  missed: (amt) => ({ te: `APSPDCL గడువు దాటింది. మీకు ₹${amt} రావాలి. మీ క్లెయిమ్ సిద్ధం చేయమంటారా?`, en: `APSPDCL missed its deadline. You are owed ₹${amt}. Shall I prepare your claim?` }),
  missedAuto: (amt) => ({ te: `గడువు దాటింది. ₹${amt} మీ తదుపరి బిల్లులో ఆటోమేటిక్‌గా రావాలి. రాకపోతే క్లెయిమ్ సిద్ధం చేస్తాను.`, en: `The deadline passed. ₹${amt} should come automatically in your next bill. If it doesn't, I'll prepare a claim.` }),
  cgrfDue: { te: '90 రోజులు దాటినా పరిహారం రాకపోతే వినియోగదారుల ఫిర్యాదుల వేదిక (CGRF) కి వెళ్లవచ్చు. ఫిర్యాదు సిద్ధం చేశాను.', en: 'If the money has not come within 90 days, you can go to the Consumer Grievance Redressal Forum. Your complaint is drafted.' },
};

function ruleName(id, lang) {
  const r = state.rulesById[id];
  if (!r) return lang === 'te' ? 'కరెంట్ సమస్య' : 'Power problem';
  return lang === 'te' ? r.name_te : r.name_en;
}

function sinceText(hours, lang) {
  if (hours == null) return lang === 'te' ? 'సమయం తెలియదు' : 'time not known';
  if (hours < 1) return lang === 'te' ? 'ఇప్పుడే' : 'just now';
  if (hours < 24) {
    const h = Math.round(hours);
    if (lang === 'te') return h === 1 ? 'ఒక గంట నుండి' : `${h} గంటల నుండి`;
    return `for ${h} hour${h > 1 ? 's' : ''}`;
  }
  const d = Math.round(hours / 24);
  if (lang === 'te') return d === 1 ? 'నిన్నటి నుండి' : `${d} రోజుల నుండి`;
  return `for ${d} day${d > 1 ? 's' : ''}`;
}

// ------------------------------------------------------------------ server calls
async function api(path, body, isForm = false) {
  const opts = body === undefined ? {} : {
    method: 'POST',
    body: isForm ? body : JSON.stringify(body),
    headers: isForm ? {} : { 'Content-Type': 'application/json' },
  };
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!res.ok) {
    const err = new Error((data && (data.message || data.detail)) || res.statusText);
    err.status = res.status; err.data = data;
    throw err;
  }
  return data;
}

// ------------------------------------------------------------------ chat and speech output
const chat = $('#chat');

function addMsg(who, te, en) {
  const el = document.createElement('div');
  el.className = `msg ${who}`;
  const p = document.createElement('p');
  p.className = 'te'; p.textContent = te; el.append(p);
  if (en) { const s = document.createElement('p'); s.className = 'en'; s.textContent = en; el.append(s); }
  if (who === 'bot') {
    const b = document.createElement('button');
    b.className = 'replay'; b.textContent = '🔊'; b.title = 'Play again'; b.setAttribute('aria-label', 'Play again');
    b.onclick = () => speakOut({ te, en }, true);
    el.append(b);
  }
  chat.append(el);
  el.scrollIntoView({ behavior: 'smooth', block: 'end' });
}

function say(msg) { addMsg('bot', msg.te, msg.en); speakOut(msg); }
function note(text) { addMsg('note', text); }

function teluguVoice() {
  if (!('speechSynthesis' in window)) return null;
  return speechSynthesis.getVoices().find((v) => v.lang && v.lang.toLowerCase().startsWith('te')) || null;
}

function playBase64(b64, mime) {
  return new Promise((resolve) => {
    const audio = new Audio(`data:${mime};base64,${b64}`);
    audio.onended = resolve; audio.onerror = resolve;
    audio.play().catch(resolve);
  });
}

function speakBrowser(text) {
  return new Promise((resolve) => {
    const voice = teluguVoice();
    if (!voice) return resolve();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = voice; u.lang = voice.lang; u.rate = 0.95;
    u.onend = resolve; u.onerror = resolve;
    speechSynthesis.speak(u);
  });
}

function speakOut(msg, force = false) {
  if (!state.speakerOn && !force) return;
  state.speakChain = state.speakChain.then(async () => {
    if (state.keys.sarvam) {
      try { const r = await api('/api/speak', { text: msg.te, language: 'te-IN' }); return playBase64(r.audio, r.mime); } catch { /* fall back */ }
    }
    return speakBrowser(msg.te);
  });
}

// ------------------------------------------------------------------ choices (picture buttons)
const ICONS = {
  transformer: '<svg viewBox="0 0 48 48"><rect x="22" y="4" width="4" height="40" fill="#5c6670"/><rect x="10" y="14" width="28" height="16" rx="3" fill="#198754"/><path d="M24 30l-4 8h5l-2 7 7-10h-5l3-5z" fill="#f5b301"/></svg>',
  line: '<svg viewBox="0 0 48 48"><rect x="8" y="6" width="4" height="38" fill="#5c6670"/><rect x="36" y="6" width="4" height="38" fill="#5c6670"/><path d="M10 12 Q18 20 22 16 M26 22 Q32 26 38 12" stroke="#b02a37" stroke-width="2.5" fill="none"/></svg>',
  house: '<svg viewBox="0 0 48 48"><path d="M6 24L24 8l18 16v18H6z" fill="#198754"/><rect x="19" y="30" width="10" height="12" fill="#fff"/><circle cx="35" cy="14" r="5" fill="#5c6670"/></svg>',
  street: '<svg viewBox="0 0 48 48"><path d="M2 26L12 18l10 8v16H2z" fill="#198754"/><path d="M26 26l10-8 10 8v16H26z" fill="#198754"/><rect x="0" y="42" width="48" height="4" fill="#5c6670"/></svg>',
  meter: '<svg viewBox="0 0 48 48"><rect x="8" y="6" width="32" height="36" rx="4" fill="#5c6670"/><rect x="13" y="12" width="22" height="10" fill="#e3f2e8"/><text x="24" y="20" font-size="7" text-anchor="middle" fill="#0f5132">0123</text><circle cx="24" cy="32" r="5" fill="#f5b301"/></svg>',
  bill: '<svg viewBox="0 0 48 48"><path d="M10 4h22l8 8v32H10z" fill="#fff" stroke="#5c6670" stroke-width="2"/><text x="24" y="32" font-size="16" text-anchor="middle" fill="#b02a37">₹</text></svg>',
  voltage: '<svg viewBox="0 0 48 48"><circle cx="24" cy="20" r="12" fill="#f5e7a8"/><rect x="19" y="32" width="10" height="8" fill="#5c6670"/><path d="M24 12v10" stroke="#5c6670" stroke-width="2"/></svg>',
  yes: '<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20" fill="#198754"/><path d="M14 25l7 7 13-15" stroke="#fff" stroke-width="4" fill="none"/></svg>',
  no: '<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20" fill="#b02a37"/><path d="M16 16l16 16M32 16L16 32" stroke="#fff" stroke-width="4"/></svg>',
};
const CHOICES = {
  transformer_failure: { icon: 'transformer', te: 'ట్రాన్స్‌ఫార్మర్ కాలింది', en: 'Transformer burnt' },
  line_breakdown: { icon: 'line', te: 'లైన్ తెగింది', en: 'Line broken' },
  fuse_off: { icon: 'house', te: 'మా ఇంట్లో మాత్రమే', en: 'Only my house' },
  meter: { icon: 'meter', te: 'మీటర్ సమస్య', en: 'Meter problem' },
  bill: { icon: 'bill', te: 'బిల్లు తప్పు', en: 'Wrong bill' },
  voltage: { icon: 'voltage', te: 'తక్కువ వోల్టేజ్', en: 'Low voltage' },
  single: { icon: 'house', te: 'మా ఇల్లు మాత్రమే', en: 'Only my house' },
  many: { icon: 'street', te: 'వీధి మొత్తం', en: 'Whole street' },
  yes: { icon: 'yes', te: 'అవును', en: 'Yes' },
  no: { icon: 'no', te: 'కాదు', en: 'No' },
  later: { icon: 'bill', te: 'తర్వాత', en: 'Later' },
};

function showChoices(ids, onPick) {
  const box = $('#choices');
  box.innerHTML = '';
  if (!ids || !ids.length) { box.hidden = true; return; }
  ids.forEach((id) => {
    const c = CHOICES[id];
    const b = document.createElement('button');
    b.className = 'choice';
    b.innerHTML = `${ICONS[c.icon]}<b>${c.te}</b><small>${c.en}</small>`;
    b.onclick = () => { box.hidden = true; addMsg('user', c.te, c.en); onPick(id); };
    box.append(b);
  });
  box.hidden = false;
}
const hideChoices = () => { $('#choices').hidden = true; };

// ------------------------------------------------------------------ the conversation
function ask(expect, msg, choiceIds, onPick) {
  state.expect = expect;
  say(msg);
  if (choiceIds) showChoices(choiceIds, onPick); else hideChoices();
}

async function handleUtterance(raw) {
  const text = (raw || '').trim();
  if (text.length < 2) return onUnclear();
  addMsg('user', text);
  hideChoices();
  try {
    switch (state.expect) {
      case 'scope': return await answerScope(text);
      case 'street_kind': return await answerStreetKind(text);
      case 'place': return await answerPlace(text);
      case 'since': return await answerSince(text);
      case 'complaint': return await answerComplaint(text);
      case 'confirm': return await answerConfirm(text);
      case 'service': return await answerService(text);
      case 'service_confirm': return await answerServiceConfirm(text);
      case 'claim_yes': return await answerClaim(text);
      case 'civic_place': return await answerCivicPlace(text);
      default: return await describe(text);
    }
  } catch (err) {
    console.error(err);
    note(`Something went wrong: ${err.message}`);
  }
}

const words = (text) => text.trim().split(/\s+/).length;

// A long answer that is clearly a different kind of complaint (garbage, a company, fraud) starts over.
async function isOtherComplaint(text) {
  if (words(text) < 5) return false;
  const u = await api('/api/understand', { text });
  return ['civic', 'consumer', 'fraud'].includes(u.route);
}

// The person started a new complaint instead of answering the question.
function startOver(text) {
  state.draft = null; state.expect = 'describe'; state.failures = 0;
  hideChoices();
  return describe(text);
}

async function parse(text, expect) {
  const r = await api('/api/parse', { text, expect });
  if (r.secret_warning) say(T.secret);
  return r.value;
}

function onUnclear(repeat) {
  state.failures += 1;
  if (state.failures >= 2) {
    if (state.expect === 'describe') {
      say(T.pictures);
      return showChoices(['transformer_failure', 'line_breakdown', 'fuse_off', 'voltage', 'meter', 'bill'], pickProblem);
    }
    if (repeat) return ask(state.expect, repeat.msg, repeat.choices, repeat.onPick);
  }
  say(T.unclear);
}

async function describe(text) {
  state.expect = 'describe';
  const u = await api('/api/understand', { text });
  if (u.secret_warning) say(T.secret);
  if (u.route === 'fraud') { state.failures = 0; showFraudCard(); return say(T.fraud); }
  if (u.route === 'consumer') { state.failures = 0; return showConsumerCard(text); }
  if (u.route === 'civic' || u.route === 'general') { state.failures = 0; return civicFlow(text, u); }
  if (u.route !== 'electricity') {
    state.failures += 1;
    if (state.failures >= 2) { say(T.pictures); return showChoices(['transformer_failure', 'line_breakdown', 'fuse_off', 'voltage', 'meter', 'bill'], pickProblem); }
    return say(T.unknownTopic);
  }
  state.failures = 0;
  const place = u.place || null;
  state.draft = {
    problem_type: u.problem_type,
    place: place && place.name, place_te: place && place.name_te, area: (place && place.area) || 'rural',
    hours_ago: u.hours_ago, affected: u.affected, complaint_number: u.complaint_number,
  };
  if (u.complaint_number) state.draft.registered_at = startTime(u.hours_ago);
  console.info(`Understood by ${u.engine === 'claude' ? 'Claude' : 'built-in engine'}: ${ruleName(u.problem_type, 'en')}`);
  nextStep();
}

function pickProblem(id) {
  state.failures = 0;
  state.draft = Object.assign(state.draft || {}, {
    problem_type: id,
    affected: ['transformer_failure', 'line_breakdown'].includes(id) ? 'many' : 'single',
  });
  if (state.draft.area == null) state.draft.area = 'rural';
  nextStep();
}

const startTime = (hoursAgo) => iso(new Date(now().getTime() - (hoursAgo || 0) * 3600e3));

function nextStep() {
  const d = state.draft;
  if (d.problem_type === 'no_supply' || !d.problem_type) {
    if (d.affected === 'single') d.problem_type = 'fuse_off';
    else if (d.affected === 'many') return ask('street_kind', T.askStreetKind, ['transformer_failure', 'line_breakdown'], (id) => { d.problem_type = id; nextStep(); });
    else return ask('scope', T.askScope, ['single', 'many'], (id) => { d.affected = id; nextStep(); });
  }
  if (!d.place) return ask('place', T.askPlace);
  if (d.hours_ago == null) return ask('since', T.askSince);
  if (!d.complaint_number && !d.complaint_asked) {
    d.complaint_asked = true;
    return ask('complaint', T.askComplaint, ['no'], () => answerComplaint('ledu'));
  }
  if (!d.confirmed) {
    return ask('confirm', T.confirm(d), ['yes', 'no'], (id) => answerConfirm(id === 'yes' ? 'avunu' : 'kaadu'));
  }
  return createCase();
}

async function answerScope(text) {
  if (await isOtherComplaint(text)) return startOver(text);
  const v = await parse(text, 'scope');
  if (!v && words(text) >= 4) return startOver(text);
  if (!v) return onUnclear({ msg: T.askScope, choices: ['single', 'many'], onPick: (id) => { state.draft.affected = id; nextStep(); } });
  state.failures = 0; state.draft.affected = v; nextStep();
}

async function answerStreetKind(text) {
  if (await isOtherComplaint(text)) return startOver(text);
  const v = await parse(text, 'street_kind');
  if (!v && words(text) >= 4) return startOver(text);
  if (!v) return onUnclear({ msg: T.askStreetKind, choices: ['transformer_failure', 'line_breakdown'], onPick: (id) => { state.draft.problem_type = id; nextStep(); } });
  state.failures = 0; state.draft.problem_type = v; nextStep();
}

// Any village name is fine: known towns get their town/rural status, others count as villages.
function placeFrom(v, text) {
  if (v) return { place: v.name, place_te: v.name_te, area: v.area || 'rural' };
  const name = text.replace(/^(maa|ma|mana|naa)\s+(ooru|oori|uru|vooru|gramam)\s*/i, '').replace(/^(మా|మన)\s*(ఊరు|ఊరి|గ్రామం)\s*/, '').replace(/[.,!?]+$/, '').trim() || text.trim();
  return { place: name, place_te: name, area: 'rural' };
}

async function answerPlace(text) {
  if (await isOtherComplaint(text)) return startOver(text);
  const v = await parse(text, 'place');
  if (!v && words(text) >= 5) return startOver(text);
  state.failures = 0;
  Object.assign(state.draft, placeFrom(v, text));
  nextStep();
}

async function answerSince(text) {
  if (await isOtherComplaint(text)) return startOver(text);
  const v = await parse(text, 'since');
  if (v == null) {
    if (state.failures >= 1) { state.draft.hours_ago = 0; note('Time not understood; the clock starts now.'); return nextStep(); }
    return onUnclear({ msg: T.askSince });
  }
  state.failures = 0; state.draft.hours_ago = v; nextStep();
}

async function answerComplaint(text) {
  const d = state.draft;
  const v = await parse(text, 'complaint');
  if (!v && v !== false && words(text) >= 5) return startOver(text);
  if (!v) {
    // No number yet (or not understood twice): never block. Count the deadline from now.
    if (v !== false && state.failures < 1) { state.failures += 1; return ask('complaint', T.askComplaint, ['no'], () => answerComplaint('ledu')); }
    state.failures = 0;
    d.complaint_asked = true;
    d.registered_at = iso();
    showCallCard();
    say(T.call1912);
    return nextStep();
  }
  state.failures = 0;
  d.complaint_number = v;
  d.registered_at = startTime(d.hours_ago); // complained earlier: the clock started when it was reported
  say(T.complaintGot(v));
  nextStep();
}

async function answerConfirm(text) {
  if (await isOtherComplaint(text)) return startOver(text);
  const v = await parse(text, 'yesno');
  if (v == null && words(text) >= 4) return startOver(text);
  if (v === true) { state.draft.confirmed = true; return nextStep(); }
  if (v === false) { state.draft = null; state.expect = 'describe'; return say(T.restart); }
  onUnclear({ msg: T.confirm(state.draft), choices: ['yes', 'no'], onPick: (id) => answerConfirm(id === 'yes' ? 'avunu' : 'kaadu') });
}

async function createCase() {
  const d = state.draft;
  const a = await api('/api/assess', {
    problem_type: d.problem_type, area: d.area || 'rural',
    registered_at: d.registered_at || iso(), affected: d.affected, now: iso(),
  });
  const c = {
    id: `c${Date.now()}`, created_at: iso(), problem_type: d.problem_type,
    place: d.place, place_te: d.place_te, area: a.area, affected: d.affected,
    complaint_number: d.complaint_number, registered_at: a.registered_at, deadline: a.deadline,
    claim_by: a.claim_by, pay_by: a.pay_by, mode: a.mode, rate: a.rate, per_day: a.per_day,
    clause: a.rule.clause, limit_en: a.limit_text.en, status: 'open', service_number: null, alerted: false,
  };
  state.cases.unshift(c);
  saveCases();
  state.draft = null;
  $('#cards').innerHTML = '';
  say(T.rule(a));
  say(T.watching);
  state.expect = 'describe';
  renderCases();
}

// A claim letter needs the service number: ask for it once, then write the letter.
function claimFor(c) {
  if (c.service_number) return makeLetter(c, 'claim');
  state.serviceCaseId = c.id;
  state.claimAfterService = c.id;
  ask('service', T.askService, ['later'], () => { state.expect = 'describe'; state.claimAfterService = null; makeLetter(c, 'claim'); });
}

async function answerService(text) {
  const v = await parse(text, 'digits');
  if (!v && words(text) >= 4) return startOver(text); // a new complaint, not a number
  if (!v) return onUnclear({ msg: T.askService });
  state.failures = 0;
  state.pendingService = v;
  ask('service_confirm', T.serviceGot(v), ['yes', 'no'], (id) => answerServiceConfirm(id === 'yes' ? 'avunu' : 'kaadu'));
}

async function answerServiceConfirm(text) {
  const v = await parse(text, 'yesno');
  if (v === false) return ask('service', T.askService);
  if (v !== true) return onUnclear({ msg: T.serviceGot(state.pendingService), choices: ['yes', 'no'], onPick: (id) => answerServiceConfirm(id === 'yes' ? 'avunu' : 'kaadu') });
  const c = caseById(state.serviceCaseId);
  if (c) { c.service_number = state.pendingService; saveCases(); renderCases(); }
  state.expect = 'describe';
  if (c && state.claimAfterService === c.id) { state.claimAfterService = null; return makeLetter(c, 'claim'); }
  note('Service number saved.');
}

async function answerClaim(text) {
  const v = await parse(text, 'yesno');
  const c = caseById(state.pendingClaimId);
  state.expect = 'describe';
  if (v === true && c) return claimFor(c);
  if (v === false) return say(T.claimLater);
  state.expect = 'claim_yes';
  onUnclear({ msg: T.missed(c ? c.amount_due : ''), choices: ['yes', 'no'], onPick: (id) => answerClaim(id === 'yes' ? 'avunu' : 'kaadu') });
}

// ------------------------------------------------------------------ route cards
function card(cls, html) {
  const el = document.createElement('div');
  el.className = `card ${cls}`;
  el.innerHTML = html;
  $('#cards').prepend(el);
  el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  return el;
}

async function showConsumerCard(text) {
  const r = await api('/api/nch', { text });
  card('consumer', `
    <h3>⚖ మీ హక్కు <small>Your right</small></h3>
    <p class="law">వినియోగదారుల రక్షణ చట్టం, 2019: పరిష్కారం కోరే హక్కు.<br><span class="meta">Consumer Protection Act, 2019: the right to seek redressal.</span></p>
    <h3>జాతీయ వినియోగదారుల హెల్ప్‌లైన్ <small>National Consumer Helpline · 1915</small></h3>
    <p>కంపెనీ, షాప్, సర్వీస్ సెంటర్ మీద ఫిర్యాదు ఇక్కడికి వెళ్తుంది. <span class="meta">Complaints about a company, shop or service centre go here first.</span></p>
    <div class="actions">
      <a class="primary" href="${r.url}" target="_blank" rel="noopener">WhatsApp లో పంపండి · Send on WhatsApp</a>
      <a href="tel:1915">📞 1915</a>
    </div>
    <p class="meta">పరిష్కారం రాకపోతే: జిల్లా వినియోగదారుల కమిషన్ (<a href="https://e-jagriti.gov.in" target="_blank" rel="noopener">e-Jagriti</a>), ₹5 లక్షల వరకు ఫీజు లేదు. · If unresolved: District Consumer Commission on e-Jagriti, no fee for claims up to ₹5 lakh.</p>`);
  say(T.consumer);
}

function showFraudCard() {
  card('fraud', `
    <h3>🚨 వెంటనే 1930 కి కాల్ చేయండి <small>Call 1930 now</small></h3>
    <p>సైబర్ మోసం జరిగిన వెంటనే చెబితే డబ్బు ఆపే అవకాశం ఉంటుంది. <span class="meta">Reporting fast gives the best chance of stopping the money.</span></p>
    <div class="actions">
      <a class="danger" href="tel:1930">📞 1930</a>
      <a href="https://cybercrime.gov.in" target="_blank" rel="noopener">cybercrime.gov.in</a>
    </div>
    <p class="meta">మీ బ్యాంక్‌కి కాల్ చేసి కార్డ్/UPI బ్లాక్ చేయించండి. · Call your bank to block the card or UPI.</p>`);
}

// Any other public problem: who is responsible, the complaint written out, and where to send it.
async function civicFlow(text, u) {
  const place = u.place || null;
  state.draft = {
    kind: 'civic', civic_type: u.civic_type, text, hours_ago: u.hours_ago,
    place: place && place.name, place_te: place && place.name_te, area: (place && place.area) || 'rural',
  };
  if (!state.draft.place) return ask('civic_place', T.askPlace);
  return showCivicCard();
}

async function answerCivicPlace(text) {
  const v = await parse(text, 'place');
  if (!v && words(text) >= 5) return startOver(text);
  Object.assign(state.draft, placeFrom(v, text));
  return showCivicCard();
}

async function showCivicCard() {
  const d = state.draft;
  state.draft = null; state.expect = 'describe';
  const r = await api('/api/civic', { text: d.text, civic_type: d.civic_type, place: d.place, place_te: d.place_te, area: d.area, hours_ago: d.hours_ago });
  const el = card('civic', `
    ${r.law_te ? `<h3>⚖ మీ హక్కు <small>Your right</small></h3><p class="law">${r.law_te}<br><span class="meta">${r.law_en}</span></p>` : ''}
    <p>బాధ్యత: <b>${r.office_te}</b> <span class="meta">· Responsible: ${r.office_en}</span></p>
    <h3>📝 మీ ఫిర్యాదు <small>Your complaint, ready to send</small></h3>
    <pre></pre>
    <div class="actions">
      <a class="primary" href="${r.whatsapp}" target="_blank" rel="noopener">WhatsApp లో పంపండి · Send on WhatsApp</a>
      <a href="tel:${r.call}">📞 ${r.call}</a>
      <a href="${r.web}" target="_blank" rel="noopener">meekosam.ap.gov.in</a>
      <button data-copy>Copy</button>
    </div>
    <p class="meta">ప్రభుత్వ ఫిర్యాదుల వ్యవస్థ (PGRS): 1100 కి కాల్, WhatsApp, వెబ్‌సైట్, లేదా మీ గ్రామ/వార్డు సచివాలయం. · AP's grievance system (PGRS): call 1100, WhatsApp, the website, or your village/ward secretariat.</p>`);
  el.querySelector('pre').textContent = `${r.te}\n\n${r.en}`;
  el.querySelector('[data-copy]').onclick = () => navigator.clipboard && navigator.clipboard.writeText(`${r.te}\n\n${r.en}`);
  say(T.civic(r));
}

function showCallCard() {
  card('', `
    <h3>📞 1912 <small>APSPDCL complaint line</small></h3>
    <p>ఫిర్యాదు నంబర్ తీసుకోండి — గడువు అక్కడి నుండే మొదలవుతుంది. <span class="meta">Get the complaint number: the deadline starts from it.</span></p>
    <div class="actions"><a class="primary" href="tel:1912">📞 Call 1912</a></div>`);
}

// ------------------------------------------------------------------ complaints, clock and paperwork
const caseById = (id) => state.cases.find((c) => c.id === id);
function saveCases() { store.set('hakku.cases', state.cases); }

function fmt(isoStr) {
  return new Date(isoStr).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
}

function countdown(c) {
  const ms = new Date(c.deadline) - now();
  const abs = Math.abs(ms);
  const d = Math.floor(abs / 864e5), h = Math.floor((abs % 864e5) / 36e5), m = Math.floor((abs % 36e5) / 6e4);
  const span = `${d ? `${d}d ` : ''}${h}h ${m}m`;
  return ms > 0 ? { text: `⏳ ${span} left · మిగిలింది`, late: false } : { text: `⚠ ${span} past deadline · గడువు దాటింది`, late: true };
}

const STATUS = {
  open: ['open', 'గడువు నడుస్తోంది · Clock running'],
  missed: ['missed', 'గడువు దాటింది · Deadline missed'],
  claimed: ['claimed', 'క్లెయిమ్ చేశారు · Claimed'],
  fixed: ['fixed', 'పరిష్కారమైంది · Fixed'],
};

function renderCases() {
  const box = $('#cases');
  box.innerHTML = '';
  $('#cases-panel').hidden = !state.cases.length;
  state.cases.forEach((c) => {
    const [cls, label] = STATUS[c.status] || STATUS.open;
    const cd = countdown(c);
    const payDue = c.status === 'claimed' && now() > new Date(c.pay_by);
    const el = document.createElement('div');
    el.className = 'card';
    el.innerHTML = `
      <div class="case-head"><h3>${ruleName(c.problem_type, 'te')} <small>${ruleName(c.problem_type, 'en')}</small></h3><span class="pill ${cls}">${label}</span></div>
      <p class="meta">📍 ${c.place_te || c.place || '—'} · ₹${c.rate}${c.per_day ? '/day' : ''} · Rule ${c.clause}${c.complaint_number ? ` · 1912 #${c.complaint_number}` : ''}</p>
      ${c.status === 'fixed' ? '' : `<p class="countdown ${cd.late ? 'late' : ''}" data-cd="${c.id}">${cd.text}</p>`}
      <div class="actions">
        ${c.status === 'open' ? '<button data-act="fixed">✓ సరిచేశారు · Fixed</button>' : ''}
        ${['missed', 'claimed'].includes(c.status) ? '<button data-act="claim" class="primary">📄 క్లెయిమ్ లేఖ · Claim letter</button>' : ''}
        ${payDue ? '<button data-act="cgrf" class="primary">⚖ CGRF</button>' : ''}
        <button data-act="delete" class="ghost" title="Delete" aria-label="Delete">🗑</button>
      </div>`;
    el.querySelectorAll('[data-act]').forEach((b) => { b.onclick = () => caseAction(c.id, b.dataset.act); });
    box.append(el);
  });
}

async function caseAction(id, act) {
  const c = caseById(id);
  if (!c) return;
  if (act === 'fixed') { c.status = 'fixed'; say(T.fixed); }
  if (act === 'claim') return claimFor(c);
  if (act === 'cgrf') { say(T.cgrfDue); return makeLetter(c, 'cgrf'); }
  if (act === 'bill') { state.serviceCaseId = id; $('#bill-input').click(); return; }
  if (act === 'delete') { state.cases = state.cases.filter((x) => x.id !== id); }
  saveCases(); renderCases();
}

async function makeLetter(c, kind, show = true) {
  state.letterCase = c; state.letterKind = kind;
  const r = await api('/api/letter', {
    kind, now: iso(),
    case: Object.assign({}, c, { name: store.get('hakku.name', ''), phone: store.get('hakku.phone', ''), claimed_on: c.claimed_on ? fmt(c.claimed_on) : '' }),
  });
  $('#letter-title').textContent = kind === 'cgrf' ? 'CGRF ఫిర్యాదు · CGRF complaint' : 'క్లెయిమ్ లేఖ · Claim letter';
  $('#letter-en').textContent = r.en;
  $('#letter-te').textContent = r.te;
  $('#l-whatsapp').href = `https://wa.me/?text=${encodeURIComponent(`${r.te}\n\n${r.en}`)}`;
  const dlg = $('#letter');
  if (show && !dlg.open) dlg.showModal();
  if (kind === 'claim' && c.status !== 'claimed') {
    c.status = 'claimed'; c.claimed_on = iso(); saveCases(); renderCases(); say(T.claimReady);
  }
}

async function tick() {
  document.querySelectorAll('[data-cd]').forEach((el) => {
    const c = caseById(el.dataset.cd);
    if (!c) return;
    const cd = countdown(c);
    el.textContent = cd.text;
    el.classList.toggle('late', cd.late);
  });
  if (state.ticking) return;
  state.ticking = true;
  try { await checkDeadlines(); } catch (err) { console.warn(err); } finally { state.ticking = false; }
}

async function checkDeadlines() {
  // Only interrupt when Hakku isn't in the middle of asking something.
  const calm = state.expect === 'describe' && !$('#letter').open;
  for (const c of state.cases) {
    if (c.status !== 'open' || now() <= new Date(c.deadline)) continue;
    c.status = 'missed';
    const a = await api('/api/assess', { problem_type: c.problem_type, area: c.area, registered_at: c.registered_at, affected: c.affected, now: iso() });
    c.amount_due = a.amount_due;
    saveCases(); renderCases();
  }
  const due = calm && state.cases.find((c) => c.status === 'missed' && !c.alerted);
  if (!due) return;
  due.alerted = true; saveCases();
  if (due.mode === 'automatic') return say(T.missedAuto(due.amount_due));
  state.pendingClaimId = due.id;
  ask('claim_yes', T.missed(due.amount_due), ['yes', 'no'], (id) => answerClaim(id === 'yes' ? 'avunu' : 'kaadu'));
}

function setOffset(hours) {
  state.offsetMs = hours === 0 ? 0 : state.offsetMs + hours * 3600e3;
  store.set('hakku.offset', state.offsetMs);
  $('#clock-label').textContent = `⏱ +${Math.round(state.offsetMs / 3600e3)} h`;
  if (hours === 0) state.cases.forEach((c) => { if (c.status === 'missed' && !c.claimed_on) { c.status = 'open'; c.alerted = false; } });
  saveCases(); renderCases(); tick();
}

// ------------------------------------------------------------------ voice input
const mic = $('#mic');
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let recorder = null, chunks = [], meterStop = null, peak = 0, recStart = 0, recognition = null, autoStop = null;
let sttFailures = 0; // two Sarvam failures in a row: listen with the browser instead

function voiceMode() {
  if (!window.isSecureContext) return 'none';
  if (state.keys.sarvam && sttFailures < 2 && navigator.mediaDevices && window.MediaRecorder) return 'sarvam';
  if (SR) return 'browser';
  return 'none';
}

function setMic(mode) {
  mic.classList.toggle('recording', mode === 'recording');
  mic.classList.toggle('busy', mode === 'busy');
  $('#mic-label').innerHTML = mode === 'recording' ? 'వింటున్నాను…<br><small>Listening — release to send</small>'
    : mode === 'busy' ? 'అర్థం చేసుకుంటున్నాను…<br><small>Working…</small>'
      : 'నొక్కి మాట్లాడండి<br><small>Tap to speak</small>';
}

async function startListening() {
  const mode = voiceMode();
  if (mode === 'none') { say(T.noMic); showTyping(); return; }
  if ('speechSynthesis' in window) speechSynthesis.cancel();
  state.recording = true; setMic('recording');
  if (mode === 'browser') return startBrowserRecognition();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { noiseSuppression: true, echoCancellation: true, autoGainControl: true } });
    const type = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t));
    recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    chunks = []; peak = 0; recStart = Date.now();
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => { stream.getTracks().forEach((t) => t.stop()); sendRecording(recorder.mimeType); };
    meterStop = startMeter(stream);
    recorder.start();
    autoStop = setTimeout(stopListening, 25000); // the speech API takes up to 30 s
  } catch (err) {
    state.recording = false; setMic('idle');
    say(T.noMic); console.warn(err);
  }
}

function stopListening() {
  clearTimeout(autoStop);
  if (!state.recording) return;
  state.recording = false;
  if (recognition) { recognition.stop(); return; }
  if (recorder && recorder.state !== 'inactive') recorder.stop();
  if (meterStop) meterStop();
}

function startMeter(stream) {
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 512;
  ctx.createMediaStreamSource(stream).connect(analyser);
  const buf = new Float32Array(analyser.fftSize);
  let raf;
  const loop = () => {
    analyser.getFloatTimeDomainData(buf);
    const rms = Math.sqrt(buf.reduce((s, x) => s + x * x, 0) / buf.length);
    peak = Math.max(peak, rms);
    $('#level').style.width = `${Math.min(100, rms * 400)}%`;
    raf = requestAnimationFrame(loop);
  };
  loop();
  return () => { cancelAnimationFrame(raf); $('#level').style.width = '0'; ctx.close(); };
}

async function sendRecording(mime) {
  const seconds = (Date.now() - recStart) / 1000;
  if (seconds < 0.7 || peak < 0.015) { setMic('idle'); return onUnclear(); } // too short or too quiet
  setMic('busy');
  const recorded = new Blob(chunks, { type: mime || 'audio/webm' });
  let audio = recorded, name = mime && mime.includes('mp4') ? 'speech.m4a' : 'speech.webm';
  try { audio = await toWav16k(recorded); name = 'speech.wav'; } catch (err) { console.warn('WAV conversion failed; sending the recording as it is', err); }
  const form = new FormData();
  form.append('audio', audio, name);
  form.append('language', $('#lang').value);
  try {
    const r = await api('/api/transcribe', form, true);
    setMic('idle');
    sttFailures = 0;
    if (!r.transcript) return onUnclear();
    await handleUtterance(r.transcript);
  } catch (err) {
    setMic('idle');
    if (err.status === 503) { state.keys.sarvam = false; renderStatus(); note('SARVAM_API_KEY not set: switched to browser speech.'); return; }
    sttFailures += 1;
    note(`Speech service error: ${err.message}`);
    if (sttFailures >= 2 && SR) note('Sarvam speech-to-text failed twice: listening with Chrome\'s own speech recognition now. Replies still use the Sarvam voice.');
  }
}

// Speech APIs accept WAV everywhere: decode the browser's recording (WebM/Opus or MP4)
// and turn it into 16 kHz mono 16-bit WAV, the rate Sarvam works best at.
async function toWav16k(blob) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const ctx = new Ctx();
  try {
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    const rate = 16000;
    const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * rate)), rate);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const rendered = await offline.startRendering();
    return encodeWav(rendered.getChannelData(0), rate);
  } finally {
    ctx.close();
  }
}

function encodeWav(samples, rate) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at, str) => { for (let i = 0; i < str.length; i++) view.setUint8(at + i, str.charCodeAt(i)); };
  text(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); text(8, 'WAVE');
  text(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, 'data'); view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const x = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
  }
  return new Blob([view.buffer], { type: 'audio/wav' });
}

function startBrowserRecognition() {
  recognition = new SR();
  const lang = $('#lang').value;
  recognition.lang = lang === 'unknown' ? 'te-IN' : lang;
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  let got = false;
  recognition.onresult = (e) => {
    const alt = e.results[0][0];
    got = true;
    // Chrome reports 0 when it has no score; only a real low score counts as unclear.
    if (alt.confidence > 0 && alt.confidence < 0.35) return onUnclear();
    handleUtterance(alt.transcript);
  };
  recognition.onerror = (e) => { if (e.error !== 'aborted') { got = true; onUnclear(); } };
  recognition.onend = () => { state.recording = false; recognition = null; setMic('idle'); if (!got) onUnclear(); };
  recognition.start();
}

// Hold to talk; a quick tap switches to tap-to-start, tap-to-stop.
let pressAt = 0, tapMode = false;
mic.addEventListener('pointerdown', (e) => {
  e.preventDefault();
  if (state.recording) { tapMode = false; stopListening(); return; }
  pressAt = Date.now(); tapMode = false;
  startListening();
});
mic.addEventListener('pointerup', () => {
  if (!state.recording) return;
  if (Date.now() - pressAt < 350) { tapMode = true; return; }
  stopListening();
});
mic.addEventListener('pointerleave', () => { if (state.recording && !tapMode && Date.now() - pressAt > 350) stopListening(); });
mic.addEventListener('contextmenu', (e) => e.preventDefault());

// ------------------------------------------------------------------ bill photo
$('#bill-input').addEventListener('change', async (e) => {
  const file = e.target.files[0];
  e.target.value = '';
  if (!file) return;
  addMsg('user', '📷 బిల్లు ఫోటో', 'Bill photo');
  const form = new FormData();
  form.append('image', file);
  try {
    const r = await api('/api/bill', form, true);
    if (!r.service_number) { ask('service', T.askService); return; }
    state.pendingService = r.service_number;
    ask('service_confirm', T.serviceGot(r.service_number), ['yes', 'no'], (id) => answerServiceConfirm(id === 'yes' ? 'avunu' : 'kaadu'));
  } catch (err) {
    if (err.status === 503) { say(T.billNoKey); state.expect = 'service'; } else note(`Bill reading failed: ${err.message}`);
  }
});

// ------------------------------------------------------------------ start-up
function renderStatus() {
  // Missing keys are shown in the footer: the app works without them.
  const missing = [];
  if (!state.keys.sarvam) missing.push(`Sarvam key not set: ${voiceMode() === 'browser' ? 'browser voice' : 'type instead'}`);
  if (!state.keys.anthropic) missing.push('Claude key not set: built-in engine');
  $('#keys-status').textContent = missing.length ? ` · ${missing.join(' · ')}` : '';
  $('#speaker').textContent = state.speakerOn ? '🔊' : '🔇';
}

function showTyping() { $('#typeform').hidden = false; $('#typed').focus(); }

function newComplaint() {
  state.expect = 'describe'; state.draft = null; state.failures = 0; state.pendingClaimId = null; state.claimAfterService = null;
  hideChoices();
  $('#chat').innerHTML = '';
  $('#cards').innerHTML = '';
  say(T.greet);
}

async function init() {
  try {
    const [cfg, rules] = await Promise.all([api('/api/config'), api('/api/rules')]);
    state.keys = cfg.keys;
    rules.rules.forEach((r) => { state.rulesById[r.id] = r; });
  } catch (err) { note(`Could not reach the server: ${err.message}`); }
  renderStatus();
  renderCases();
  $('#clock-label').textContent = `⏱ +${Math.round(state.offsetMs / 3600e3)} h`;
  addMsg('bot', T.greet.te, T.greet.en);
  if (voiceMode() === 'none') showTyping();
  if (voiceMode() === 'none') note(window.isSecureContext ? 'No speech support in this browser: type instead.' : 'Microphone needs https or localhost: type instead.');
  if ('speechSynthesis' in window) speechSynthesis.onvoiceschanged = () => {};
  setInterval(tick, 1000);
}

$('#typeform').addEventListener('submit', (e) => {
  e.preventDefault();
  const input = $('#typed');
  const text = input.value;
  input.value = '';
  handleUtterance(text);
});
$('#demo-chips').addEventListener('click', (e) => {
  const b = e.target.closest('[data-demo]');
  if (!b) return;
  state.expect = 'describe'; state.draft = null; state.failures = 0;
  handleUtterance(b.dataset.demo);
});
document.querySelectorAll('[data-ff]').forEach((b) => { b.onclick = () => setOffset(Number(b.dataset.ff)); });
$('#kbd').onclick = () => { const f = $('#typeform'); f.hidden = !f.hidden; if (!f.hidden) $('#typed').focus(); };
$('#new-complaint').onclick = newComplaint;
$('#speaker').onclick = () => {
  state.speakerOn = !state.speakerOn; store.set('hakku.speaker', state.speakerOn);
  if (!state.speakerOn && 'speechSynthesis' in window) speechSynthesis.cancel();
  renderStatus();
};
$('#l-name').value = store.get('hakku.name', '');
$('#l-phone').value = store.get('hakku.phone', '');
['l-name', 'l-phone'].forEach((id) => {
  $(`#${id}`).addEventListener('change', () => {
    store.set(id === 'l-name' ? 'hakku.name' : 'hakku.phone', $(`#${id}`).value);
    if (state.letterCase && $('#letter').open) makeLetter(state.letterCase, state.letterKind, false);
  });
});
$('#l-print').onclick = () => window.print();
$('#l-copy').onclick = () => navigator.clipboard && navigator.clipboard.writeText(`${$('#letter-te').textContent}\n\n${$('#letter-en').textContent}`);

init();
