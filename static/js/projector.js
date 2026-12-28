/* Projector mode: code, QR and the room map. No names or scores on screen. */
"use strict";

const sessionId = $("#projector").dataset.session;

function node(glyph, label, title, count, total, done) {
  return `<li class="proj-node ${count ? "has-players" : ""} ${done ? "is-escape" : ""}">
    <span class="proj-dot">${icon(glyph)}</span>
    <b class="proj-number">${count}</b>
    <span class="proj-name">${label}</span>
    <span class="proj-title">${esc(title)}</span>
    <span class="bar"><span style="width:${total ? Math.round(100 * count / total) : 0}%"></span></span></li>`;
}

function render(s) {
  const total = s.participants.length;
  const crisis = s.category === "corporate";
  $("#title").textContent = s.mission_title;
  $("#code").textContent = s.session_code;
  $("#url").textContent = s.join_url;
  $("#count").textContent = total;
  $("#count-label").textContent = total === 1 ? "player connected" : "players connected";
  $("#state").hidden = s.status === "active";
  $("#state").textContent = s.status === "paused" ? "Paused" : "Session ended";
  $("#join").hidden = s.status === "completed";
  $("#class-map").innerHTML = s.class_map.map((room) => node("bolt", `Room ${room.number}`, room.title, room.count, total, false)).join("")
    + node("unlock", crisis ? "Finished" : "Escaped", crisis ? "Incident closed" : "Mission complete", s.escaped, total, true);
}

async function poll() {
  try {
    render(await api(`/api/sessions/${sessionId}/live`));
  } catch (error) {
    if (error.status === 401) { location.href = "/host"; return; }
    if (error.status === 404) { $("#title").textContent = error.message; return; }
    showError(error);
  }
  setTimeout(poll, 3000);
}

$("#fullscreen").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen?.().catch(showError);
});

poll();
