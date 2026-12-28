"use strict";

const sessionId = $("#live").dataset.session;

function heatColor(error) {
  if (error === null) return "var(--sunken)";
  return error >= 60 ? "var(--bad-soft)" : error >= 30 ? "var(--warn-soft)" : "var(--ok-soft)";
}

function render(s) {
  $("#title").textContent = s.mission_title;
  $("#tags").innerHTML = `${statusTag(s.status)}<span class="tag">${MODE[s.identity_mode]}</span><span class="tag">${CATEGORY[s.category]}</span>`;
  $("#code").textContent = s.session_code;
  $("#url").textContent = s.join_url;
  $("#warning").hidden = !s.warning || s.status === "completed";
  $("#warning").textContent = s.warning;
  $("#board").hidden = s.status === "completed";
  $("#pause").hidden = s.status !== "active";
  $("#resume").hidden = s.status !== "paused";
  $("#end").hidden = s.status === "completed";
  $("#count").textContent = s.participants.length;
  $("#radio").hidden = s.status === "completed";
  showLastBroadcast(s.broadcast);

  $("#participants").innerHTML = s.participants.map((p) => `<tr>
    <td class="font-semibold wrap-any">${esc(p.display_name)}</td>
    <td><div class="flex items-center gap-2"><div class="bar flex-1"><span style="width:${Math.round(100 * p.answered / s.question_count)}%"></span></div>
      <span class="text-sm whitespace-nowrap">${p.completed ? "Finished" : `Room ${p.room_number}/${s.room_count}`}</span></div>
      <div class="muted text-xs">${p.answered} of ${s.question_count} answers</div></td>
    <td class="whitespace-nowrap">${formatScore(p.score)} / ${formatScore(p.max_score)}</td>
    <td class="whitespace-nowrap"><a class="btn btn-sm" href="/results/${p.id}">Debrief</a>
      ${s.identity_mode === "identified" ? `<a class="btn btn-sm" href="/players/${p.player_id}">History</a>` : ""}</td></tr>`).join("")
    || '<tr><td colspan="4" class="muted">Waiting for players. Show them the code or the QR.</td></tr>';

  $("#heatmap").innerHTML = s.heatmap.map((h) => `
    <div class="flex items-center gap-3 rounded-lg px-3 py-2" style="background:${heatColor(h.error_percent)}">
      <b class="whitespace-nowrap">${h.label}</b>
      <span class="flex-1 min-w-0 clamp-2" title="${esc(h.prompt)}">${esc(h.prompt)}</span>
      <span class="text-sm whitespace-nowrap">${h.error_percent === null ? "no answers yet" : `${h.error_percent}% failed (${h.answered})`}</span>
    </div>`).join("");
}

function showLastBroadcast(last) {
  const text = last
    ? `Last message, sent at ${new Date(last.sent_at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}: “${last.message}”`
    : "Players see the message on their screen within seconds.";
  // Rewritten only on change, so screen readers do not repeat it on every refresh.
  if ($("#radio-last").textContent !== text) $("#radio-last").textContent = text;
}

function send(button, message) {
  busy(button, async () => {
    showLastBroadcast(await api(`/api/sessions/${sessionId}/broadcast`, { method: "POST", body: { message } }));
    if ($("#radio-text").value.trim() === message) $("#radio-text").value = "";
    toast("Message sent to the room.");
  });
}

$("#radio-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const message = $("#radio-text").value.trim();
  if (message) send(event.submitter, message);
});
$$("[data-preset]").forEach((button) => button.addEventListener("click", () => send(button, button.textContent.trim())));

async function refresh() { render(await api(`/api/sessions/${sessionId}/live`)); }

async function poll() {
  try { await refresh(); $("#offline").hidden = true; }
  catch (error) {
    if (error.status === 401) { location.href = "/host"; return; }
    if (error.status === 404) { $("#title").textContent = error.message; return; }
    $("#offline").hidden = false;
  }
  setTimeout(poll, 3000);
}

function setStatus(button, status) {
  busy(button, async () => {
    await api(`/api/sessions/${sessionId}/status`, { method: "POST", body: { status } });
    await refresh();
  });
}

$("#pause").addEventListener("click", (e) => setStatus(e.target, "paused"));
$("#resume").addEventListener("click", (e) => setStatus(e.target, "active"));
$("#end").addEventListener("click", (e) => {
  if (confirm("End the session? Players can no longer answer and get their debrief.")) setStatus(e.target, "completed");
});
window.addEventListener("beforeprint", () => {
  $("#printed").textContent = `Summary of session ${$("#code").textContent}, printed ${new Date().toLocaleString("en-GB")}.`;
});

poll();
