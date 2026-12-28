/* The game screen: live mission header, scene and evidence, inventory, combination lock, gates solved in turn and the room unlock. */
"use strict";

const participantId = $("#stage").dataset.participant;
const base = "/api/play/" + participantId;
const STEP_NAME = { mcq: "Decision", true_false: "Quick check", free_text: "Unlock message" };
const KIND_LABEL = { note: "Note", email: "Email", message: "Message", policy: "Policy", boarding_pass: "Boarding pass", voucher: "Voucher", tag: "Tag", board: "Board", log: "System log" };
const PRIORITY_LABEL = { critical: "Critical", high: "High", routine: "Routine" };

let state = null;
let clockStart = 0;
let holdFeedback = null;    // question whose feedback is still on screen
let overlayDismissed = false;
let hintOpen = false;
let lastPhase = null;       // timer phase, to react only when it changes
let lastScore = null;
let openItem = null;        // index of the evidence open in the viewer
let dials = [];             // digits on the lock dials
let chestMessage = "";
let pendingSave = Promise.resolve(); // evidence saves, in order

const draftKey = (questionId) => `ce-draft-${participantId}-${questionId}`;
const isCrisis = () => state.mission.category === "corporate";
const found = (kind, index) => state.room.found[kind].includes(index);

const roomComplete = () => state.room.questions.every((q) => q.submission);
const roomScore = () => state.room.questions.reduce((sum, q) => sum + (q.submission?.score || 0), 0);
const roomMax = () => state.room.questions.reduce((sum, q) => sum + q.points, 0);
const advanceLabel = () => (state.room_index + 1 === state.room_count ? "See the final debrief" : "Move to the next room");

/* How many hints the player has opened in this room (a local convenience only). */
const hintKey = (what) => `ce-hint-${participantId}-${state.room_index}-${what}`;
const hintLevel = (what) => Number(store.get(hintKey(what)) || 0);

/* ---------- live mission header ---------- */
function statusChip() {
  const [kind, label] = state.status === "paused" ? ["paused", "Paused"]
    : roomComplete() ? ["done", isCrisis() ? "Stabilised" : "Room cleared"]
    : isCrisis() ? ["live", "Incident live"] : ["open", "Case open"];
  $("#badge").className = "status status-" + kind;
  $("#badge").innerHTML = `<span class="dot"></span>${label}`;
}

function stageHTML(index) {
  const done = index < state.room_index || state.completed;
  const current = index === state.room_index && !done;
  const pips = current
    ? state.room.questions.map((q) => `<span class="pip ${q.submission ? "is-solved" : ""}"></span>`).join("")
    : '<span class="pip"></span>';
  const stateName = done ? "cleared" : current ? "in progress" : "locked";
  return `<li class="stage-step ${done ? "is-done" : current ? "is-current" : ""}" ${current ? 'aria-current="step"' : ""}>
    <span class="stage-pips" aria-hidden="true">${pips}</span>
    <span class="stage-name">${icon(done ? "check" : current ? "bolt" : "lock")}Room ${index + 1}<span class="sr-only">, ${stateName}</span></span></li>`;
}

function renderHeader() {
  document.body.dataset.theme = state.mission.category;
  statusChip();
  $("#who").textContent = state.display_name;
  $("#score").textContent = formatScore(state.score);
  $("#score-max").textContent = `of ${formatScore(state.max_score)} pts`;
  if (lastScore !== null && state.score > lastScore) replay($("#score-box"), "bump");
  lastScore = state.score;
  $("#map").innerHTML = Array.from({ length: state.room_count }, (_, i) => stageHTML(i)).join("");
  tick();
}

/* Restarts a one-shot CSS animation. */
function replay(element, name) {
  element.classList.remove(name);
  void element.offsetWidth;
  element.classList.add(name);
}

function renderMute() {
  $("#mute").innerHTML = `${icon(sound.muted ? "mute" : "sound")}<span>${sound.muted ? "Muted" : "SFX on"}</span>`;
  $("#mute").setAttribute("aria-pressed", String(sound.muted));
  $("#mute").setAttribute("aria-label", sound.muted ? "Muted. Turn sound effects on" : "SFX on. Mute sound effects");
}

/* The clock is a guide: past zero it counts overtime and never blocks anything. */
function tick() {
  if (!state) return;
  const total = state.mission.estimated_minutes * 60;
  const left = total - Math.floor((Date.now() - clockStart) / 1000);
  const abs = Math.abs(left);
  const text = `${String(Math.floor(abs / 60)).padStart(2, "0")}:${String(abs % 60).padStart(2, "0")}`;
  const phase = left < 0 ? "overtime" : left <= total * 0.2 ? "critical" : left <= total * 0.5 ? "warn" : "calm";
  $("#timer").textContent = left >= 0 ? text : "+" + text;
  $("#timer-label").textContent = left >= 0 ? "time left" : "over time";
  $("#fuse").style.transform = `scaleX(${left < 0 ? 1 : left / total})`;
  if (phase === lastPhase) return;
  $("#hud").dataset.phase = phase;
  if (lastPhase !== null) {
    replay($("#hud"), "phase-change");
    sound.alert();
  }
  lastPhase = phase;
}

/* ---------- camera ---------- */
function briefHTML() {
  return `<section class="brief">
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
      seen ? "Inspected ✓" : "", seen ? "is-found" : "");
  });
  if (chest) {
    spots.push(hotspotHTML(CHEST_SLOT, "data-open-chest", chestArt(chest.kind, chest.open), chest.title,
      chest.open ? "Open ✓" : "Locked", "is-chest " + (chest.open ? "is-found is-open" : "")));
  }
  return `<div class="scene-box" role="group" aria-label="Room scene">
    <div class="scene">${sceneArt(scene)}${spots.join("")}</div>
    <p class="scene-tip">Tap objects to inspect them. What you find goes into your inventory.</p></div>`;
}

function hintHTML() {
  const hints = state.room.hints;
  if (!hints.length) return "";
  const level = Math.min(hintLevel("room"), hints.length);
  return `<details class="hint" ${hintOpen ? "open" : ""}><summary>${icon("bulb")}Request a hint</summary>
    ${hints.slice(0, level).map((text, i) => `<p><b>Hint ${i + 1}.</b> ${esc(text)}</p>`).join("")}
    ${level < hints.length ? `<button type="button" class="btn btn-sm mb-3" data-room-hint>${level ? "Give me a more specific hint" : "Show hint 1"}</button>` : ""}
  </details>`;
}

/* ---------- evidence cards ---------- */
function evidenceItem(clue, i) {
  const seen = found("seen", i);
  const flagged = found("flagged", i);
  const priority = clue.priority || "routine";
  return `<li class="evidence prio-${esc(priority)} ${seen ? "is-inspected" : "is-unread"} ${flagged ? "is-flagged" : ""}" id="ev-${i}">
    <button type="button" class="evidence-open" data-clue-index="${i}" data-card>
      <span class="ev-icon">${icon(clue.kind)}</span>
      <span class="ev-text"><b>${esc(clue.title)}</b>
        <span class="ev-meta"><span class="prio-badge">${PRIORITY_LABEL[priority]}</span>${KIND_LABEL[clue.kind] || "File"}</span></span>
      <span class="ev-state">${flagged ? "Flagged" : seen ? "Inspected" : "Unread"}</span></button>
    <button type="button" class="ev-flag" data-flag="${i}" aria-pressed="${flagged}" aria-label="Flag ${esc(clue.title)}">${icon("flag")}</button></li>`;
}

function unreadLabel() {
  const unread = state.room.clues.filter((_, i) => !found("seen", i)).length;
  return unread ? `${unread} unread` : "All inspected";
}

function evidenceHTML() {
  if (!state.room.clues.length) return "";
  return `<section class="evidence-box" aria-labelledby="ev-title">
    <h2 class="evidence-title" id="ev-title">${isCrisis() ? "Incoming intel" : "Evidence"}<span id="ev-unread">${unreadLabel()}</span></h2>
    <ul class="evidence-list">${state.room.clues.map(evidenceItem).join("")}</ul></section>`;
}

/* Updates one card and its scene object, leaving the rest of the screen (and any typing) alone. */
function refreshEvidence(index, animate = false) {
  const card = $("#ev-" + index);
  if (card) {
    const held = card.contains(document.activeElement) && document.activeElement.dataset.flag !== undefined;
    card.outerHTML = evidenceItem(state.room.clues[index], index);
    if (held) $(`#ev-${index} .ev-flag`).focus();
    if (animate) $("#ev-" + index).classList.add("just-read");
    $("#ev-unread").textContent = unreadLabel();
  }
  const spot = $(`.hotspot[data-clue-index="${index}"]`);
  if (spot && found("seen", index)) { spot.classList.add("is-found"); $(".spot-badge", spot).textContent = "Inspected ✓"; }
}

/* ---------- inventory ---------- */
function inventoryItems() {
  const items = state.room.clues
    .map((clue, i) => ({ id: String(i), title: clue.title, glyph: clue.kind, seen: found("seen", i) }))
    .filter((item) => item.seen);
  if (state.room.chest?.open) items.push({ id: "secret", title: state.room.chest.secret.title, glyph: "unlock" });
  return items;
}

const itemButtons = (items) => items.map((item) =>
  `<button type="button" class="inv-item" data-item="${item.id}">${icon(item.glyph)}<span>${esc(item.title)}</span></button>`).join("");

/* Updates only the inventory, so typed text and the chosen option stay untouched. */
function renderInventory() {
  const items = inventoryItems();
  const bar = $("#inventory");
  bar.hidden = !state.room.clues.length && !state.room.chest;
  $("#inv-count").textContent = items.length;
  $("#inv-items").innerHTML = items.length ? itemButtons(items) : '<p class="inv-empty">Empty so far: inspect the evidence.</p>';
  $$("[data-console-inv]").forEach((box) => {
    box.hidden = !items.length;
    box.innerHTML = `<span>Your evidence:</span>${itemButtons(items)}`;
  });
}

/* ---------- gates ---------- */
function answerForm(question, isLast) {
  if (question.q_type !== "free_text") {
    return `<form data-question="${question.id}" class="grid gap-2">
      ${question.options.map((o) => `<label class="choice"><input type="radio" name="answer" value="${esc(o.id)}" required><span>${esc(o.text)}</span></label>`).join("")}
      <button class="btn btn-lg btn-primary mt-1">Lock in the answer</button></form>`;
  }
  const title = question.console_title || (isCrisis() ? "Reporting terminal" : "Message console");
  return `<form data-question="${question.id}" class="console">
    <div class="console-head">${icon(isCrisis() ? "terminal" : "email")}<b>${esc(title)}</b></div>
    <div class="console-inventory" data-console-inv></div>
    <label class="sr-only" for="a-${question.id}">Your answer</label>
    <textarea id="a-${question.id}" name="answer" maxlength="4000" required placeholder="Write your message here…">${esc(store.get(draftKey(question.id)) || "")}</textarea>
    <div class="console-foot"><span class="wc" data-count aria-live="polite"></span><span>One transmission only</span></div>
    <div class="console-send"><button class="btn btn-lg btn-primary">${isLast ? "Transmit and clear the room" : "Transmit and open the gate"}</button></div></form>`;
}

function lockHead(question, index, { glyph, stateText, points }) {
  const last = index === state.room.questions.length - 1 && index > 0;
  return `<span class="lock-icon">${icon(glyph)}</span>
    <span class="grid"><h2>${last ? "Final gate" : "Gate " + (index + 1)}: ${STEP_NAME[question.q_type]}</h2><span class="lock-state">${stateText}</span></span>
    <span class="lock-points">${points}</span>`;
}

function lockHTML(question, index, currentId) {
  const sub = question.submission;
  const isLast = index === state.room.questions.length - 1;
  const worth = plural(question.points, "point", "points");
  if (!sub && (question.locked || question.id !== currentId)) {
    const waiting = question.needs_chest
      ? `<div class="lock-body"><button type="button" class="btn" data-open-chest>${icon("key")}Open: ${esc(state.room.chest.title)}</button></div>` : "";
    return `<li class="lock is-locked ${question.needs_chest ? "needs-chest" : ""}" id="q-${question.id}"><div class="lock-head">
      ${lockHead(question, index, { glyph: "lock", stateText: question.needs_chest ? "Sealed: crack the code first" : "Sealed", points: worth })}</div>${waiting}</li>`;
  }
  if (!sub) {
    return `<li class="lock is-active" id="q-${question.id}">
      <div class="lock-head">${lockHead(question, index, { glyph: "bolt", stateText: "Active", points: worth })}</div>
      <div class="lock-body"><p class="prompt">${esc(question.prompt)}</p>${answerForm(question, isLast)}</div></li>`;
  }
  const partial = sub.score < sub.max_score ? "is-partial" : "";
  const head = lockHead(question, index, { glyph: "unlock", stateText: "Resolved", points: `${formatScore(sub.score)} / ${formatScore(sub.max_score)} pts` });
  const body = `<p class="prompt">${esc(question.prompt)}</p>${feedbackHTML(sub)}`;
  if (question.id !== currentId) {
    return `<li class="lock is-open ${partial}" id="q-${question.id}"><details><summary class="lock-head">${head}</summary>
      <div class="lock-body">${body}</div></details></li>`;
  }
  const next = !roomComplete() ? "Go to the next gate" : isCrisis() ? "Close this stage" : "Open the door";
  const [stamp, tone] = sub.score >= sub.max_score ? ["Cleared", ""] : sub.is_passed ? ["Passed", "is-partial"]
    : sub.score > 0 ? ["Partial", "is-partial"] : ["Missed", "is-missed"];
  return `<li class="lock is-open just-unlocked ${partial}" id="q-${question.id}"><div class="lock-head">${head}</div>
    <div class="lock-body"><p class="m-0 stamp ${tone}">${stamp}</p>${body}<p class="points-won" role="status">+${formatScore(sub.score)} of ${plural(sub.max_score, "point", "points")}</p>
    <button class="btn btn-lg btn-primary" data-continue>${next}</button></div></li>`;
}

function render() {
  renderHeader();
  $("#paused").hidden = state.status !== "paused";
  if (state.completed || state.status === "completed") { location.href = "/report/" + participantId; return; }

  const questions = state.room.questions;
  const currentId = holdFeedback ?? questions.find((q) => !q.submission)?.id;
  let html = briefHTML() + evidenceHTML() + hintHTML()
    + `<ol class="locks" aria-label="Room gates">${questions.map((q, i) => lockHTML(q, i, currentId)).join("")}</ol>`;
  if (currentId === undefined) {
    html += `<section class="card grid gap-3 text-center" id="room-done">
      <h2 class="m-0 text-lg font-bold">Every gate is open</h2>
      <p class="m-0 text-2xl font-bold mono">${formatScore(roomScore())} / ${plural(roomMax(), "point", "points")}</p>
      <button class="btn btn-lg btn-primary" data-advance>${advanceLabel()}</button></section>`;
  }
  $("#stage").innerHTML = html;
  $$("textarea").forEach(updateWordCount);
  renderInventory();
  if (currentId === undefined && !overlayDismissed) showOverlay();
}

/* ---------- room unlocked ---------- */
function showOverlay() {
  const dialog = $("#unlock");
  if (state.status === "paused" || dialog.open) return;
  const safe = state.room.chest?.open
    ? `<p class="m-0 tag tag-ok">${esc(state.room.chest.title)}: opened${state.room.chest.helped ? " with help" : ""}</p>` : "";
  dialog.innerHTML = `<div class="unlock-card">
    <div class="unlock-seal">${icon("unlock")}</div>
    <h2 id="unlock-title">${isCrisis() ? "Stage secured" : "Door unlocked!"}</h2>
    <p class="m-0 muted">${esc(state.room.title)}</p>
    <p class="unlock-score">${formatScore(roomScore())} / ${formatScore(roomMax())}</p>
    <p class="m-0 muted">points in room ${state.room_index + 1} of ${state.room_count}</p>
    ${safe}
    <button class="btn btn-lg btn-primary mt-2" data-advance>${advanceLabel()}</button>
    <button type="button" class="btn" data-review>Review the gates</button></div>`;
  dialog.showModal();
  sound.win();
}

/* ---------- inspecting evidence ---------- */
function documentBody(text) {
  // "Label: value" lines become fields; everything else stays as paragraphs.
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

/* [[fragment]] becomes a red highlight (applied after escaping). */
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
      <article class="artifact artifact-${esc(clue.kind)} face face-back" inert><p class="back-label">On the back</p><p class="handwritten">${highlighted(clue.back_text)}</p></article>
    </div>
    <button type="button" class="btn viewer-close" data-flip data-front="${esc(clue.back_label)}">${icon("flip")}<span>${esc(clue.back_label)}</span></button>`;
}

function flipClue(button) {
  const card = $(".flip", $("#clue-body"));
  const flipped = card.classList.toggle("is-flipped");
  $(".face-front", card).inert = flipped;
  $(".face-back", card).inert = !flipped;
  $("span", button).textContent = flipped ? "Flip back to front" : button.dataset.front;
  sound.click();
  if (flipped) discover(openItem, "flipped");
}

/* Saves evidence progress on the server; the screen updates at once. */
function save(index, action) {
  const body = { room_index: state.room_index, clue: index, action };
  pendingSave = pendingSave.then(() => api(base + "/discover", { method: "POST", body })).catch((error) => {
    if (![409, 410, 423].includes(error.status)) showError(error);
  });
}

function discover(index, action) {
  if (found(action, index)) return;
  for (const key of new Set(["seen", action])) if (!found(key, index)) state.room.found[key].push(index);
  save(index, action);
}

function syncFlagButton() {
  const flagged = openItem !== null && found("flagged", openItem);
  $("#clue-flag").setAttribute("aria-pressed", String(flagged));
  $("#clue-flag").innerHTML = `${icon("flag")}${flagged ? "Flagged" : "Flag"}`;
}

function toggleFlag(index) {
  const flagged = state.room.found.flagged;
  const on = !flagged.includes(index);
  state.room.found.flagged = on ? [...flagged, index] : flagged.filter((i) => i !== index);
  save(index, on ? "flagged" : "unflagged");
  refreshEvidence(index);
  sound.click();
}

function showItem(id) {
  $("#clue-flag").hidden = id === "secret";
  if (id === "secret") {
    openItem = null;
    const { secret } = state.room.chest;
    $("#clue-body").innerHTML = artifact("secret", secret.title, `<p>${esc(secret.text)}</p>`);
  } else {
    openItem = Number(id);
    const fresh = !found("seen", openItem);
    discover(openItem, "seen");
    drawClue();
    syncFlagButton();
    if (fresh) {
      refreshEvidence(openItem, true);
      renderInventory();
    }
  }
  if (!$("#clue").open) $("#clue").showModal();
}

$("#clue").addEventListener("click", (event) => {
  const flip = event.target.closest("[data-flip]");
  if (flip) flipClue(flip);
  else if (event.target.closest("[data-reveal]")) { discover(openItem, "revealed"); drawClue(); sound.open(); }
  else if (event.target.closest("#clue-flag")) { toggleFlag(openItem); syncFlagButton(); }
  else if (event.target.closest("[data-close-clue]") || event.target.id === "clue") $("#clue").close();
});

/* ---------- combination lock ---------- */
function drawChest(justOpened = false) {
  const chest = state.room.chest;
  const level = hintLevel("chest");
  let content;
  if (chest.open) {
    content = `${artifact("secret", chest.secret.title, `<p>${esc(chest.secret.text)}</p>`)}
      <p class="m-0 tag tag-ok" role="status">Added to inventory ✓</p>`;
  } else {
    const steps = chest.hints.map((text, i) => (i < level ? `<p class="m-0"><b>Hint ${i + 1}.</b> ${esc(text)}</p>` : "")).join("");
    const nextLabel = level < chest.hints.length ? `Code hint ${level + 1}` : chest.helped ? "" : "Reveal the code";
    content = `<div class="dials" role="group" aria-label="${chest.digits}-dial combination">
        ${dials.map((value, i) => `<div class="dial">
          <button type="button" data-step="${i}:1" aria-label="Raise digit ${i + 1}">▲</button>
          <span class="dial-value" role="spinbutton" tabindex="0" data-dial="${i}" aria-label="Digit ${i + 1}" aria-valuemin="0" aria-valuemax="9" aria-valuenow="${value}">${value}</span>
          <button type="button" data-step="${i}:-1" aria-label="Lower digit ${i + 1}">▼</button></div>`).join("")}</div>
      <p class="chest-message" role="status">${esc(chestMessage)}</p>
      <button type="button" class="btn btn-lg btn-primary" data-try>Open the lock</button>
      <div class="chest-hints">${steps}${chest.helped ? `<p class="m-0">The code is <b class="mono">${esc(chest.code || dials.join(""))}</b>. Press “Open the lock”.</p>` : ""}
        ${nextLabel ? `<button type="button" class="btn btn-sm" data-chest-hint>${icon("bulb")}${nextLabel}</button>` : ""}</div>`;
  }
  $("#chest").innerHTML = `<div class="chest-card ${justOpened ? "just-opened" : ""} ${chest.open ? "is-open" : ""}">
    <div class="chest-art">${chestArt(chest.kind, chest.open)}</div>
    <h2 id="chest-title">${esc(chest.title)}</h2>
    ${chest.riddle && !chest.open ? `<p class="m-0 muted">${esc(chest.riddle)}</p>` : ""}
    ${content}
    <button type="button" class="btn" data-close-chest>Close</button></div>`;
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
  void dial.offsetWidth; // restarts the animation
  dial.classList.add(step < 0 ? "rolled-down" : "rolled-up");
  sound.click();
}

async function tryCode(button) {
  if (button.disabled) return; // Enter pressed repeatedly on a dial
  button.disabled = true;
  try {
    const result = await api(base + "/chest", { method: "POST", body: { room_index: state.room_index, code: dials.join("") } });
    if (result.open) {
      sound.open();
      await load();
      drawChest(true);
    } else {
      sound.wrong();
      chestMessage = "Wrong code. Go back through the evidence.";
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
  if (hint && event.detail < 2) await chestHint(hint); // the second click of a double click asks for nothing more
  if (event.target.closest("[data-close-chest]") || event.target.id === "chest") $("#chest").close();
});

/* Keyboard: arrows on a dial, or type the digits. */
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

/* On a phone, drag a dial up or down to turn it. */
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

/* ---------- answers ---------- */
/* Counts words the way the server does (accents and punctuation ignored), so the green mark is accurate. */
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
  output.textContent = !minimum ? plural(words, "word", "words")
    : ready ? `✓ ${plural(words, "word", "words")}` : `${words} of at least ${plural(minimum, "word", "words")}`;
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
  if (error.status === 401 || error.status === 404) { location.href = "/join"; return; }
  showError(error);
  if ([409, 410, 423].includes(error.status)) await load().catch(showError);
}

function scrollToLock(target) {
  target?.scrollIntoView({ block: "start" }); // scroll-margin-top leaves room for the header
}

async function advance(button) {
  button.disabled = true;
  try {
    const next = await api(base + "/advance", { method: "POST", body: { room_index: state.room_index } });
    $("#unlock").close();
    overlayDismissed = false;
    hintOpen = false;
    openItem = null;
    dials = [];
    if (next.completed) store.set("ce-celebrate", participantId); // confetti on the final screen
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
    await load(); // the server also sends the task of the gate that just opened
    const result = state.room.questions.find((q) => q.id === questionId)?.submission;
    if (result?.score > 0) { sound.open(); sound.stamp(); } else sound.wrong();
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
  const flag = event.target.closest("[data-flag]");
  if (flag) toggleFlag(Number(flag.dataset.flag));
  if (event.target.closest("[data-open-chest]")) showChest();
  if (event.target.closest("[data-room-hint]") && event.detail < 2) {
    store.set(hintKey("room"), String(hintLevel("room") + 1));
    hintOpen = true;
    $(".hint").outerHTML = hintHTML(); // only the drawer; the rest of the screen stays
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
$("#unlock").addEventListener("cancel", () => { overlayDismissed = true; }); // Escape key

/* ---------- walkie-talkie ---------- */
const BROADCAST_WINDOW = 600; // an old "5 minutes left" must not mislead someone who joins late
const broadcastKey = `ce-broadcast-${participantId}`;
let broadcastShown = "";

/* A modal covers the page: the message moves into it so it stays visible and dismissible. */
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
  $("#broadcast-from").textContent = isCrisis() ? "📡 Command Center alert" : "📻 Coordinator transmission";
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
      statusChip();
      $("#paused").hidden = status !== "paused";
      if (status === "completed") location.href = "/report/" + participantId;
      // Open dialogs sit above every screen, so close them on pause.
      if (status === "paused") { $("#clue").close(); $("#chest").close(); $("#unlock").close(); }
      else if (status === "active" && holdFeedback === null && roomComplete() && !overlayDismissed) showOverlay();
    }
  } catch (error) {
    if (error.status === 401 || error.status === 404) location.href = "/join";
  }
  setTimeout(poll, 4000);
}

renderMute();
setInterval(tick, 1000);
load().then(poll).catch(recover);
