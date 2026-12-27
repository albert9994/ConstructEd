/* Ecranul de joc: scenă cu obiecte, inventar, cufăr cu cifru, lacăte rezolvate pe rând și deblocarea camerei. */
"use strict";

const participantId = $("#stage").dataset.participant;
const base = "/api/play/" + participantId;
const STEP_NAME = { mcq: "Decizie", true_false: "Verificare rapidă", free_text: "Mesajul de deblocare" };

let state = null;
let clockStart = 0;
let holdFeedback = null;    // întrebarea al cărei feedback e încă pe ecran
let overlayDismissed = false;
let hintOpen = false;
let openItem = null;        // indexul probei din fereastra de inspecție
let dials = [];             // cifrele de pe rotițele cufărului
let chestMessage = "";
let pendingSave = Promise.resolve(); // salvările de inventar, în ordine

const draftKey = (questionId) => `ce-draft-${participantId}-${questionId}`;
const isCrisis = () => state.mission.category === "corporate";
const found = (kind, index) => state.room.found[kind].includes(index);

const roomComplete = () => state.room.questions.every((q) => q.submission);
const roomScore = () => state.room.questions.reduce((sum, q) => sum + (q.submission?.score || 0), 0);
const roomMax = () => state.room.questions.reduce((sum, q) => sum + q.points, 0);
const advanceLabel = () => (state.room_index + 1 === state.room_count ? "Vezi dosarul final" : "Avansează la camera următoare");

/* Câte indicii a deschis deja jucătorul în camera curentă (doar o comoditate locală). */
const hintKey = (what) => `ce-hint-${participantId}-${state.room_index}-${what}`;
const hintLevel = (what) => Number(store.get(hintKey(what)) || 0);

/* ---------- antet ---------- */
function renderHeader() {
  document.body.dataset.theme = state.mission.category;
  $("#badge").className = "badge " + (isCrisis() ? "badge-incident" : "badge-dossier");
  $("#badge").innerHTML = isCrisis() ? '<span class="pulse-dot"></span>INCIDENT ACTIV' : `${icon("folder")}Dosar deschis`;
  $("#who").textContent = state.display_name;
  $("#score").textContent = `${formatScore(state.score)} / ${formatScore(state.max_score)} p`;
  $("#map").innerHTML = Array.from({ length: state.room_count }, (_, i) => {
    const kind = i < state.room_index || state.completed ? "done" : i === state.room_index ? "current" : "locked";
    const [glyph, label] = { done: ["check", "rezolvată"], current: ["bolt", "în lucru"], locked: ["lock", "încuiată"] }[kind];
    return `<li class="node is-${kind}" ${kind === "current" ? 'aria-current="step"' : ""}>
      <span class="node-dot">${icon(glyph)}</span><span>Camera ${i + 1}<span class="sr-only">, ${label}</span></span></li>`;
  }).join("");
  tick();
}

function renderMute() {
  $("#mute").innerHTML = icon(sound.muted ? "mute" : "sound");
  $("#mute").setAttribute("aria-pressed", String(sound.muted));
  $("#mute").setAttribute("aria-label", sound.muted ? "Pornește sunetul" : "Oprește sunetul");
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
    ${sceneHTML()}
    <p class="story">${esc(state.room.story)}</p></section>`;
}

function hotspotHTML(slot, attributes, art, title, badge, extra = "") {
  const [x, y] = SLOTS[slot];
  return `<button type="button" class="hotspot ${extra}" style="left:${x}%;top:${y}%" ${attributes}>
    <span class="spot-art">${art}<span class="spot-badge">${badge}</span></span>
    <span class="spot-label">${esc(title)}</span></button>`;
}

function sceneHTML() {
  const { clues, chest, scene } = state.room;
  if (!clues.length && !chest) return "";
  const spots = clues.map((clue, i) => {
    const seen = found("seen", i);
    return hotspotHTML(i, `data-clue-index="${i}"`, propArt(clue.prop || DEFAULT_PROP[clue.kind]), clue.title,
      seen ? "Inspectat ✓" : "", seen ? "is-found" : "");
  });
  if (chest) {
    spots.push(hotspotHTML(CHEST_SLOT, "data-open-chest", chestArt(chest.kind, chest.open), chest.title,
      chest.open ? "Deschis ✓" : "Încuiat", "is-chest " + (chest.open ? "is-found is-open" : "")));
  }
  return `<div class="scene-box" role="group" aria-label="Scena camerei">
    <div class="scene">${sceneArt(scene)}${spots.join("")}</div>
    <p class="scene-tip">Atinge obiectele ca să le examinezi. Ce descoperi intră în inventar.</p></div>`;
}

function hintHTML() {
  const hints = state.room.hints;
  if (!hints.length) return "";
  const level = Math.min(hintLevel("room"), hints.length);
  return `<details class="hint" ${hintOpen ? "open" : ""}><summary>${icon("bulb")}Cere un indiciu</summary>
    ${hints.slice(0, level).map((text, i) => `<p><b>Indiciul ${i + 1}.</b> ${esc(text)}</p>`).join("")}
    ${level < hints.length ? `<button type="button" class="btn btn-sm mb-3" data-room-hint>${level ? "Vreau un indiciu mai concret" : "Arată indiciul 1"}</button>` : ""}
  </details>`;
}

/* ---------- inventar ---------- */
function inventoryItems() {
  const items = state.room.clues
    .map((clue, i) => ({ id: String(i), title: clue.title, glyph: clue.kind, seen: found("seen", i) }))
    .filter((item) => item.seen);
  if (state.room.chest?.open) items.push({ id: "secret", title: state.room.chest.secret.title, glyph: "unlock" });
  return items;
}

const itemButtons = (items) => items.map((item) =>
  `<button type="button" class="inv-item" data-item="${item.id}">${icon(item.glyph)}<span>${esc(item.title)}</span></button>`).join("");

/* Actualizează doar inventarul, ca textul sau varianta aleasă să rămână neatinse. */
function renderInventory() {
  const items = inventoryItems();
  const bar = $("#inventory");
  bar.hidden = !state.room.clues.length && !state.room.chest;
  $("#inv-count").textContent = items.length;
  $("#inv-items").innerHTML = items.length ? itemButtons(items) : '<p class="inv-empty">Gol deocamdată: atinge obiectele din scenă.</p>';
  $$("[data-console-inv]").forEach((box) => {
    box.hidden = !items.length;
    box.innerHTML = `<span>Probele tale:</span>${itemButtons(items)}`;
  });
}

/* ---------- lacăte ---------- */
function answerForm(question, isLast) {
  if (question.q_type !== "free_text") {
    return `<form data-question="${question.id}" class="grid gap-2">
      ${question.options.map((o) => `<label class="choice"><input type="radio" name="answer" value="${esc(o.id)}" required><span>${esc(o.text)}</span></label>`).join("")}
      <button class="btn btn-lg btn-primary mt-1">Verifică și deblochează</button></form>`;
  }
  const title = question.console_title || (isCrisis() ? "Terminal de raportare" : "Consolă de mesaje");
  return `<form data-question="${question.id}" class="console">
    <div class="console-head">${icon(isCrisis() ? "terminal" : "email")}<b>${esc(title)}</b></div>
    <div class="console-inventory" data-console-inv></div>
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
  if (!sub && (question.locked || question.id !== currentId)) {
    const waiting = question.needs_chest
      ? `<div class="lock-body"><button type="button" class="btn" data-open-chest>${icon("key")}Deschide: ${esc(state.room.chest.title)}</button></div>` : "";
    return `<li class="lock is-locked ${question.needs_chest ? "needs-chest" : ""}" id="q-${question.id}"><div class="lock-head">
      ${lockHead(question, index, { glyph: "lock", stateText: question.needs_chest ? "Blocat: mai întâi cufărul" : "Blocat", points: worth })}</div>${waiting}</li>`;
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
  let html = briefHTML() + hintHTML()
    + `<ol class="locks" aria-label="Lacătele camerei">${questions.map((q, i) => lockHTML(q, i, currentId)).join("")}</ol>`;
  if (currentId === undefined) {
    html += `<section class="card grid gap-3 text-center" id="room-done">
      <h2 class="m-0 text-lg font-extrabold">Toate lacătele sunt deschise</h2>
      <p class="m-0 text-2xl font-extrabold">${formatScore(roomScore())} / ${plural(roomMax(), "punct", "puncte")}</p>
      <button class="btn btn-lg btn-primary" data-advance>${advanceLabel()}</button></section>`;
  }
  $("#stage").innerHTML = html;
  $$("textarea").forEach(updateWordCount);
  renderInventory();
  if (currentId === undefined && !overlayDismissed) showOverlay();
}

/* ---------- camera deblocată ---------- */
function showOverlay() {
  const dialog = $("#unlock");
  if (state.status === "paused" || dialog.open) return;
  const safe = state.room.chest?.open
    ? `<p class="m-0 tag tag-ok">${esc(state.room.chest.title)}: deschis${state.room.chest.helped ? " cu ajutor" : ""}</p>` : "";
  dialog.innerHTML = `<div class="unlock-card">
    <div class="unlock-seal">${icon("unlock")}</div>
    <h2 id="unlock-title">${isCrisis() ? "ETAPĂ SECURIZATĂ" : "UȘĂ DEBLOCATĂ!"}</h2>
    <p class="m-0 muted">${esc(state.room.title)}</p>
    <p class="unlock-score">${formatScore(roomScore())} / ${formatScore(roomMax())}</p>
    <p class="m-0 muted">puncte în camera ${state.room_index + 1} din ${state.room_count}</p>
    ${safe}
    <button class="btn btn-lg btn-primary mt-2" data-advance>${advanceLabel()}</button>
    <button type="button" class="btn" data-review>Revezi lacătele</button></div>`;
  dialog.showModal();
  sound.win();
}

/* ---------- inspecția probelor ---------- */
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

/* [[fragment]] devine evidențiere roșie (se aplică după escapare). */
const highlighted = (text) => esc(text).replace(/\[\[([\s\S]+?)\]\]/g, "<mark>$1</mark>");

const artifact = (kind, title, content, extra = "") =>
  `<article class="artifact artifact-${esc(kind)} ${extra}"><header>${icon(kind)}<h2>${esc(title)}</h2></header>${content}</article>`;

function drawClue() {
  const clue = state.room.clues[openItem];
  const hidden = !clue.reveal_text ? ""
    : found("revealed", openItem) ? `<div class="reveal" role="status">${highlighted(clue.reveal_text)}</div>`
    : `<button type="button" class="btn" data-reveal>${icon("search")}${esc(clue.reveal_label)}</button>`;
  const front = documentBody(clue.body) + hidden + (clue.kind === "boarding_pass" ? '<div class="barcode" aria-hidden="true"></div>' : "");
  if (!clue.back_text) {
    $("#clue-body").innerHTML = artifact(clue.kind, clue.title, front);
    return;
  }
  $("#clue-body").innerHTML = `<div class="flip">
      ${artifact(clue.kind, clue.title, front, "face face-front")}
      <article class="artifact artifact-${esc(clue.kind)} face face-back" inert><p class="back-label">Pe spate</p><p class="handwritten">${highlighted(clue.back_text)}</p></article>
    </div>
    <button type="button" class="btn viewer-close" data-flip data-front="${esc(clue.back_label)}">${icon("flip")}<span>${esc(clue.back_label)}</span></button>`;
}

function flipClue(button) {
  const card = $(".flip", $("#clue-body"));
  const flipped = card.classList.toggle("is-flipped");
  $(".face-front", card).inert = flipped;
  $(".face-back", card).inert = !flipped;
  $("span", button).textContent = flipped ? "Întoarce pe față" : button.dataset.front;
  sound.click();
  if (flipped) discover(openItem, "flipped");
}

/* Salvează pe server ce s-a examinat; interfața se actualizează imediat. */
function discover(index, action) {
  if (found(action, index)) return;
  for (const key of new Set(["seen", action])) if (!found(key, index)) state.room.found[key].push(index);
  const body = { room_index: state.room_index, clue: index, action };
  pendingSave = pendingSave.then(() => api(base + "/discover", { method: "POST", body })).catch((error) => {
    if (![409, 410, 423].includes(error.status)) showError(error);
  });
}

function showItem(id) {
  if (id === "secret") {
    const { secret } = state.room.chest;
    $("#clue-body").innerHTML = artifact("secret", secret.title, `<p>${esc(secret.text)}</p>`);
  } else {
    openItem = Number(id);
    const fresh = !found("seen", openItem);
    discover(openItem, "seen");
    drawClue();
    if (fresh) {
      const spot = $(`[data-clue-index="${openItem}"]`);
      if (spot) { spot.classList.add("is-found"); $(".spot-badge", spot).textContent = "Inspectat ✓"; }
      renderInventory();
    }
  }
  if (!$("#clue").open) $("#clue").showModal();
}

$("#clue").addEventListener("click", (event) => {
  const flip = event.target.closest("[data-flip]");
  if (flip) flipClue(flip);
  else if (event.target.closest("[data-reveal]")) { discover(openItem, "revealed"); drawClue(); sound.click(); }
  else if (event.target.closest("[data-close-clue]") || event.target.id === "clue") $("#clue").close();
});

/* ---------- cufărul cu cifru ---------- */
function drawChest(justOpened = false) {
  const chest = state.room.chest;
  const level = hintLevel("chest");
  let content;
  if (chest.open) {
    content = `${artifact("secret", chest.secret.title, `<p>${esc(chest.secret.text)}</p>`)}
      <p class="m-0 tag tag-ok" role="status">Adăugat în inventar ✓</p>`;
  } else {
    const steps = chest.hints.map((text, i) => (i < level ? `<p class="m-0"><b>Indiciul ${i + 1}.</b> ${esc(text)}</p>` : "")).join("");
    const nextLabel = level < chest.hints.length ? `Indiciu ${level + 1} pentru cifru` : chest.helped ? "" : "Arată cifrul";
    content = `<div class="dials" role="group" aria-label="Cifru cu ${chest.digits} rotițe">
        ${dials.map((value, i) => `<div class="dial">
          <button type="button" data-step="${i}:1" aria-label="Mărește cifra ${i + 1}">▲</button>
          <span class="dial-value" role="spinbutton" tabindex="0" data-dial="${i}" aria-label="Cifra ${i + 1}" aria-valuemin="0" aria-valuemax="9" aria-valuenow="${value}">${value}</span>
          <button type="button" data-step="${i}:-1" aria-label="Micșorează cifra ${i + 1}">▼</button></div>`).join("")}</div>
      <p class="chest-message" role="status">${esc(chestMessage)}</p>
      <button type="button" class="btn btn-lg btn-primary" data-try>Deschide</button>
      <div class="chest-hints">${steps}${chest.helped ? `<p class="m-0">Cifrul este <b>${esc(chest.code || dials.join(""))}</b>. Apasă „Deschide”.</p>` : ""}
        ${nextLabel ? `<button type="button" class="btn btn-sm" data-chest-hint>${icon("bulb")}${nextLabel}</button>` : ""}</div>`;
  }
  $("#chest").innerHTML = `<div class="chest-card ${justOpened ? "just-opened" : ""} ${chest.open ? "is-open" : ""}">
    <div class="chest-art">${chestArt(chest.kind, chest.open)}</div>
    <h2 id="chest-title">${esc(chest.title)}</h2>
    ${chest.riddle && !chest.open ? `<p class="m-0 muted">${esc(chest.riddle)}</p>` : ""}
    ${content}
    <button type="button" class="btn" data-close-chest>Închide</button></div>`;
}

function showChest() {
  const chest = state.room.chest;
  if (dials.length !== chest.digits) dials = chest.code ? [...chest.code].map(Number) : Array(chest.digits).fill(0);
  chestMessage = "";
  drawChest();
  $("#chest").showModal();
}

function turn(index, step, value) {
  dials[index] = value ?? (dials[index] + step + 10) % 10;
  const dial = $(`[data-dial="${index}"]`);
  dial.textContent = dials[index];
  dial.setAttribute("aria-valuenow", dials[index]);
  dial.classList.remove("rolled-up", "rolled-down");
  void dial.offsetWidth; // repornește animația
  dial.classList.add(step < 0 ? "rolled-down" : "rolled-up");
  sound.click();
}

async function tryCode(button) {
  if (button.disabled) return; // Enter apăsat repetat pe rotiță
  button.disabled = true;
  try {
    const result = await api(base + "/chest", { method: "POST", body: { room_index: state.room_index, code: dials.join("") } });
    if (result.open) {
      sound.open();
      await load();
      drawChest(true);
    } else {
      sound.wrong();
      chestMessage = "Cod greșit. Mai caută în probe.";
      drawChest();
      $(".dials").classList.add("shake");
    }
  } catch (error) {
    $("#chest").close();
    await recover(error);
  }
}

async function chestHint(button) {
  const chest = state.room.chest;
  const level = hintLevel("chest");
  if (level < chest.hints.length) {
    store.set(hintKey("chest"), String(level + 1));
    drawChest();
    return;
  }
  button.disabled = true;
  try {
    const { code } = await api(base + "/chest/help", { method: "POST", body: { room_index: state.room_index } });
    chest.helped = true;
    chest.code = code;
    dials = [...code].map(Number);
    chestMessage = "";
    drawChest();
  } catch (error) {
    $("#chest").close();
    await recover(error);
  }
}

$("#chest").addEventListener("click", async (event) => {
  const step = event.target.closest("[data-step]");
  if (step) { const [index, amount] = step.dataset.step.split(":").map(Number); turn(index, amount); return; }
  const attempt = event.target.closest("[data-try]");
  if (attempt) await tryCode(attempt);
  const hint = event.target.closest("[data-chest-hint]");
  if (hint && event.detail < 2) await chestHint(hint); // al doilea click dintr-un dublu-click nu cere alt indiciu
  if (event.target.closest("[data-close-chest]") || event.target.id === "chest") $("#chest").close();
});

/* Tastatură: săgeți pe rotiță sau direct cifrele. */
$("#chest").addEventListener("keydown", (event) => {
  const index = event.target.dataset.dial;
  if (index === undefined) return;
  const i = Number(index);
  if (event.key === "ArrowUp" || event.key === "ArrowDown") turn(i, event.key === "ArrowUp" ? 1 : -1);
  else if (/^[0-9]$/.test(event.key)) { turn(i, 1, Number(event.key)); $(`[data-dial="${i + 1}"]`)?.focus(); }
  else if (event.key === "Enter") tryCode($("[data-try]"));
  else return;
  event.preventDefault();
});

/* Pe telefon rotița se învârte trăgând cu degetul în sus sau în jos. */
let drag = null;
$("#chest").addEventListener("pointerdown", (event) => {
  const dial = event.target.closest("[data-dial]");
  if (dial) { drag = { index: Number(dial.dataset.dial), y: event.clientY }; dial.setPointerCapture(event.pointerId); }
});
$("#chest").addEventListener("pointermove", (event) => {
  if (!drag || Math.abs(event.clientY - drag.y) < 22) return;
  turn(drag.index, event.clientY < drag.y ? 1 : -1);
  drag.y = event.clientY;
});
for (const type of ["pointerup", "pointercancel"]) $("#chest").addEventListener(type, () => { drag = null; });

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

async function load() {
  await pendingSave;
  apply(await api(base));
}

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
    dials = [];
    if (next.completed) store.set("ce-celebrate", participantId); // confetti pe ecranul final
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
    sound.open();
    await load(); // serverul trimite și cerința lacătului care tocmai s-a deblocat
    scrollToLock($("#q-" + questionId));
  } catch (error) {
    button.disabled = false;
    await recover(error);
  }
});

document.addEventListener("click", async (event) => {
  const item = event.target.closest("[data-item]");
  if (item) showItem(item.dataset.item);
  if (event.target.closest("#mute")) { sound.toggle(); renderMute(); }
  if (event.target.closest("[data-close-broadcast]")) {
    store.set(broadcastKey, broadcastShown);
    $("#broadcast").hidden = true;
  }
});

$("#stage").addEventListener("click", async (event) => {
  const spot = event.target.closest("[data-clue-index]");
  if (spot) showItem(spot.dataset.clueIndex);
  if (event.target.closest("[data-open-chest]")) showChest();
  if (event.target.closest("[data-room-hint]") && event.detail < 2) {
    store.set(hintKey("room"), String(hintLevel("room") + 1));
    hintOpen = true;
    $(".hint").outerHTML = hintHTML(); // doar sertarul, restul ecranului rămâne cum e
  }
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

/* ---------- walkie-talkie ---------- */
const BROADCAST_WINDOW = 600; // un „mai aveți 5 minute” vechi nu trebuie să-l inducă în eroare pe cine intră târziu
const broadcastKey = `ce-broadcast-${participantId}`;
let broadcastShown = "";

/* O fereastră modală acoperă restul paginii: mesajul se mută în ea ca să rămână vizibil și închizibil. */
function placeBroadcast() {
  const banner = $("#broadcast");
  const host = $("dialog[open]") || document.body;
  if (!banner.hidden && banner.parentElement !== host) host.append(banner);
}
const dialogWatch = new MutationObserver(placeBroadcast);
$$("dialog").forEach((d) => dialogWatch.observe(d, { attributes: true, attributeFilter: ["open"], childList: true }));

function showBroadcast(message) {
  const banner = $("#broadcast");
  const stamp = message ? `${message.id}@${message.sent_at}` : "";
  if (!message || message.age_seconds > BROADCAST_WINDOW || store.get(broadcastKey) === stamp) {
    banner.hidden = true;
    return;
  }
  if (stamp === broadcastShown) return;
  broadcastShown = stamp;
  $("#broadcast-from").textContent = isCrisis() ? "📡 Alertă Command Center" : "📻 Transmisie Coordonator";
  $("#broadcast-text").textContent = message.message;
  banner.hidden = false;
  placeBroadcast();
  sound.radio();
}

async function poll() {
  try {
    const { status, broadcast } = await api(base + "/status");
    if (state) showBroadcast(broadcast);
    if (state && status !== state.status) {
      state.status = status;
      $("#paused").hidden = status !== "paused";
      if (status === "completed") location.href = "/raport/" + participantId;
      // Ferestrele deschise stau deasupra oricărui ecran, deci le închidem la pauză.
      if (status === "paused") { $("#clue").close(); $("#chest").close(); $("#unlock").close(); }
      else if (status === "active" && holdFeedback === null && roomComplete() && !overlayDismissed) showOverlay();
    }
  } catch (error) {
    if (error.status === 401 || error.status === 404) location.href = "/intra";
  }
  setTimeout(poll, 4000);
}

renderMute();
setInterval(tick, 1000);
load().then(poll).catch(recover);
