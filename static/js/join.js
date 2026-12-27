"use strict";

const params = new URLSearchParams(location.search);
let player = null;
let room = null;

function show(id) {
  for (const name of ["who", "ticket", "room"]) $("#" + name).hidden = name !== id;
}

function showRoom() {
  show("room");
  $("#me-pin").textContent = player.pin;
  $("#my-qr").src = "/api/player/qr.png?v=" + player.pin;
  $("#games").innerHTML = player.games.length ? "<h2 class='m-0 text-lg font-bold'>Jocurile tale</h2>" + player.games.map((g) => `
    <a class="btn justify-between! text-left" href="${g.active ? "/joc/" : "/raport/"}${g.participant_id}">
      <span>${esc(g.mission_title)}<span class="block text-sm muted font-normal">ca ${esc(g.display_name)}</span></span>
      <span class="tag ${g.active ? "tag-warn" : ""}">${g.active ? "Continuă" : "Raport"}</span></a>`).join("") : "";
  const code = (params.get("cod") || "").toUpperCase();
  if (code && !$("#code").value) { $("#code").value = code; lookup(); }
}

async function lookup() {
  const code = $("#code").value.trim().toUpperCase();
  if (code.length !== 6) return;
  await busy($("#code-next"), async () => {
    room = await api("/api/room-code/" + encodeURIComponent(code));
    if (room.participant_id) { location.href = "/joc/" + room.participant_id; return; }
    const identified = room.identity_mode === "identified";
    document.body.dataset.theme = room.category;
    $("#mission-title").textContent = room.mission_title;
    $("#mode-help").textContent = identified
      ? "Sesiune identificată: organizatorul vede numele tău real."
      : "Sesiune anonimă: colegii văd doar nickname-ul. Organizatorul poate vedea progresul legat de PIN-ul tău.";
    $("#name-label").textContent = identified ? "Numele tău real (prenume și nume)" : "Alege un nickname pentru această rundă";
    $("#name").value = identified ? store.get("ce-real-name-" + player.pin) || "" : "";
    $("#name").maxLength = identified ? 60 : 24; // aceleași limite ca pe server
    $("#name").placeholder = identified ? "ex. Ana Popescu" : "ex. Baterie";
    $("#name-form").hidden = false;
    $("#name").focus();
  });
}

$("#code").addEventListener("input", () => { $("#name-form").hidden = true; });
$("#code-form").addEventListener("submit", (event) => { event.preventDefault(); lookup(); });

$("#name-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    const name = $("#name").value.trim();
    const joined = await api("/api/join", { method: "POST", body: { code: room.code, display_name: name } });
    if (room.identity_mode === "identified") store.set("ce-real-name-" + player.pin, name);
    location.href = "/joc/" + joined.participant_id;
  });
});

$("#new-player").addEventListener("click", (event) => busy(event.target, async () => {
  player = await api("/api/player/new", { method: "POST" });
  $("#new-pin").textContent = player.pin;
  $("#qr").src = "/api/player/qr.png?v=" + player.pin;
  show("ticket");
}));

$("#have-pin").addEventListener("click", () => { $("#pin-form").hidden = false; $("#pin").focus(); });

$("#pin-form").addEventListener("submit", (event) => {
  event.preventDefault();
  busy(event.submitter, async () => {
    player = await api("/api/player/login", { method: "POST", body: { pin: $("#pin").value.trim() } });
    showRoom();
  });
});

$("#ticket-done").addEventListener("click", showRoom);

$("#switch").addEventListener("click", (event) => busy(event.target, async () => {
  await api("/api/player/logout", { method: "POST" });
  location.href = "/intra" + location.search;
}));

async function start() {
  // Link din QR: /intra#k=<cheie>
  const key = new URLSearchParams(location.hash.slice(1)).get("k");
  if (key) {
    history.replaceState(null, "", location.pathname + location.search);
    try { player = await api("/api/player/resume", { method: "POST", body: { key } }); }
    catch (error) { showError(error); }
  }
  if (!player) player = (await api("/api/player/me")).player;
  player ? showRoom() : show("who");
}

window.addEventListener("hashchange", start);
start().catch(showError);
