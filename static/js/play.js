"use strict";

const participantId = $("#stage").dataset.participant;
const base = "/api/play/" + participantId;
let state = null;
let clockStart = 0;
let holdFeedback = null; // întrebarea al cărei feedback e încă pe ecran
const draftKey = (questionId) => `ce-draft-${participantId}-${questionId}`;

function renderHeader() {
  document.body.dataset.theme = state.mission.category;
  $("#who").textContent = state.display_name;
  $("#score").textContent = `${formatScore(state.score)} / ${formatScore(state.max_score)} p`;
  $("#route").innerHTML = Array.from({ length: state.room_count }, (_, i) => {
    const cls = i < state.room_index || state.completed ? "done" : i === state.room_index ? "current" : "";
    return `<li class="${cls}" ${cls === "current" ? 'aria-current="step"' : ""}><b>${i + 1}</b>Camera ${i + 1}</li>`;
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

function answerForm(question) {
  if (question.q_type === "free_text") {
    return `<form data-question="${question.id}" class="grid gap-3">
      <label class="sr-only" for="a-${question.id}">Răspunsul tău</label>
      <textarea class="input" id="a-${question.id}" name="answer" maxlength="4000" required
        placeholder="Scrie răspunsul tău aici…">${esc(store.get(draftKey(question.id)) || "")}</textarea>
      <div class="flex justify-between text-sm muted"><span data-count></span><span>O singură trimitere</span></div>
      <button class="btn btn-lg btn-primary">Trimite răspunsul</button></form>`;
  }
  return `<form data-question="${question.id}" class="grid gap-2">
    ${question.options.map((o) => `<label class="choice"><input type="radio" name="answer" value="${esc(o.id)}" required><span>${esc(o.text)}</span></label>`).join("")}
    <button class="btn btn-lg btn-primary mt-1">Trimite răspunsul</button></form>`;
}

function questionCard(question, number, body) {
  return `<section class="card grid gap-3" id="q-${question.id}">
    <div class="flex justify-between gap-2 text-sm muted"><span>Întrebarea ${number} din ${state.room.questions.length}</span><span>${question.points} puncte</span></div>
    <h2 class="m-0 text-lg font-bold whitespace-pre-line">${esc(question.prompt)}</h2>${body}</section>`;
}

function render() {
  renderHeader();
  $("#paused").hidden = state.status !== "paused";
  if (state.completed || state.status === "completed") { location.href = "/raport/" + participantId; return; }

  const questions = state.room.questions;
  const current = holdFeedback ?? questions.find((q) => !q.submission)?.id;
  let html = `<div><h1 class="text-2xl font-extrabold m-0">${esc(state.room.title)}</h1></div>
    <div class="card story">${esc(state.room.story)}</div>`;

  for (const [index, question] of questions.entries()) {
    const sub = question.submission;
    if (question.id === current) {
      let body = answerForm(question);
      if (sub) {
        const more = questions.some((q) => !q.submission);
        body = `${feedbackHTML(sub)}<p class="m-0 font-extrabold text-lg">+${formatScore(sub.score)} din ${formatScore(sub.max_score)} puncte</p>
          <button class="btn btn-lg btn-primary" data-continue>${more ? "Următoarea întrebare" : "Vezi rezultatul camerei"}</button>`;
      }
      html += questionCard(question, index + 1, body);
      break;
    }
    if (sub) {
      html += `<details class="card"><summary class="cursor-pointer font-semibold">Întrebarea ${index + 1}: ${formatScore(sub.score)} / ${formatScore(sub.max_score)} p</summary>
        <p class="whitespace-pre-line">${esc(question.prompt)}</p>${feedbackHTML(sub)}</details>`;
    }
  }

  if (current === undefined) {
    const score = questions.reduce((sum, q) => sum + q.submission.score, 0);
    const max = questions.reduce((sum, q) => sum + q.points, 0);
    const last = state.room_index + 1 === state.room_count;
    html += `<section class="card grid gap-3 text-center" id="room-done">
      <h2 class="m-0 text-xl font-extrabold">Camera ${state.room_index + 1} rezolvată</h2>
      <p class="m-0 text-3xl font-extrabold">${formatScore(score)} / ${formatScore(max)} puncte</p>
      <button class="btn btn-lg btn-primary" data-advance>${last ? "Vezi raportul final" : "Deschide camera următoare"}</button></section>`;
  }
  $("#stage").innerHTML = html;
  $$("textarea").forEach(countWords);
}

function countWords(area) {
  const words = area.value.trim() ? area.value.trim().split(/\s+/).length : 0;
  const question = state.room.questions.find((q) => q.id === Number(area.form.dataset.question));
  $("[data-count]", area.form).textContent = question.min_words ? `${words} cuvinte (recomandat minimum ${question.min_words})` : `${words} cuvinte`;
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

$("#stage").addEventListener("input", (event) => {
  if (event.target.tagName !== "TEXTAREA") return;
  store.set(draftKey(event.target.form.dataset.question), event.target.value);
  countWords(event.target);
});

$("#stage").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const questionId = Number(form.dataset.question);
  const button = event.submitter;
  button.disabled = true;
  try {
    const result = await api(base + "/answer", { method: "POST", body: { question_id: questionId, answer: new FormData(form).get("answer") || "" } });
    store.del(draftKey(questionId));
    state.room.questions.find((q) => q.id === questionId).submission = result.submission;
    state.score = result.score;
    holdFeedback = questionId;
    render();
    $("#q-" + questionId).scrollIntoView({ block: "start" });
    window.scrollBy(0, -$("header").offsetHeight - 8);
  } catch (error) {
    button.disabled = false;
    await recover(error);
  }
});

$("#stage").addEventListener("click", async (event) => {
  if (event.target.closest("[data-continue]")) {
    holdFeedback = null;
    render();
    const next = state.room.questions.find((q) => !q.submission);
    const target = next ? $("#q-" + next.id) : $("#room-done");
    target?.scrollIntoView({ block: "center" });
  }
  const advance = event.target.closest("[data-advance]");
  if (advance) {
    advance.disabled = true;
    try {
      apply(await api(base + "/advance", { method: "POST", body: { room_index: state.room_index } }));
      window.scrollTo(0, 0);
    } catch (error) {
      advance.disabled = false;
      await recover(error);
    }
  }
});

async function poll() {
  try {
    const { status } = await api(base + "/status");
    if (state && status !== state.status) {
      state.status = status;
      $("#paused").hidden = status !== "paused";
      if (status === "completed") location.href = "/raport/" + participantId;
    }
  } catch (error) {
    if (error.status === 401 || error.status === 404) location.href = "/intra";
  }
  setTimeout(poll, 4000);
}

setInterval(tick, 1000);
load().then(poll).catch(recover);
