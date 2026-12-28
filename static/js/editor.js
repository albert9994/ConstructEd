"use strict";

const missionId = Number($("#editor").dataset.mission);
const TYPE = { mcq: "Multiple choice", true_false: "True / False", free_text: "Written answer" };
let mission = null;
let editingRoom = null;      // id, or null for a new room
let editingQuestion = null;  // {roomId, id}
let rubric = null;
const CLUE_KINDS = { note: "Note", email: "Email", message: "Message", policy: "Policy / SLA", boarding_pass: "Ticket / boarding pass", voucher: "Voucher / offer", tag: "Tag", board: "Board / screen", log: "System log" };
const PRIORITIES = { routine: "Priority: routine", high: "Priority: high", critical: "Priority: critical" };
const PROPS = { "": "Object: automatic", board: "Departure board", pass: "Ticket", suitcase: "Suitcase", keys: "Key rack", voucher: "Voucher", register: "Monitor", shelf: "Shelf", ticket: "Metro ticket", phone: "Phone", email: "Inbox", postit: "Sticky note", alerts: "Alert panel", message: "Message", dossier: "File", history: "History", dashboard: "Dashboard", log: "Server", memo: "Memo" };
const CHEST_FIELDS = { kind: "#c-kind", title: "#c-title", code: "#c-code", riddle: "#c-riddle", hint_first: "#c-hint1", hint_second: "#c-hint2", secret_title: "#c-secret-title", secret_text: "#c-secret" };
const MAX_CLUES = 3;

const locked = () => Boolean(mission.locked_reason);

function questionRow(q, index, count) {
  return `<li class="flex flex-wrap items-start gap-2 border-t border-(--line) pt-2" data-question="${q.id}">
    <div class="flex-1 min-w-56">
      <div class="flex gap-1.5 flex-wrap"><span class="tag">${TYPE[q.q_type]}</span><span class="tag">${q.points} pts</span>${q.competency ? `<span class="tag">${esc(q.competency)}</span>` : ""}</div>
      <p class="m-0 mt-1 whitespace-pre-line">${esc(q.prompt_text)}</p>
    </div>
    ${locked() ? "" : `<div class="flex gap-1">
      <button class="btn btn-sm" data-act="q-up" aria-label="Move question up" ${index === 0 ? "disabled" : ""}>↑</button>
      <button class="btn btn-sm" data-act="q-down" aria-label="Move question down" ${index === count - 1 ? "disabled" : ""}>↓</button>
      <button class="btn btn-sm" data-act="q-edit">Edit</button>
      <button class="btn btn-sm btn-danger" data-act="q-delete">Delete</button></div>`}
  </li>`;
}

function roomCard(room, index, count) {
  const total = room.questions.reduce((s, q) => s + q.points, 0);
  const free = room.questions.filter((q) => q.q_type === "free_text").reduce((s, q) => s + q.points, 0);
  return `<section class="card grid gap-3" data-room="${room.id}">
    <div class="flex flex-wrap justify-between gap-2">
      <h2 class="m-0 text-lg font-bold">Room ${index + 1}: ${esc(room.title)}</h2>
      ${locked() ? "" : `<div class="flex gap-1">
        <button class="btn btn-sm" data-act="r-up" aria-label="Move room up" ${index === 0 ? "disabled" : ""}>↑</button>
        <button class="btn btn-sm" data-act="r-down" aria-label="Move room down" ${index === count - 1 ? "disabled" : ""}>↓</button>
        <button class="btn btn-sm" data-act="r-edit">Edit</button>
        <button class="btn btn-sm btn-danger" data-act="r-delete">Delete</button></div>`}
    </div>
    <p class="m-0 muted text-sm whitespace-pre-line">${esc(room.narrative_story)}</p>
    <p class="m-0 text-sm">${plural(total, "point", "points")} (${total ? Math.round(100 * free / total) : 0}% written), pass mark ${room.passing_score_percent}%</p>
    ${room.clues.length || room.hint_text || room.chest ? `<div class="flex flex-wrap gap-1.5">${room.clues.map((c) => `<span class="tag">Evidence: ${esc(c.title)}</span>`).join("")}${room.chest ? `<span class="tag">Lock ${esc(room.chest.code)}: ${esc(room.chest.title)}</span>` : ""}${room.hint_text ? '<span class="tag">Has hints</span>' : ""}</div>` : ""}
    <ul class="grid gap-2 m-0 p-0 list-none">${room.questions.map((q, i) => questionRow(q, i, room.questions.length)).join("")}</ul>
    ${locked() ? "" : '<button class="btn btn-sm justify-self-start" data-act="q-new">Add question</button>'}
  </section>`;
}

function render() {
  const disabled = locked() ? "disabled" : "";
  $("#editor").innerHTML = `
    <h1 class="m-0 text-3xl font-bold wrap-any">${esc(mission.title)}</h1>
    ${draftNote()}
    ${locked() ? `<div class="note note-warn flex flex-wrap items-center justify-between gap-2"><span>${esc(mission.locked_reason)}</span><button class="btn btn-sm" data-act="duplicate">Duplicate mission</button></div>` : ""}
    <form id="mission-form" class="card grid gap-3">
      <div><label class="label" for="m-title">Title</label><input class="input" id="m-title" name="title" value="${esc(mission.title)}" required ${disabled}></div>
      <div><label class="label" for="m-desc">Description</label><textarea class="input min-h-20!" id="m-desc" name="description" ${disabled}>${esc(mission.description)}</textarea></div>
      <div class="grid sm:grid-cols-2 gap-3">
        <div><label class="label" for="m-cat">Category</label><select class="input" id="m-cat" name="category" ${disabled}>
          ${Object.entries(CATEGORY).map(([k, v]) => `<option value="${k}" ${k === mission.category ? "selected" : ""}>${v}</option>`).join("")}</select></div>
        <div><label class="label" for="m-min">Duration (minutes)</label><input class="input" id="m-min" name="estimated_minutes" type="number" min="1" max="240" value="${mission.estimated_minutes}" ${disabled}></div>
      </div>
      ${locked() ? "" : '<button class="btn justify-self-start">Save details</button>'}
    </form>
    ${mission.problems.length ? `<p class="m-0 note note-warn">Before launch: ${esc(mission.problems.join(" "))}</p>` : ""}
    ${mission.rooms.map((r, i) => roomCard(r, i, mission.rooms.length)).join("")}
    ${locked() ? "" : '<button class="btn btn-primary justify-self-start" data-act="r-new">Add room</button>'}`;
}

async function load() { mission = await api("/api/missions/" + missionId); render(); }

/* The note the assistant left for a freshly generated mission. */
function draftNote() {
  let draft = null;
  try { draft = JSON.parse(store.get("ce-draft-note") || "null"); } catch { /* ignored */ }
  if (!draft || draft.id !== mission.id) return "";
  const how = draft.source === "local" ? "from the local templates" : "with the AI model";
  return `<p class="m-0 note note-ok">${esc(draft.note || "")}Draft built ${how}. Check the questions, codes and rubrics before launch.</p>`;
}

/* ---------- rooms ---------- */
const options = (map, selected) => Object.entries(map).map(([k, v]) => `<option value="${k}" ${k === selected ? "selected" : ""}>${v}</option>`).join("");

function clueFields(clue, index) {
  const n = index + 1;
  return `<div class="card grid gap-2 p-3!" data-clue>
    <div class="flex flex-wrap gap-2">
      <select class="input w-48!" data-field="kind" aria-label="Type of evidence ${n}">${options(CLUE_KINDS, clue.kind)}</select>
      <select class="input w-48!" data-field="priority" aria-label="Priority of evidence ${n}">${options(PRIORITIES, clue.priority || "routine")}</select>
      <select class="input w-48!" data-field="prop" aria-label="Scene object for evidence ${n}">${options(PROPS, clue.prop || "")}</select>
      <input class="input flex-1 min-w-40" data-field="title" value="${esc(clue.title)}" maxlength="60" placeholder="Evidence name" aria-label="Name of evidence ${n}">
      <button type="button" class="btn btn-sm btn-danger" data-remove-clue>Remove evidence</button>
    </div>
    <textarea class="input min-h-24!" data-field="body" maxlength="1200" placeholder="Document content" aria-label="Content of evidence ${n}">${esc(clue.body)}</textarea>
    <details ${clue.back_text || clue.reveal_text ? "open" : ""}><summary class="cursor-pointer text-sm font-semibold">Back of the document and hidden detail</summary>
      <input class="input mt-2" data-field="back_label" value="${esc(clue.back_label)}" maxlength="60" placeholder="Flip button, e.g. Flip the ticket" aria-label="Flip button for evidence ${n}">
      <textarea class="input min-h-16! mt-2" data-field="back_text" maxlength="600" placeholder="What is written on the back" aria-label="Back text of evidence ${n}">${esc(clue.back_text)}</textarea>
      <input class="input mt-2" data-field="reveal_label" value="${esc(clue.reveal_label)}" maxlength="60" placeholder="Inspect button, e.g. Show the header" aria-label="Inspect button text for evidence ${n}">
      <textarea class="input min-h-16! mt-2" data-field="reveal_text" maxlength="800" placeholder="Shown after the tap; [[text]] appears in red" aria-label="Hidden detail of evidence ${n}">${esc(clue.reveal_text)}</textarea></details>
  </div>`;
}

const readClues = () => $$("[data-clue]").map((box) =>
  Object.fromEntries($$("[data-field]", box).map((el) => [el.dataset.field, el.value.trim()])));

function drawClues(clues) {
  $("#clues").innerHTML = clues.map(clueFields).join("");
  $("#add-clue").hidden = clues.length >= MAX_CLUES;
}

$("#add-clue").addEventListener("click", () => {
  drawClues([...readClues(), { kind: "note", prop: "", priority: "routine", title: "", body: "", back_label: "", back_text: "", reveal_label: "", reveal_text: "" }]);
  $("[data-clue]:last-child [data-field=title]").focus();
});

$("#clues").addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-clue]");
  if (!button) return;
  button.closest("[data-clue]").remove();
  drawClues(readClues());
});

function openRoom(room) {
  editingRoom = room?.id ?? null;
  $("#r-title").value = room?.title ?? "";
  $("#r-story").value = room?.narrative_story ?? "";
  $("#r-pass").value = room?.passing_score_percent ?? 60;
  $("#r-scene").value = room?.scene_key ?? "";
  $("#r-hint").value = room?.hint_text ?? "";
  $("#r-hint2").value = room?.hint_detail ?? "";
  drawClues(room?.clues ?? []);
  const chest = room?.chest;
  $("#c-on").checked = Boolean(chest);
  $("#chest-fields").hidden = !chest;
  for (const [key, selector] of Object.entries(CHEST_FIELDS)) $(selector).value = chest?.[key] ?? (key === "kind" ? "safe" : "");
  // Sections stay folded so the form is not overwhelming.
  $$("#room-form details.fold").forEach((fold) => { fold.open = false; });
  $("#room-dialog").showModal();
}

$("#c-on").addEventListener("change", (event) => { $("#chest-fields").hidden = !event.target.checked; });

/* null = room without a lock; undefined = incomplete data (the message has been shown). */
function readChest() {
  if (!$("#c-on").checked) return null;
  const chest = Object.fromEntries(Object.entries(CHEST_FIELDS).map(([key, selector]) => [key, $(selector).value.trim()]));
  if (!/^[0-9]{3,4}$/.test(chest.code)) { toast("The code has 3 or 4 digits.", "bad"); return undefined; }
  if (!chest.title || !chest.secret_title || !chest.secret_text) { toast("The lock needs a name and a secret file.", "bad"); return undefined; }
  return chest;
}

$("#room-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const data = Object.fromEntries(new FormData(event.target));
    data.passing_score_percent = Number(data.passing_score_percent);
    data.clues = readClues().filter((c) => c.title || c.body || c.reveal_text); // empty blocks are ignored
    if (data.clues.some((c) => !c.title || !c.body)) return toast("Every piece of evidence needs a name and content.", "bad");
    data.chest = readChest();
    if (data.chest === undefined) return;
    if (editingRoom) await api("/api/rooms/" + editingRoom, { method: "PUT", body: data });
    else await api(`/api/missions/${missionId}/rooms`, { method: "POST", body: data });
    $("#room-dialog").close();
    await load();
  });
});

/* ---------- options ---------- */
function optionRow(option, correct) {
  const tf = $("#q-type").value === "true_false";
  return `<div class="flex items-center gap-2" data-option>
    <input type="radio" name="correct" value="${esc(option.id)}" aria-label="Option ${esc(option.id)} is correct" ${option.id === correct ? "checked" : ""}>
    <b>${esc(option.id)}</b>
    <input class="input" data-text value="${esc(option.text)}" maxlength="400" aria-label="Text of option ${esc(option.id)}" ${tf ? "readonly" : ""}>
    ${tf ? "" : '<button type="button" class="btn btn-sm" data-remove-option aria-label="Remove option">×</button>'}
  </div>`;
}

const readOptions = () => $$("[data-option]").map((row, i) => ({ id: "ABCDEF"[i], text: $("[data-text]", row).value.trim(), was: $("[type=radio]", row).value, checked: $("[type=radio]", row).checked }));

function drawOptions(options, correct) {
  $("#options").innerHTML = options.map((o) => optionRow(o, correct)).join("");
  $("#add-option").hidden = $("#q-type").value !== "mcq" || options.length >= 6;
}

$("#add-option").addEventListener("click", () => {
  const rows = readOptions();
  const correct = rows.find((r) => r.checked)?.id;
  drawOptions([...rows, { id: "ABCDEF"[rows.length], text: "" }], correct);
});

$("#options").addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-option]");
  if (!button) return;
  button.closest("[data-option]").remove();
  const rows = readOptions(); // letters are recalculated after a removal
  drawOptions(rows, rows.find((r) => r.checked)?.id);
});

function syncType() {
  const type = $("#q-type").value;
  $("#objective").hidden = type === "free_text";
  $("#free").hidden = type !== "free_text";
}

$("#q-type").addEventListener("change", () => {
  syncType();
  const type = $("#q-type").value;
  if (type === "true_false") drawOptions([{ id: "A", text: "True" }, { id: "B", text: "False" }], "A");
  if (type === "mcq") drawOptions([{ id: "A", text: "" }, { id: "B", text: "" }, { id: "C", text: "" }, { id: "D", text: "" }], "A");
  if (type === "free_text" && $("#q-points").value === "10") $("#q-points").value = 20;
});

/* ---------- rubric ---------- */
function chips(list, kind, index) {
  return list.map((term, i) => `<span class="chip">${esc(term)}<button type="button" data-remove-term="${kind}:${index}:${i}" aria-label="Remove ${esc(term)}">×</button></span>`).join("");
}

const addTerm = (kind, index, placeholder) =>
  `<span class="inline-flex gap-1"><input class="input min-h-9! py-1! w-44!" data-new-term="${kind}:${index}" placeholder="${placeholder}" maxlength="80">
   <button type="button" class="btn btn-sm" data-add-term="${kind}:${index}">Add</button></span>`;

function drawRubric() {
  const box = $("#rubric");
  box.hidden = !rubric;
  if (!rubric) return;
  box.innerHTML = `
    <div class="grid sm:grid-cols-2 gap-3">
      <div><label class="label" for="rb-min">Minimum word count</label><input class="input" id="rb-min" type="number" min="0" max="300" value="${rubric.min_words}"></div>
      <div><label class="label" for="rb-struct">Structure weight (%)</label><input class="input" id="rb-struct" type="number" min="0" max="60" value="${rubric.structure_weight_percent}"></div>
    </div>
    <fieldset class="border-0 p-0 m-0 grid gap-2"><legend class="label">Required structure</legend>
      ${rubric.required_structure.map((s, i) => `<div class="card grid gap-2 p-3!">
        <label class="flex gap-2 font-semibold"><input type="checkbox" data-toggle="required_structure:${i}" ${s.enabled ? "checked" : ""}>${esc(s.label)}</label>
        <div class="flex flex-wrap gap-1.5">${chips(s.terms, "required_structure", i)}${addTerm("required_structure", i, "another term")}</div></div>`).join("") || '<p class="m-0 muted text-sm">Minimum word count only.</p>'}
    </fieldset>
    <fieldset class="border-0 p-0 m-0 grid gap-2"><legend class="label">Key concepts (any one alias earns the points)</legend>
      ${rubric.keywords_with_aliases.map((c, i) => `<div class="card grid gap-2 p-3!">
        <div class="flex items-center gap-2"><input type="checkbox" data-toggle="keywords_with_aliases:${i}" aria-label="Enable concept" ${c.enabled ? "checked" : ""}>
          <input class="input" data-concept="${i}" value="${esc(c.concept)}" aria-label="Concept name">
          <input class="input w-24!" data-weight="${i}" type="number" min="1" max="100" step="0.5" value="${c.weight}" aria-label="Weight"></div>
        <div class="flex flex-wrap gap-1.5">${chips(c.terms, "keywords_with_aliases", i)}${addTerm("keywords_with_aliases", i, "new alias")}</div></div>`).join("")}
      <button type="button" class="btn btn-sm justify-self-start" id="add-concept">Add concept</button>
    </fieldset>
    <fieldset class="border-0 p-0 m-0"><legend class="label">Tone traps (cost points)</legend>
      <div class="flex flex-wrap gap-1.5">
        ${rubric.negative_keywords.map((n, i) => `<span class="chip"><input type="checkbox" data-toggle="negative_keywords:${i}" aria-label="Enable" ${n.enabled ? "checked" : ""}>${esc(n.term)}<button type="button" data-remove-trap="${i}" aria-label="Remove ${esc(n.term)}">×</button></span>`).join("")}
        ${addTerm("negative_keywords", 0, "banned phrase")}
      </div></fieldset>
    <details class="card p-3!"><summary class="cursor-pointer font-semibold">Test the rubric on an answer</summary>
      <textarea class="input mt-2" id="rb-sample" placeholder="Write what a player might answer…"></textarea>
      <button type="button" class="btn btn-sm mt-2" id="rb-test">Score it</button>
      <div id="rb-result" class="mt-2"></div></details>`;
}

/* Reads the values edited in place before any redraw or save. */
function syncRubric() {
  if (!rubric || !$("#rb-min")) return;
  rubric.min_words = Number($("#rb-min").value) || 0;
  rubric.structure_weight_percent = Number($("#rb-struct").value) || 0;
  $$("[data-concept]").forEach((el) => { rubric.keywords_with_aliases[el.dataset.concept].concept = el.value.trim() || "Concept"; });
  $$("[data-weight]").forEach((el) => { rubric.keywords_with_aliases[el.dataset.weight].weight = Number(el.value) || 1; });
  $$("[data-toggle]").forEach((el) => { const [list, i] = el.dataset.toggle.split(":"); rubric[list][i].enabled = el.checked; });
  rubric.ideal_answer = $("#q-ideal").value.trim();
  rubric.channel_title = $("#q-console").value.trim();
}

/* A concept without aliases cannot be graded: drop it on save. */
const cleanRubric = () => ({ ...rubric, keywords_with_aliases: rubric.keywords_with_aliases.filter((c) => c.terms.length) });

function redraw(change) {
  syncRubric();
  const open = $("#rubric details")?.open;
  const sample = $("#rb-sample")?.value;
  change();
  drawRubric();
  if (open) $("#rubric details").open = true;
  if (sample) $("#rb-sample").value = sample;
}

function addFromInput(key) {
  const input = $(`[data-new-term="${key}"]`);
  const value = input.value.trim();
  if (!value) return;
  const [list, index] = key.split(":");
  redraw(() => {
    if (list === "negative_keywords") rubric.negative_keywords.push({ term: value, penalty_percent: 15, warning: "", enabled: true });
    else rubric[list][index].terms.push(value);
  });
  $(`[data-new-term="${key}"]`).focus();
}

$("#rubric").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && event.target.dataset.newTerm) { event.preventDefault(); addFromInput(event.target.dataset.newTerm); }
});

$("#rubric").addEventListener("click", (event) => {
  const data = event.target.closest("button")?.dataset;
  if (!data) return;
  if (data.addTerm) addFromInput(data.addTerm);
  if (data.removeTerm) {
    const [list, index, term] = data.removeTerm.split(":");
    redraw(() => rubric[list][index].terms.splice(term, 1));
  }
  if (data.removeTrap) redraw(() => rubric.negative_keywords.splice(data.removeTrap, 1));
  if (event.target.id === "add-concept") {
    redraw(() => rubric.keywords_with_aliases.push({ concept: "New concept", terms: [], weight: 20, enabled: true }));
  }
  if (event.target.id === "rb-test") {
    syncRubric();
    busy(event.target, async () => {
      const answer = $("#rb-sample").value;
      const result = await api("/api/rubric/preview", { method: "POST", body: { rubric: cleanRubric(), answer, points: Number($("#q-points").value) } });
      $("#rb-result").innerHTML = `<p class="font-bold">${formatScore(result.score)} of ${plural(result.max_score, "point", "points")}</p>` + feedbackHTML({ feedback: result }, { author: true });
    });
  }
});

$("#generate").addEventListener("click", (event) => {
  const prompt_text = $("#q-prompt").value.trim();
  const ideal_answer = $("#q-ideal").value.trim();
  if (prompt_text.length < 5 || ideal_answer.length < 10) return toast("Write the task and an ideal answer first.", "bad");
  busy(event.target, async () => {
    event.target.textContent = "Generating…";
    try {
      const result = await api("/api/rubric/generate", { method: "POST", body: { prompt_text, ideal_answer } });
      rubric = result.rubric;
      drawRubric();
      $("#generator-note").hidden = false;
      $("#generator-note").textContent = result.note || `Rubric built with ${result.source === "gemini" ? "Gemini" : "OpenAI"}. Check the ticks, then save.`;
    } finally {
      event.target.textContent = "Auto-build rubric (AI)";
    }
  });
});

/* ---------- questions ---------- */
function openQuestion(roomId, question) {
  editingQuestion = { roomId, id: question?.id ?? null };
  $("#q-type").value = question?.q_type ?? "mcq";
  $("#q-points").value = question?.points ?? 10;
  $("#q-comp").value = question?.competency ?? "";
  $("#q-prompt").value = question?.prompt_text ?? "";
  $("#q-expl").value = question?.explanation ?? "";
  rubric = question?.rubric ? structuredClone(question.rubric) : null;
  $("#q-ideal").value = rubric?.ideal_answer ?? "";
  $("#q-console").value = rubric?.channel_title ?? "";
  $("#generator-note").hidden = true;
  syncType();
  drawOptions(question?.options ?? [{ id: "A", text: "" }, { id: "B", text: "" }, { id: "C", text: "" }, { id: "D", text: "" }], question?.correct_option_id ?? "A");
  drawRubric();
  $("#question-dialog").showModal();
}

$("#question-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const type = $("#q-type").value;
  const body = {
    q_type: type,
    prompt_text: $("#q-prompt").value,
    points: Number($("#q-points").value),
    competency: $("#q-comp").value,
    explanation: $("#q-expl").value,
  };
  if (type === "free_text") {
    syncRubric();
    if (!rubric) return toast("Build the rubric before saving.", "bad");
    body.rubric = cleanRubric();
  } else {
    const rows = readOptions();
    if (rows.some((r) => !r.text)) return toast("Fill in the text of every option.", "bad");
    body.options = rows.map(({ id, text }) => ({ id, text }));
    body.correct_option_id = rows.find((r) => r.checked)?.id ?? null;
  }
  busy(event.submitter, async () => {
    const { roomId, id } = editingQuestion;
    if (id) await api("/api/questions/" + id, { method: "PUT", body });
    else await api(`/api/rooms/${roomId}/questions`, { method: "POST", body });
    $("#question-dialog").close();
    await load();
  });
});

/* ---------- actions ---------- */
$$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

$("#editor").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const data = Object.fromEntries(new FormData(event.target));
    data.estimated_minutes = Number(data.estimated_minutes);
    await api("/api/missions/" + missionId, { method: "PUT", body: data });
    await load();
    toast("Details saved.");
  });
});

$("#editor").addEventListener("click", (event) => {
  const button = event.target.closest("[data-act]");
  if (!button) return;
  const roomId = Number(button.closest("[data-room]")?.dataset.room);
  const room = mission.rooms.find((r) => r.id === roomId);
  const questionId = Number(button.closest("[data-question]")?.dataset.question);
  const question = room?.questions.find((q) => q.id === questionId);
  const call = (path, options) => busy(button, async () => { await api(path, options); await load(); });
  const actions = {
    "duplicate": () => busy(button, async () => { const c = await api(`/api/missions/${missionId}/duplicate`, { method: "POST" }); location.href = "/missions/" + c.id; }),
    "r-new": () => openRoom(null),
    "r-edit": () => openRoom(room),
    "r-up": () => call(`/api/rooms/${roomId}/move`, { method: "POST", body: { direction: "up" } }),
    "r-down": () => call(`/api/rooms/${roomId}/move`, { method: "POST", body: { direction: "down" } }),
    "r-delete": () => confirm("Delete the room and its questions?") && call("/api/rooms/" + roomId, { method: "DELETE" }),
    "q-new": () => openQuestion(roomId, null),
    "q-edit": () => openQuestion(roomId, question),
    "q-up": () => call(`/api/questions/${questionId}/move`, { method: "POST", body: { direction: "up" } }),
    "q-down": () => call(`/api/questions/${questionId}/move`, { method: "POST", body: { direction: "down" } }),
    "q-delete": () => confirm("Delete the question?") && call("/api/questions/" + questionId, { method: "DELETE" }),
  };
  actions[button.dataset.act]?.();
});

load().catch((error) => { $("#editor").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`; });
