"use strict";

/* The closing banner, only for the player who finished. */
function finaleHTML(r) {
  if (r.is_author_view) return '<p class="m-0 font-semibold">Player debrief</p>';
  const title = !r.completed ? "" : r.mission.category === "corporate" ? "Incident closed" : "You escaped!";
  return `${title ? `<div class="finale-seal">${icon("unlock")}</div><p class="finale-title">${title}</p>` : ""}<p class="debrief-title">Final debrief</p>`;
}

function safesHTML(r) {
  if (!r.safes.total) return "";
  const bonus = r.bonus_badge ? `<p class="m-0 justify-self-center badge badge-safe">${icon("key")}${esc(r.bonus_badge)}</p>` : "";
  return `${bonus}<p class="m-0 text-sm muted">Locks opened: ${r.safes.opened} of ${r.safes.total}${r.safes.opened > r.safes.cracked ? ` (${r.safes.opened - r.safes.cracked} with the code revealed)` : ""}</p>`;
}

/* The three evaluation layers added up over the whole mission. */
function diagnosticHTML(r) {
  const answers = r.rooms.flatMap((room) => room.questions).map((q) => q.submission?.feedback).filter(Boolean);
  if (!answers.length) return "";
  const written = answers.filter((f) => f.type === "free_text");
  const decisions = answers.filter((f) => f.type === "objective");
  const sum = (key) => written.reduce((total, f) => ({ score: total.score + f[key].score, max: total.max + f[key].max }), { score: 0, max: 0 });
  const names = (key) => [...new Set(written.flatMap((f) => f[key].map((m) => m.concept)))];
  const traps = written.flatMap((f) => f.tone_traps_triggered);
  const penalty = traps.reduce((total, t) => total + t.penalty, 0);

  const layers = [];
  if (written.length) {
    for (const [title, key] of [["Structure", "structure_check"], ["Key concepts", "concept_check"]]) {
      const part = sum(key);
      if (part.max > 0) layers.push(layerHTML(title, points(part), meter(part.score, part.max), ""));
    }
    const max = written.reduce((total, f) => total + f.max_score, 0);
    layers.push(layerHTML("Tone", traps.length ? `−${formatScore(penalty)} pts` : "Clean", traps.length ? meter(max - penalty * 3, max) : 100, ""));
  }
  if (decisions.length) {
    const right = decisions.filter((f) => f.is_correct).length;
    layers.push(layerHTML("Decisions", `${right} / ${decisions.length} right`, meter(right, decisions.length), ""));
  }
  const nailed = names("matched_concepts");
  const missed = names("missed_concepts").filter((name) => !nailed.includes(name));
  const list = (items, mark, cls) => items.map((item) => `<li><span class="${cls}" aria-hidden="true">${mark}</span> ${esc(item)}</li>`).join("");
  const box = (title, body) => (body ? `<div class="layer"><b>${title}</b><ul>${body}</ul></div>` : "");
  const gaps = list(missed, "✗", "miss") + list([...new Set(traps.map((t) => `Tone: “${t.term}”`))], "✗", "miss");
  return `<section class="card grid gap-3"><h2 class="m-0 text-lg font-bold">Mission diagnostic</h2>
    <ul class="layers diag-grid">${layers.join("")}</ul>
    <div class="diag-grid">${box(r.is_author_view ? "What they got right" : "What you got right", list(nailed, "✓", "hit"))}${box(r.is_author_view ? "What they missed" : "What you missed", gaps)}</div>
  </section>`;
}

function render(r) {
  const author = r.is_author_view;
  if (!author) document.body.dataset.theme = r.mission.category;
  const rooms = r.rooms.map((room) => `
    <section class="card grid gap-3">
      <div class="flex justify-between items-start gap-3">
        <h2 class="m-0 text-lg font-bold">Room ${room.number}: ${esc(room.title)}</h2>
        <span class="tag ${room.passed ? "tag-ok" : "tag-warn"} whitespace-nowrap">${room.passed ? "Passed" : "Needs work"}</span>
      </div>
      <div class="bar"><span style="width:${room.percent}%"></span></div>
      <p class="m-0 text-sm muted">${formatScore(room.score)} of ${plural(room.max_score, "point", "points")} (pass mark ${room.passing_percent}%)</p>
      ${room.questions.map((q, i) => `
        <details class="border-t border-(--line) pt-2" ${q.q_type === "free_text" ? "open" : ""}>
          <summary class="cursor-pointer font-semibold">${i + 1}. ${q.q_type === "free_text" ? "Written answer" : "Decision"}: ${q.submission ? `${formatScore(q.submission.score)} / ${q.points} pts` : "no answer"}</summary>
          <p class="whitespace-pre-line">${esc(q.prompt)}</p>
          ${q.submission ? feedbackHTML(q.submission, { author }) : q.correct_text ? `<p class="note">Right call: ${esc(q.correct_text)}</p>` : ""}
        </details>`).join("")}
    </section>`).join("");

  $("#report").innerHTML = `
    <section class="card text-center grid gap-2">
      ${finaleHTML(r)}
      <p class="m-0 muted">${esc(r.mission.title)}</p>
      <p class="m-0 wrap-any">${esc(r.display_name)}</p>
      <h1 class="m-0 text-3xl font-bold">${esc(r.rank_badge || "Interim debrief")}</h1>
      <p class="m-0 text-5xl font-bold mono">${r.percent}%</p>
      <p class="m-0 muted">${formatScore(r.score)} of ${plural(r.max_score, "point", "points")}</p>
      ${safesHTML(r)}
      ${r.completed ? "" : `<p class="m-0 note note-warn text-sm">The mission stopped before the end. This debrief shows what ${author ? "the player" : "you"} managed to solve.</p>`}
    </section>
    ${diagnosticHTML(r)}
    ${r.competencies.length ? `<section class="card grid gap-2"><h2 class="m-0 text-lg font-bold">Skills</h2>
      ${r.competencies.map((c) => `<div><div class="flex justify-between text-sm"><span>${esc(c.name)}</span><b class="mono">${c.percent}%</b></div><div class="bar"><span style="width:${c.percent}%"></span></div></div>`).join("")}</section>` : ""}
    ${rooms}
    <button type="button" class="btn justify-self-center" data-print>${icon("printer")}Print / Save PDF</button>`;

  // Celebrate once, right after the last room.
  if (!author && r.completed && store.get("ce-celebrate") === String(r.participant_id)) {
    store.del("ce-celebrate");
    confetti();
    sound.win();
  }
}

api($("#report").dataset.url).then(render).catch((error) => {
  $("#report").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`;
});
