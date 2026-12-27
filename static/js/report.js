"use strict";

function render(r) {
  document.body.dataset.theme = r.mission.category;
  const rooms = r.rooms.map((room) => `
    <section class="card grid gap-3">
      <div class="flex justify-between items-start gap-3">
        <h2 class="m-0 text-lg font-extrabold">Camera ${room.number}: ${esc(room.title)}</h2>
        <span class="tag ${room.passed ? "tag-ok" : "tag-warn"} whitespace-nowrap">${room.passed ? "Trecută" : "De consolidat"}</span>
      </div>
      <div class="bar"><span style="width:${room.percent}%"></span></div>
      <p class="m-0 text-sm muted">${formatScore(room.score)} din ${formatScore(room.max_score)} puncte (prag ${room.passing_percent}%)</p>
      ${room.questions.map((q, i) => `
        <details class="border-t border-(--line) pt-2" ${q.q_type === "free_text" ? "open" : ""}>
          <summary class="cursor-pointer font-semibold">${i + 1}. ${q.q_type === "free_text" ? "Răspuns liber" : "Întrebare"}: ${q.submission ? `${formatScore(q.submission.score)} / ${q.points} p` : "fără răspuns"}</summary>
          <p class="whitespace-pre-line">${esc(q.prompt)}</p>
          ${q.submission ? feedbackHTML(q.submission) : q.correct_text ? `<p class="note">Varianta corectă: ${esc(q.correct_text)}</p>` : ""}
        </details>`).join("")}
    </section>`).join("");

  $("#report").innerHTML = `
    <section class="card text-center grid gap-2">
      <p class="m-0 muted">${esc(r.mission.title)}</p>
      <p class="m-0">${esc(r.display_name)}</p>
      <h1 class="m-0 text-3xl font-extrabold">${esc(r.rank_badge || "Raport intermediar")}</h1>
      <p class="m-0 text-5xl font-extrabold">${r.percent}%</p>
      <p class="m-0 muted">${formatScore(r.score)} din ${formatScore(r.max_score)} puncte</p>
      ${r.completed ? "" : `<p class="m-0 note note-warn text-sm">Misiunea s-a oprit înainte de final. Raportul arată ce ai apucat să rezolvi.</p>`}
    </section>
    ${r.competencies.length ? `<section class="card grid gap-2"><h2 class="m-0 text-lg font-extrabold">Competențe</h2>
      ${r.competencies.map((c) => `<div><div class="flex justify-between text-sm"><span>${esc(c.name)}</span><b>${c.percent}%</b></div><div class="bar"><span style="width:${c.percent}%"></span></div></div>`).join("")}</section>` : ""}
    ${rooms}`;
}

api($("#report").dataset.url).then(render).catch((error) => {
  $("#report").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`;
});
