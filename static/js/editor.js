"use strict";

const missionId = Number($("#editor").dataset.mission);
const TYPE = { mcq: "Grilă", true_false: "Adevărat / Fals", free_text: "Răspuns liber" };
let mission = null;
let editingRoom = null;      // id sau null (cameră nouă)
let editingQuestion = null;  // {roomId, id}
let rubric = null;
const CLUE_KINDS = { note: "Notiță", email: "Email", message: "Mesaj", policy: "Politică / SLA", boarding_pass: "Bilet / boarding pass", voucher: "Voucher / ofertă", tag: "Etichetă", board: "Panou / ecran", log: "Jurnal (log)" };
const PROPS = { "": "Obiect: automat", board: "Panou afișaj", pass: "Bilet", suitcase: "Valiză", keys: "Panou cu chei", voucher: "Voucher", register: "Monitor", shelf: "Raft", ticket: "Bilet de metrou", phone: "Telefon", email: "Inbox", postit: "Post-it", alerts: "Panou alerte", message: "Mesaj", dossier: "Dosar", history: "Istoric", dashboard: "Dashboard", log: "Server", memo: "Memo" };
const CHEST_FIELDS = { kind: "#c-kind", title: "#c-title", code: "#c-code", riddle: "#c-riddle", hint_first: "#c-hint1", hint_second: "#c-hint2", secret_title: "#c-secret-title", secret_text: "#c-secret" };
const MAX_CLUES = 3;

const locked = () => Boolean(mission.locked_reason);

function questionRow(q, index, count) {
  return `<li class="flex flex-wrap items-start gap-2 border-t border-(--line) pt-2" data-question="${q.id}">
    <div class="flex-1 min-w-56">
      <div class="flex gap-1.5 flex-wrap"><span class="tag">${TYPE[q.q_type]}</span><span class="tag">${q.points} p</span>${q.competency ? `<span class="tag">${esc(q.competency)}</span>` : ""}</div>
      <p class="m-0 mt-1 whitespace-pre-line">${esc(q.prompt_text)}</p>
    </div>
    ${locked() ? "" : `<div class="flex gap-1">
      <button class="btn btn-sm" data-act="q-up" aria-label="Mută întrebarea mai sus" ${index === 0 ? "disabled" : ""}>↑</button>
      <button class="btn btn-sm" data-act="q-down" aria-label="Mută întrebarea mai jos" ${index === count - 1 ? "disabled" : ""}>↓</button>
      <button class="btn btn-sm" data-act="q-edit">Editează</button>
      <button class="btn btn-sm btn-danger" data-act="q-delete">Șterge</button></div>`}
  </li>`;
}

function roomCard(room, index, count) {
  const total = room.questions.reduce((s, q) => s + q.points, 0);
  const free = room.questions.filter((q) => q.q_type === "free_text").reduce((s, q) => s + q.points, 0);
  return `<section class="card grid gap-3" data-room="${room.id}">
    <div class="flex flex-wrap justify-between gap-2">
      <h2 class="m-0 text-lg font-extrabold">Camera ${index + 1}: ${esc(room.title)}</h2>
      ${locked() ? "" : `<div class="flex gap-1">
        <button class="btn btn-sm" data-act="r-up" aria-label="Mută camera mai sus" ${index === 0 ? "disabled" : ""}>↑</button>
        <button class="btn btn-sm" data-act="r-down" aria-label="Mută camera mai jos" ${index === count - 1 ? "disabled" : ""}>↓</button>
        <button class="btn btn-sm" data-act="r-edit">Editează</button>
        <button class="btn btn-sm btn-danger" data-act="r-delete">Șterge</button></div>`}
    </div>
    <p class="m-0 muted text-sm whitespace-pre-line">${esc(room.narrative_story)}</p>
    <p class="m-0 text-sm">${plural(total, "punct", "puncte")} (${total ? Math.round(100 * free / total) : 0}% răspuns liber), prag ${room.passing_score_percent}%</p>
    ${room.clues.length || room.hint_text || room.chest ? `<div class="flex flex-wrap gap-1.5">${room.clues.map((c) => `<span class="tag">Probă: ${esc(c.title)}</span>`).join("")}${room.chest ? `<span class="tag">Cufăr ${esc(room.chest.code)}: ${esc(room.chest.title)}</span>` : ""}${room.hint_text ? '<span class="tag">Are indiciu</span>' : ""}</div>` : ""}
    <ul class="grid gap-2 m-0 p-0 list-none">${room.questions.map((q, i) => questionRow(q, i, room.questions.length)).join("")}</ul>
    ${locked() ? "" : '<button class="btn btn-sm justify-self-start" data-act="q-new">Adaugă întrebare</button>'}
  </section>`;
}

function render() {
  const disabled = locked() ? "disabled" : "";
  $("#editor").innerHTML = `
    <h1 class="m-0 text-3xl font-extrabold wrap-any">${esc(mission.title)}</h1>
    ${draftNote()}
    ${locked() ? `<div class="note note-warn flex flex-wrap items-center justify-between gap-2"><span>${esc(mission.locked_reason)}</span><button class="btn btn-sm" data-act="duplicate">Duplică misiunea</button></div>` : ""}
    <form id="mission-form" class="card grid gap-3">
      <div><label class="label" for="m-title">Titlu</label><input class="input" id="m-title" name="title" value="${esc(mission.title)}" required ${disabled}></div>
      <div><label class="label" for="m-desc">Descriere</label><textarea class="input min-h-20!" id="m-desc" name="description" ${disabled}>${esc(mission.description)}</textarea></div>
      <div class="grid sm:grid-cols-2 gap-3">
        <div><label class="label" for="m-cat">Categorie</label><select class="input" id="m-cat" name="category" ${disabled}>
          ${Object.entries(CATEGORY).map(([k, v]) => `<option value="${k}" ${k === mission.category ? "selected" : ""}>${v}</option>`).join("")}</select></div>
        <div><label class="label" for="m-min">Durată (minute)</label><input class="input" id="m-min" name="estimated_minutes" type="number" min="1" max="240" value="${mission.estimated_minutes}" ${disabled}></div>
      </div>
      ${locked() ? "" : '<button class="btn justify-self-start">Salvează detaliile</button>'}
    </form>
    ${mission.problems.length ? `<p class="m-0 note note-warn">Înainte de lansare: ${esc(mission.problems.join(" "))}</p>` : ""}
    ${mission.rooms.map((r, i) => roomCard(r, i, mission.rooms.length)).join("")}
    ${locked() ? "" : '<button class="btn btn-primary justify-self-start" data-act="r-new">Adaugă cameră</button>'}`;
}

async function load() { mission = await api("/api/missions/" + missionId); render(); }

/* Mesajul lăsat de asistent pentru misiunea abia generată. */
function draftNote() {
  let draft = null;
  try { draft = JSON.parse(store.get("ce-draft-note") || "null"); } catch { /* ignorat */ }
  if (!draft || draft.id !== mission.id) return "";
  const how = draft.source === "local" ? "din șabloanele locale" : "cu ajutorul modelului AI";
  return `<p class="m-0 note note-ok">${esc(draft.note || "")}Schiță creată ${how}. Verifică întrebările, cifrurile și baremele înainte de lansare.</p>`;
}

/* ---------- camere ---------- */
const options = (map, selected) => Object.entries(map).map(([k, v]) => `<option value="${k}" ${k === selected ? "selected" : ""}>${v}</option>`).join("");

function clueFields(clue, index) {
  const n = index + 1;
  return `<div class="card grid gap-2 p-3!" data-clue>
    <div class="flex flex-wrap gap-2">
      <select class="input w-48!" data-field="kind" aria-label="Tipul probei ${n}">${options(CLUE_KINDS, clue.kind)}</select>
      <select class="input w-48!" data-field="prop" aria-label="Obiectul din scenă pentru proba ${n}">${options(PROPS, clue.prop || "")}</select>
      <input class="input flex-1 min-w-40" data-field="title" value="${esc(clue.title)}" maxlength="60" placeholder="Numele probei" aria-label="Numele probei ${n}">
      <button type="button" class="btn btn-sm btn-danger" data-remove-clue>Șterge proba</button>
    </div>
    <textarea class="input min-h-24!" data-field="body" maxlength="1200" placeholder="Conținutul documentului" aria-label="Conținutul probei ${n}">${esc(clue.body)}</textarea>
    <details ${clue.back_text || clue.reveal_text ? "open" : ""}><summary class="cursor-pointer text-sm font-semibold">Spatele documentului și detaliul ascuns</summary>
      <input class="input mt-2" data-field="back_label" value="${esc(clue.back_label)}" maxlength="60" placeholder="Butonul de întoarcere, ex. Întoarce biletul" aria-label="Butonul de întoarcere pentru proba ${n}">
      <textarea class="input min-h-16! mt-2" data-field="back_text" maxlength="600" placeholder="Ce scrie pe spate" aria-label="Textul de pe spatele probei ${n}">${esc(clue.back_text)}</textarea>
      <input class="input mt-2" data-field="reveal_label" value="${esc(clue.reveal_label)}" maxlength="60" placeholder="Butonul de inspecție, ex. Arată antetul" aria-label="Textul butonului pentru proba ${n}">
      <textarea class="input min-h-16! mt-2" data-field="reveal_text" maxlength="800" placeholder="Ce se vede după apăsare; [[text]] apare cu roșu" aria-label="Detaliul ascuns al probei ${n}">${esc(clue.reveal_text)}</textarea></details>
  </div>`;
}

const readClues = () => $$("[data-clue]").map((box) =>
  Object.fromEntries($$("[data-field]", box).map((el) => [el.dataset.field, el.value.trim()])));

function drawClues(clues) {
  $("#clues").innerHTML = clues.map(clueFields).join("");
  $("#add-clue").hidden = clues.length >= MAX_CLUES;
}

$("#add-clue").addEventListener("click", () => {
  drawClues([...readClues(), { kind: "note", prop: "", title: "", body: "", back_label: "", back_text: "", reveal_label: "", reveal_text: "" }]);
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
  // Secțiunile rămân pliate, ca formularul să nu fie încărcat.
  $$("#room-form details.fold").forEach((fold) => { fold.open = false; });
  $("#room-dialog").showModal();
}

$("#c-on").addEventListener("change", (event) => { $("#chest-fields").hidden = !event.target.checked; });

/* null = cameră fără cufăr; undefined = date incomplete (mesajul a fost deja afișat). */
function readChest() {
  if (!$("#c-on").checked) return null;
  const chest = Object.fromEntries(Object.entries(CHEST_FIELDS).map(([key, selector]) => [key, $(selector).value.trim()]));
  if (!/^[0-9]{3,4}$/.test(chest.code)) { toast("Cifrul are 3 sau 4 cifre.", "bad"); return undefined; }
  if (!chest.title || !chest.secret_title || !chest.secret_text) { toast("Cufărul are nevoie de nume și de o probă secretă.", "bad"); return undefined; }
  return chest;
}

$("#room-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const data = Object.fromEntries(new FormData(event.target));
    data.passing_score_percent = Number(data.passing_score_percent);
    data.clues = readClues().filter((c) => c.title || c.body || c.reveal_text); // blocurile goale se ignoră
    if (data.clues.some((c) => !c.title || !c.body)) return toast("Fiecare probă are nevoie de nume și conținut.", "bad");
    data.chest = readChest();
    if (data.chest === undefined) return;
    if (editingRoom) await api("/api/rooms/" + editingRoom, { method: "PUT", body: data });
    else await api(`/api/missions/${missionId}/rooms`, { method: "POST", body: data });
    $("#room-dialog").close();
    await load();
  });
});

/* ---------- variante ---------- */
function optionRow(option, correct) {
  const tf = $("#q-type").value === "true_false";
  return `<div class="flex items-center gap-2" data-option>
    <input type="radio" name="correct" value="${esc(option.id)}" aria-label="Varianta ${esc(option.id)} este corectă" ${option.id === correct ? "checked" : ""}>
    <b>${esc(option.id)}</b>
    <input class="input" data-text value="${esc(option.text)}" maxlength="400" aria-label="Text varianta ${esc(option.id)}" ${tf ? "readonly" : ""}>
    ${tf ? "" : '<button type="button" class="btn btn-sm" data-remove-option aria-label="Șterge varianta">×</button>'}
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
  const rows = readOptions(); // literele se recalculează după ștergere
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
  if (type === "true_false") drawOptions([{ id: "A", text: "Adevărat" }, { id: "B", text: "Fals" }], "A");
  if (type === "mcq") drawOptions([{ id: "A", text: "" }, { id: "B", text: "" }, { id: "C", text: "" }, { id: "D", text: "" }], "A");
  if (type === "free_text" && $("#q-points").value === "10") $("#q-points").value = 20;
});

/* ---------- barem ---------- */
function chips(list, kind, index) {
  return list.map((term, i) => `<span class="chip">${esc(term)}<button type="button" data-remove-term="${kind}:${index}:${i}" aria-label="Șterge ${esc(term)}">×</button></span>`).join("");
}

const addTerm = (kind, index, placeholder) =>
  `<span class="inline-flex gap-1"><input class="input min-h-9! py-1! w-44!" data-new-term="${kind}:${index}" placeholder="${placeholder}" maxlength="80">
   <button type="button" class="btn btn-sm" data-add-term="${kind}:${index}">Adaugă</button></span>`;

function drawRubric() {
  const box = $("#rubric");
  box.hidden = !rubric;
  if (!rubric) return;
  box.innerHTML = `
    <div class="grid sm:grid-cols-2 gap-3">
      <div><label class="label" for="rb-min">Număr minim de cuvinte</label><input class="input" id="rb-min" type="number" min="0" max="300" value="${rubric.min_words}"></div>
      <div><label class="label" for="rb-struct">Pondere structură (%)</label><input class="input" id="rb-struct" type="number" min="0" max="60" value="${rubric.structure_weight_percent}"></div>
    </div>
    <fieldset class="border-0 p-0 m-0 grid gap-2"><legend class="label">Structură cerută</legend>
      ${rubric.required_structure.map((s, i) => `<div class="card grid gap-2 p-3!">
        <label class="flex gap-2 font-semibold"><input type="checkbox" data-toggle="required_structure:${i}" ${s.enabled ? "checked" : ""}>${esc(s.label)}</label>
        <div class="flex flex-wrap gap-1.5">${chips(s.terms, "required_structure", i)}${addTerm("required_structure", i, "alt termen")}</div></div>`).join("") || '<p class="m-0 muted text-sm">Doar numărul minim de cuvinte.</p>'}
    </fieldset>
    <fieldset class="border-0 p-0 m-0 grid gap-2"><legend class="label">Concepte-cheie (un singur alias găsit dă punctele)</legend>
      ${rubric.keywords_with_aliases.map((c, i) => `<div class="card grid gap-2 p-3!">
        <div class="flex items-center gap-2"><input type="checkbox" data-toggle="keywords_with_aliases:${i}" aria-label="Activează conceptul" ${c.enabled ? "checked" : ""}>
          <input class="input" data-concept="${i}" value="${esc(c.concept)}" aria-label="Numele conceptului">
          <input class="input w-24!" data-weight="${i}" type="number" min="1" max="100" step="0.5" value="${c.weight}" aria-label="Pondere"></div>
        <div class="flex flex-wrap gap-1.5">${chips(c.terms, "keywords_with_aliases", i)}${addTerm("keywords_with_aliases", i, "alias nou")}</div></div>`).join("")}
      <button type="button" class="btn btn-sm justify-self-start" id="add-concept">Adaugă concept</button>
    </fieldset>
    <fieldset class="border-0 p-0 m-0"><legend class="label">Capcane de ton (scad puncte)</legend>
      <div class="flex flex-wrap gap-1.5">
        ${rubric.negative_keywords.map((n, i) => `<span class="chip"><input type="checkbox" data-toggle="negative_keywords:${i}" aria-label="Activează" ${n.enabled ? "checked" : ""}>${esc(n.term)}<button type="button" data-remove-trap="${i}" aria-label="Șterge ${esc(n.term)}">×</button></span>`).join("")}
        ${addTerm("negative_keywords", 0, "expresie interzisă")}
      </div></fieldset>
    <details class="card p-3!"><summary class="cursor-pointer font-semibold">Testează baremul pe un răspuns</summary>
      <textarea class="input mt-2" id="rb-sample" placeholder="Scrie ce ar putea răspunde un jucător…"></textarea>
      <button type="button" class="btn btn-sm mt-2" id="rb-test">Calculează scorul</button>
      <div id="rb-result" class="mt-2"></div></details>`;
}

/* Citește valorile editate direct în câmpuri, înainte de orice redesenare sau salvare. */
function syncRubric() {
  if (!rubric || !$("#rb-min")) return;
  rubric.min_words = Number($("#rb-min").value) || 0;
  rubric.structure_weight_percent = Number($("#rb-struct").value) || 0;
  $$("[data-concept]").forEach((el) => { rubric.keywords_with_aliases[el.dataset.concept].concept = el.value.trim() || "Concept"; });
  $$("[data-weight]").forEach((el) => { rubric.keywords_with_aliases[el.dataset.weight].weight = Number(el.value) || 1; });
  $$("[data-toggle]").forEach((el) => { const [list, i] = el.dataset.toggle.split(":"); rubric[list][i].enabled = el.checked; });
  rubric.ideal_answer = $("#q-ideal").value.trim();
  rubric.channel_title = $("#q-console").value.trim();
  if ($("#q-lang").value !== "auto") rubric.language = $("#q-lang").value;
}

/* Un concept fără aliasuri nu poate fi evaluat: îl scoatem la salvare. */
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
    redraw(() => rubric.keywords_with_aliases.push({ concept: "Concept nou", terms: [], weight: 20, enabled: true }));
  }
  if (event.target.id === "rb-test") {
    syncRubric();
    busy(event.target, async () => {
      const answer = $("#rb-sample").value;
      const result = await api("/api/rubric/preview", { method: "POST", body: { rubric: cleanRubric(), answer, points: Number($("#q-points").value) } });
      $("#rb-result").innerHTML = `<p class="font-extrabold">${formatScore(result.score)} din ${plural(result.max_score, "punct", "puncte")}</p>` + feedbackHTML({ feedback: result }, { author: true });
    });
  }
});

$("#generate").addEventListener("click", (event) => {
  const prompt_text = $("#q-prompt").value.trim();
  const ideal_answer = $("#q-ideal").value.trim();
  if (prompt_text.length < 5 || ideal_answer.length < 10) return toast("Scrie mai întâi cerința și un răspuns ideal.", "bad");
  busy(event.target, async () => {
    event.target.textContent = "Se generează…";
    try {
      const result = await api("/api/rubric/generate", { method: "POST", body: { prompt_text, ideal_answer, language: $("#q-lang").value } });
      rubric = result.rubric;
      drawRubric();
      $("#generator-note").hidden = false;
      $("#generator-note").textContent = result.note || `Barem creat cu ${result.source === "gemini" ? "Gemini" : "OpenAI"}. Verifică bifele, apoi salvează.`;
    } finally {
      event.target.textContent = "Generează Barem Automat (AI)";
    }
  });
});

/* ---------- întrebări ---------- */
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
  $("#q-lang").value = rubric?.language ?? "auto";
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
    if (!rubric) return toast("Generează baremul înainte să salvezi.", "bad");
    body.rubric = cleanRubric();
  } else {
    const rows = readOptions();
    if (rows.some((r) => !r.text)) return toast("Completează textul fiecărei variante.", "bad");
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

/* ---------- acțiuni ---------- */
$$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

$("#editor").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const data = Object.fromEntries(new FormData(event.target));
    data.estimated_minutes = Number(data.estimated_minutes);
    await api("/api/missions/" + missionId, { method: "PUT", body: data });
    await load();
    toast("Detaliile au fost salvate.");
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
    "duplicate": () => busy(button, async () => { const c = await api(`/api/missions/${missionId}/duplicate`, { method: "POST" }); location.href = "/misiuni/" + c.id; }),
    "r-new": () => openRoom(null),
    "r-edit": () => openRoom(room),
    "r-up": () => call(`/api/rooms/${roomId}/move`, { method: "POST", body: { direction: "up" } }),
    "r-down": () => call(`/api/rooms/${roomId}/move`, { method: "POST", body: { direction: "down" } }),
    "r-delete": () => confirm("Ștergi camera și întrebările ei?") && call("/api/rooms/" + roomId, { method: "DELETE" }),
    "q-new": () => openQuestion(roomId, null),
    "q-edit": () => openQuestion(roomId, question),
    "q-up": () => call(`/api/questions/${questionId}/move`, { method: "POST", body: { direction: "up" } }),
    "q-down": () => call(`/api/questions/${questionId}/move`, { method: "POST", body: { direction: "down" } }),
    "q-delete": () => confirm("Ștergi întrebarea?") && call("/api/questions/" + questionId, { method: "DELETE" }),
  };
  actions[button.dataset.act]?.();
});

load().catch((error) => { $("#editor").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`; });
