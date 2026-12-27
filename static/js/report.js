"use strict";

/* Ecranul de final, doar pentru jucătorul care a terminat. */
function finaleHTML(r) {
  if (r.is_author_view) return '<p class="m-0 font-semibold">Raportul jucătorului</p>';
  const title = !r.completed ? "" : r.mission.category === "corporate" ? "Incident închis" : "Ai evadat!";
  return `${title ? `<div class="finale-seal">${icon("unlock")}</div><p class="finale-title">${title}</p>` : ""}<p class="debrief-title">Dosarul final</p>`;
}

function safesHTML(r) {
  if (!r.safes.total) return "";
  const bonus = r.bonus_badge ? `<p class="m-0 justify-self-center badge badge-safe">${icon("key")}${esc(r.bonus_badge)}</p>` : "";
  return `${bonus}<p class="m-0 text-sm muted">Cufere deschise: ${r.safes.opened} din ${r.safes.total}${r.safes.opened > r.safes.cracked ? ` (${r.safes.opened - r.safes.cracked} cu cifrul arătat)` : ""}</p>`;
}

function render(r) {
  const author = r.is_author_view;
  if (!author) document.body.dataset.theme = r.mission.category; // autorul rămâne în tema luminoasă
  const rooms = r.rooms.map((room) => `
    <section class="card grid gap-3">
      <div class="flex justify-between items-start gap-3">
        <h2 class="m-0 text-lg font-extrabold">Camera ${room.number}: ${esc(room.title)}</h2>
        <span class="tag ${room.passed ? "tag-ok" : "tag-warn"} whitespace-nowrap">${room.passed ? "Trecută" : "De consolidat"}</span>
      </div>
      <div class="bar"><span style="width:${room.percent}%"></span></div>
      <p class="m-0 text-sm muted">${formatScore(room.score)} din ${plural(room.max_score, "punct", "puncte")} (prag ${room.passing_percent}%)</p>
      ${room.questions.map((q, i) => `
        <details class="border-t border-(--line) pt-2" ${q.q_type === "free_text" ? "open" : ""}>
          <summary class="cursor-pointer font-semibold">${i + 1}. ${q.q_type === "free_text" ? "Răspuns liber" : "Întrebare"}: ${q.submission ? `${formatScore(q.submission.score)} / ${q.points} p` : "fără răspuns"}</summary>
          <p class="whitespace-pre-line">${esc(q.prompt)}</p>
          ${q.submission ? feedbackHTML(q.submission, { author }) : q.correct_text ? `<p class="note">Varianta corectă: ${esc(q.correct_text)}</p>` : ""}
        </details>`).join("")}
    </section>`).join("");

  $("#report").innerHTML = `
    <section class="card text-center grid gap-2">
      ${finaleHTML(r)}
      <p class="m-0 muted">${esc(r.mission.title)}</p>
      <p class="m-0 wrap-any">${esc(r.display_name)}</p>
      <h1 class="m-0 text-3xl font-extrabold">${esc(r.rank_badge || "Raport intermediar")}</h1>
      <p class="m-0 text-5xl font-extrabold">${r.percent}%</p>
      <p class="m-0 muted">${formatScore(r.score)} din ${plural(r.max_score, "punct", "puncte")}</p>
      ${safesHTML(r)}
      ${r.completed ? "" : `<p class="m-0 note note-warn text-sm">Misiunea s-a oprit înainte de final. Raportul arată ce ${author ? "a apucat jucătorul să rezolve" : "ai apucat să rezolvi"}.</p>`}
    </section>
    ${r.competencies.length ? `<section class="card grid gap-2"><h2 class="m-0 text-lg font-extrabold">Competențe</h2>
      ${r.competencies.map((c) => `<div><div class="flex justify-between text-sm"><span>${esc(c.name)}</span><b>${c.percent}%</b></div><div class="bar"><span style="width:${c.percent}%"></span></div></div>`).join("")}</section>` : ""}
    ${rooms}
    <button type="button" class="btn justify-self-center" data-print>${icon("printer")}Printează / Salvează PDF</button>`;

  // Sărbătorim o singură dată, imediat după ultima cameră.
  if (!author && r.completed && store.get("ce-celebrate") === String(r.participant_id)) {
    store.del("ce-celebrate");
    confetti();
    sound.win();
  }
}

api($("#report").dataset.url).then(render).catch((error) => {
  $("#report").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`;
});
