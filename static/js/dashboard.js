"use strict";

let missions = [];
let filter = "";
let launching = null;

function card(m) {
  const ready = m.problems.length === 0;
  return `<article class="card flex flex-col gap-3" data-id="${m.id}">
    <div class="flex flex-wrap gap-1.5">
      <span class="tag ${m.category === "education" ? "tag-warn" : "tag-bad"}">${CATEGORY[m.category]}</span>
      ${m.is_template ? '<span class="tag">Șablon</span>' : ""}
    </div>
    <h2 class="m-0 text-lg font-extrabold">${esc(m.title)}</h2>
    <p class="m-0 muted text-sm">${esc(m.description)}</p>
    <p class="m-0 text-sm">${plural(m.room_count, "cameră", "camere")}, ${plural(m.question_count, "întrebare", "întrebări")}, circa ${m.estimated_minutes} min, ${plural(m.session_count, "sesiune", "sesiuni")}</p>
    ${ready ? "" : `<p class="m-0 note note-warn text-sm">${esc(m.problems.join(" "))}</p>`}
    <div class="flex flex-wrap gap-2 mt-auto">
      <button class="btn btn-sm btn-primary" data-act="launch" ${ready ? "" : "disabled"}>Lansează</button>
      <a class="btn btn-sm" href="/misiuni/${m.id}">${m.is_owner ? "Editează" : "Vezi conținutul"}</a>
      <button class="btn btn-sm" data-act="duplicate">Duplică</button>
      <a class="btn btn-sm" href="/api/missions/${m.id}/export" download>Exportă JSON</a>
      ${m.is_owner && m.session_count === 0 ? '<button class="btn btn-sm btn-danger" data-act="delete">Șterge</button>' : ""}
    </div>
  </article>`;
}

function render() {
  const visible = missions.filter((m) => !filter || m.category === filter);
  $("#missions").innerHTML = visible.length ? visible.map(card).join("")
    : '<p class="card muted">Nu ai încă misiuni aici. Creează una sau duplică un șablon.</p>';
}

async function load() { missions = await api("/api/missions"); render(); }

$$("[data-filter]").forEach((button) => button.addEventListener("click", () => {
  filter = button.dataset.filter;
  $$("[data-filter]").forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
  render();
}));

$$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
$("#new-mission").addEventListener("click", () => $("#create").showModal());

$("#missions").addEventListener("click", (event) => {
  const button = event.target.closest("[data-act]");
  if (!button) return;
  const id = Number(button.closest("[data-id]").dataset.id);
  const mission = missions.find((m) => m.id === id);
  if (button.dataset.act === "launch") {
    launching = id;
    $("#launch-title").textContent = mission.title;
    $("#launch").showModal();
  } else if (button.dataset.act === "duplicate") {
    busy(button, async () => {
      const copy = await api(`/api/missions/${id}/duplicate`, { method: "POST" });
      location.href = "/misiuni/" + copy.id;
    });
  } else if (confirm(`Ștergi definitiv misiunea „${mission.title}”?`)) {
    busy(button, async () => { await api(`/api/missions/${id}`, { method: "DELETE" }); await load(); });
  }
});

$("#launch-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const session = await api("/api/sessions", {
      method: "POST",
      body: { mission_id: launching, identity_mode: new FormData(event.target).get("identity_mode") },
    });
    location.href = "/sesiuni/" + session.id;
  });
});

$("#create-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const data = Object.fromEntries(new FormData(event.target));
    data.estimated_minutes = Number(data.estimated_minutes);
    const created = await api("/api/missions", { method: "POST", body: data });
    location.href = "/misiuni/" + created.id;
  });
});

/* ---------- import ---------- */
const MAX_FILE = 500 * 1024;

function importFailed(message) {
  $("#import-error").textContent = message;
  $("#import-error").hidden = false;
  $("#import-error").scrollIntoView({ block: "nearest" });
}

$("#import-mission").addEventListener("click", () => $("#import-file").click());
$("#import-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  event.target.value = ""; // același fișier poate fi ales din nou după corectare
  if (!file) return;
  $("#import-error").hidden = true;
  if (file.size > MAX_FILE) return importFailed("Fișierul e prea mare (cel mult 500 KB).");
  const text = await file.text();
  try { JSON.parse(text); }
  catch { return importFailed(`„${file.name}” nu este un fișier JSON valid. Exportă din nou misiunea sau verifică fișierul.`); }
  const button = $("#import-mission");
  button.disabled = true;
  try {
    const created = await api("/api/missions/import", { method: "POST", body: text });
    await load();
    toast(`Misiunea „${created.title}” a fost importată.`);
  } catch (error) {
    importFailed(error.message);
  } finally {
    button.disabled = false;
  }
});

/* ---------- asistent ---------- */
$("#open-wizard").addEventListener("click", () => $("#wizard").showModal());
$("#wizard-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const button = $("#wizard-go");
  const label = button.textContent;
  button.textContent = "Se generează…";
  busy(button, async () => {
    const created = await api("/api/missions/wizard", { method: "POST", body: Object.fromEntries(new FormData(event.target)) });
    store.set("ce-draft-note", JSON.stringify({ id: created.id, source: created.source, note: created.note }));
    location.href = "/misiuni/" + created.id;
  }).finally(() => { button.textContent = label; });
});

load().catch(showError);
