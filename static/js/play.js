/* Ecranul de joc: hartă, dosar cu probe, lacăte rezolvate pe rând și deblocarea camerei. */
"use strict";

const participantId = $("#stage").dataset.participant;
const base = "/api/play/" + participantId;
const STEP_NAME = { mcq: "Decizie", true_false: "Verificare rapidă", free_text: "Mesajul de deblocare" };

let state = null;
let clockStart = 0;
let holdFeedback = null;   // întrebarea al cărei feedback e încă pe ecran
let overlayDismissed = false;
let hintOpen = false;
let openClue = null;       // indexul probei din fereastră

const draftKey = (questionId) => `ce-draft-${participantId}-${questionId}`;
const seenKey = `ce-clues-${participantId}`;
const seen = new Set((() => { try { return JSON.parse(store.get(seenKey)) || []; } catch { return []; } })());
const clueKey = (index) => `${state.room_index}.${index}`;
const isCrisis = () => state.mission.category === "corporate";

const roomComplete = () => state.room.questions.every((q) => q.submission);
const roomScore = () => state.room.questions.reduce((sum, q) => sum + (q.submission?.score || 0), 0);
const roomMax = () => state.room.questions.reduce((sum, q) => sum + q.points, 0);
const advanceLabel = () => (state.room_index + 1 === state.room_count ? "Vezi dosarul final" : "Avansează la camera următoare");

/* ---------- antet ---------- */
function renderHeader() {
  document.body.dataset.theme = state.mission.category;
  $("#badge").className = "badge " + (isCrisis() ? "badge-incident" : "badge-dossier");
  $("#badge").innerHTML = isCrisis() ? '<span class="pulse-dot"></span>INCIDENT ACTIV' : `${icon("folder")}Dosar deschis`;
  $("#who").textContent = state.display_name;
  $("#score").textContent = `${formatScore(state.score)} / ${formatScore(state.max_score)} p`;
  $("#map").innerHTML = Array.from({ length: state.room_count }, (_, i) => {
    const kind = i < state.room_index || state.completed ? "done" : i === state.room_index ? "current" : "locked";
    const [glyph, label] = { done: ["check", "rezolvată"], current: ["key", "în lucru"], locked: ["lock", "încuiată"] }[kind];
    return `<li class="node is-${kind}" ${kind === "current" ? 'aria-current="step"' : ""}>
      <span class="node-dot">${icon(glyph)}</span><span>Camera ${i + 1}<span class="sr-only">, ${label}</span></span></li>`;
  }).join("");
  tick();
}

function tick() {
  if (!state) return;
  const left = state.mission.estimated_minutes * 60 - Math.floor((Date.now() - clockStart) / 1000);
  const abs = Math.abs(left);
  const text = `${Math.floor(abs / 60)}:${String(abs % 60).padStart(2, "0")}`;
  // Orientativ: după expirare numără peste timp, dar nu blochează nimic.
  $("#timer").textContent = left >= 0 ? text : "+" + text;
  $("#timer").className = "tag" + (left < 0 ? " tag-warn" : "");
}

/* ---------- camera ---------- */
function briefHTML() {
  return `<section class="brief">
    <p class="brief-tab">Camera ${state.room_index + 1} din ${state.room_count}</p>
    <h1 class="stage-title">${esc(state.room.title)}</h1>
    <p class="story">${esc(state.room.story)}</p></section>`;
}

function probesHTML() {
  if (!state.room.clues.length) return "";
  return `<section aria-labelledby="probes-title"><h2 class="section-title" id="probes-title">Probe din dosar</h2>
    <div class="probes">${state.room.clues.map((clue, i) => {
      const read = seen.has(clueKey(i));
      return `<button type="button" class="probe ${read ? "is-seen" : ""}" data-probe="${i}">${icon(clue.kind)}
        <b>${esc(clue.title)}</b><span class="probe-state">${read ? "Examinată" : "De examinat"}</span></button>`;
    }).join("")}</div></section>`;
}

function hintHTML() {
  if (!state.room.hint) return "";
  return `<details class="hint" ${hintOpen ? "open" : ""}><summary>${icon("bulb")}Cere un indiciu</summary><p>${esc(state.room.hint)}</p></details>`;
}

function answerForm(question, isLast) {
  if (question.q_type !== "free_text") {
    return `<form data-question="${question.id}" class="grid gap-2">
      ${question.options.map((o) => `<label class="choice"><input type="radio" name="answer" value="${esc(o.id)}" required><span>${esc(o.text)}</span></label>`).join("")}
      <button class="btn btn-lg btn-primary mt-1">Verifică și deblochează</button></form>`;
  }
  const title = question.console_title || (isCrisis() ? "Terminal de raportare" : "Consolă de mesaje");
  return `<form data-question="${question.id}" class="console">
    <div class="console-head">${icon(isCrisis() ? "terminal" : "email")}<b>${esc(title)}</b></div>
    <label class="sr-only" for="a-${question.id}">Răspunsul tău</label>
    <textarea id="a-${question.id}" name="answer" maxlength="4000" required placeholder="Scrie mesajul aici…">${esc(store.get(draftKey(question.id)) || "")}</textarea>
    <div class="console-foot"><span class="wc" data-count aria-live="polite"></span><span>O singură trimitere</span></div>
    <div class="console-send"><button class="btn btn-lg btn-primary">${isLast ? "Trimite și deblochează camera" : "Trimite și deblochează lacătul"}</button></div></form>`;
}

function lockHead(question, index, { glyph, stateText, points }) {
  const last = index === state.room.questions.length - 1 && index > 0;
  return `<span class="lock-icon">${icon(glyph)}</span>
    <span class="grid"><h2>${last ? "Lacătul final" : "Lacătul " + (index + 1)}: ${STEP_NAME[question.q_type]}</h2><span class="lock-state">${stateText}</span></span>
    <span class="lock-points">${points}</span>`;
}

function lockHTML(question, index, currentId) {
  const sub = question.submission;
  const isLast = index === state.room.questions.length - 1;
  const worth = plural(question.points, "punct", "puncte");
  if (!sub && question.id !== currentId) {
    return `<li class="lock is-locked" id="q-${question.id}"><div class="lock-head">
      ${lockHead(question, index, { glyph: "lock", stateText: "Blocat", points: worth })}</div></li>`;
  }
  if (!sub) {
    return `<li class="lock is-active" id="q-${question.id}">
      <div class="lock-head">${lockHead(question, index, { glyph: "bolt", stateText: "Activ", points: worth })}</div>
      <div class="lock-body"><p class="prompt">${esc(question.prompt)}</p>${answerForm(question, isLast)}</div></li>`;
  }
  const partial = sub.score < sub.max_score ? "is-partial" : "";
  const head = lockHead(question, index, { glyph: "unlock", stateText: "Deblocat", points: `${formatScore(sub.score)} / ${formatScore(sub.max_score)} p` });
  const body = `<p class="prompt">${esc(question.prompt)}</p>${feedbackHTML(sub)}`;
  if (question.id !== currentId) {
    return `<li class="lock is-open ${partial}" id="q-${question.id}"><details><summary class="lock-head">${head}</summary>
      <div class="lock-body">${body}</div></details></li>`;
  }
  const next = !roomComplete() ? "Treci la lacătul următor" : isCrisis() ? "Încheie etapa" : "Deschide ușa";
  return `<li class="lock is-open just-unlocked ${partial}" id="q-${question.id}"><div class="lock-head">${head}</div>
    <div class="lock-body">${body}<p class="points-won" role="status">+${formatScore(sub.score)} din ${plural(sub.max_score, "punct", "puncte")}</p>
    <button class="btn btn-lg btn-primary" data-continue>${next}</button></div></li>`;
}

function render() {
  renderHeader();
  $("#paused").hidden = state.status !== "paused";
  if (state.completed || state.status === "completed") { location.href = "/raport/" + participantId; return; }

  const questions = state.room.questions;
  const currentId = holdFeedback ?? questions.find((q) => !q.submission)?.id;
  let html = briefHTML() + probesHTML() + hintHTML()
    + `<ol class="locks" aria-label="Lacătele camerei">${questions.map((q, i) => lockHTML(q, i, currentId)).join("")}</ol>`;
  if (currentId === undefined) {
    html += `<section class="card grid gap-3 text-center" id="room-done">
      <h2 class="m-0 text-lg font-extrabold">Toate lacătele sunt deschise</h2>
      <p class="m-0 text-2xl font-extrabold">${formatScore(roomScore())} / ${plural(roomMax(), "punct", "puncte")}</p>
      <button class="btn btn-lg btn-primary" data-advance>${advanceLabel()}</button></section>`;
  }
  $("#stage").innerHTML = html;
  $$("textarea").forEach(updateWordCount);
  if (currentId === undefined && !overlayDismissed) showOverlay();
}

/* ---------- camera deblocată ---------- */
function showOverlay() {
  const dialog = $("#unlock");
  if (state.status === "paused" || dialog.open) return;
  dialog.innerHTML = `<div class="unlock-card">
    <div class="unlock-seal">${icon("unlock")}</div>
    <h2 id="unlock-title">${isCrisis() ? "ETAPĂ CONSOLIDATĂ" : "CAMERĂ DEBLOCATĂ"}</h2>
    <p class="m-0 muted">${esc(state.room.title)}</p>
    <p class="unlock-score">${formatScore(roomScore())} / ${formatScore(roomMax())}</p>
    <p class="m-0 muted">puncte în camera ${state.room_index + 1} din ${state.room_count}</p>
    <button class="btn btn-lg btn-primary mt-2" data-advance>${advanceLabel()}</button>
    <button type="button" class="btn" data-review>Revezi lacătele</button></div>`;
  dialog.showModal();
}

/* ---------- probe ---------- */
function documentBody(text) {
  // Rândurile „Etichetă: valoare” devin câmpuri; restul rămân paragrafe.
  const blocks = [];
  for (const line of text.split("\n")) {
    const field = line.match(/^([^:]{1,28}):\s+(\S.*)$/);
    const kind = field ? "fields" : line.trim() ? "text" : "gap";
    const last = blocks.at(-1);
    const row = field ? [field[1], field[2]] : line;
    if (last && last.kind === kind) last.rows.push(row);
    else blocks.push({ kind, rows: [row] });
  }
  return blocks.map((b) => b.kind === "fields"
    ? `<dl class="fields">${b.rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>`
    : b.kind === "text" ? `<p>${esc(b.rows.join("\n"))}</p>` : "").join("");
}

function drawClue() {
  const clue = state.room.clues[openClue];
  const revealed = seen.has(clueKey(openClue) + ".r");
  const hidden = !clue.reveal_text ? ""
    : revealed ? `<div class="reveal" role="status">${esc(clue.reveal_text)}</div>`
    : `<button type="button" class="btn" data-reveal>${esc(clue.reveal_label)}</button>`;
  $("#clue-body").innerHTML = `<article class="artifact artifact-${esc(clue.kind)}">
    <header>${icon(clue.kind)}<h2>${esc(clue.title)}</h2></header>
    ${documentBody(clue.body)}${hidden}
    ${clue.kind === "boarding_pass" ? '<div class="barcode" aria-hidden="true"></div>' : ""}</article>`;
}

function remember(key) {
  seen.add(key);
  store.set(seenKey, JSON.stringify([...seen]));
}

function showClue(index) {
  openClue = index;
  remember(clueKey(index));
  // Actualizăm doar cartonașul, ca să nu pierdem varianta deja bifată în lacătul activ.
  const tile = $(`[data-probe="${index}"]`);
  tile.classList.add("is-seen");
  $(".probe-state", tile).textContent = "Examinată";
  drawClue();
  $("#clue").showModal();
}

$("#clue").addEventListener("click", (event) => {
  if (event.target.closest("[data-reveal]")) { remember(clueKey(openClue) + ".r"); drawClue(); }
  else if (event.target.closest("[data-close-clue]") || event.target.id === "clue") $("#clue").close();
});

/* ---------- răspunsuri ---------- */
/* Numără la fel ca serverul (fără diacritice și punctuație), ca pragul verde să fie corect. */
function wordCount(text) {
  return text.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[’‘`]/g, "'")
    .replace(/'s\b/g, "").replace(/\be-mail/g, "email").split(/[^a-z0-9]+/).filter(Boolean).length;
}

function updateWordCount(area) {
  const question = state.room.questions.find((q) => q.id === Number(area.form.dataset.question));
  const words = wordCount(area.value);
  const minimum = question.min_words;
  const ready = minimum > 0 && words >= minimum;
  const output = $("[data-count]", area.form);
  output.classList.toggle("is-ready", ready);
  output.textContent = !minimum ? plural(words, "cuvânt", "cuvinte")
    : ready ? `✓ ${plural(words, "cuvânt", "cuvinte")}` : `${words} din minimum ${plural(minimum, "cuvânt", "cuvinte")}`;
}

function apply(data) {
  state = data;
  clockStart = Date.now() - data.elapsed_seconds * 1000;
  render();
}

async function load() { apply(await api(base)); }

async function recover(error) {
  if (error.status === 401 || error.status === 404) { location.href = "/intra"; return; }
  showError(error);
  if ([409, 410, 423].includes(error.status)) await load().catch(showError);
}

function scrollToLock(target) {
  target?.scrollIntoView({ block: "start" }); // scroll-margin-top lasă loc antetului
}

async function advance(button) {
  button.disabled = true;
  try {
    const next = await api(base + "/advance", { method: "POST", body: { room_index: state.room_index } });
    $("#unlock").close();
    overlayDismissed = false;
    hintOpen = false;
    apply(next);
    window.scrollTo(0, 0);
  } catch (error) {
    button.disabled = false;
    $("#unlock").close();
    await recover(error);
  }
}

$("#stage").addEventListener("input", (event) => {
  if (event.target.tagName !== "TEXTAREA") return;
  store.set(draftKey(event.target.form.dataset.question), event.target.value);
  updateWordCount(event.target);
});

$("#stage").addEventListener("toggle", (event) => {
  if (event.target.classList.contains("hint")) hintOpen = event.target.open;
}, true);

$("#stage").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const questionId = Number(form.dataset.question);
  const button = event.submitter;
  button.disabled = true;
  try {
    await api(base + "/answer", { method: "POST", body: { question_id: questionId, answer: new FormData(form).get("answer") || "" } });
    store.del(draftKey(questionId));
    holdFeedback = questionId;
    await load(); // serverul trimite și cerința lacătului care tocmai s-a deblocat
    scrollToLock($("#q-" + questionId));
  } catch (error) {
    button.disabled = false;
    await recover(error);
  }
});

$("#stage").addEventListener("click", async (event) => {
  const probe = event.target.closest("[data-probe]");
  if (probe) showClue(Number(probe.dataset.probe));
  if (event.target.closest("[data-continue]")) {
    holdFeedback = null;
    render();
    const next = state.room.questions.find((q) => !q.submission);
    if (next) scrollToLock($("#q-" + next.id));
  }
  const button = event.target.closest("[data-advance]");
  if (button) await advance(button);
});

$("#unlock").addEventListener("click", async (event) => {
  const button = event.target.closest("[data-advance]");
  if (button) await advance(button);
  if (event.target.closest("[data-review]")) { overlayDismissed = true; $("#unlock").close(); }
});
$("#unlock").addEventListener("cancel", () => { overlayDismissed = true; }); // tasta Escape

async function poll() {
  try {
    const { status } = await api(base + "/status");
    if (state && status !== state.status) {
      state.status = status;
      $("#paused").hidden = status !== "paused";
      if (status === "completed") location.href = "/raport/" + participantId;
      // Ferestrele deschise stau deasupra oricărui ecran, deci le închidem la pauză.
      if (status === "paused") { $("#clue").close(); $("#unlock").close(); }
      else if (status === "active" && holdFeedback === null && roomComplete() && !overlayDismissed) showOverlay();
    }
  } catch (error) {
    if (error.status === 401 || error.status === 404) location.href = "/intra";
  }
  setTimeout(poll, 4000);
}

setInterval(tick, 1000);
load().then(poll).catch(recover);
