"use strict";

/* A simple SVG chart: score (%) per run, in chronological order. */
function chart(runs) {
  // Narrow screens get a narrower viewBox, so the labels stay readable when scaled down.
  const width = Math.min(640, Math.max(320, window.innerWidth - 64)), height = 220, left = 36, right = 16, top = 16, bottom = 34;
  const x = (i) => runs.length === 1 ? (width + left - right) / 2 : left + 20 + i * (width - left - right - 40) / (runs.length - 1);
  const y = (v) => top + (100 - v) * (height - top - bottom) / 100;
  const grid = [0, 50, 100].map((v) => `<line x1="${left}" x2="${width - right}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/>
    <text x="${left - 6}" y="${y(v) + 4}" text-anchor="end" font-size="12" fill="var(--muted)">${v}</text>`).join("");
  const line = `<polyline fill="none" stroke="var(--accent)" stroke-width="3" points="${runs.map((r, i) => `${x(i)},${y(r.percent)}`).join(" ")}"/>`;
  const dots = runs.map((r, i) => `<circle cx="${x(i)}" cy="${y(r.percent)}" r="6" fill="var(--accent)"><title>${esc(r.mission_title)}: ${r.percent}%</title></circle>
    <text x="${x(i)}" y="${y(r.percent) - 11}" text-anchor="middle" font-size="13" font-weight="700" fill="var(--text)">${r.percent}%</text>
    <text x="${x(i)}" y="${height - 10}" text-anchor="middle" font-size="12" fill="var(--muted)">${new Date(r.date).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}</text>`).join("");
  return `<svg viewBox="0 0 ${width} ${height}" class="w-full" role="img" aria-label="Score across runs">${grid}${line}${dots}</svg>`;
}

function changeTag(change) {
  if (change === null) return '<span class="tag">one run only</span>';
  if (change === 0) return '<span class="tag">no change</span>';
  return `<span class="tag ${change > 0 ? "tag-ok" : "tag-warn"}">${change > 0 ? "+" : ""}${plural(change, "percentage point", "percentage points")}</span>`;
}

function render(p) {
  $("#profile").innerHTML = `
    <div><h1 class="m-0 text-3xl font-bold">${esc(p.real_name || "Player without a declared name")}</h1>
      <p class="m-0 muted">PIN ${p.pin}, ${plural(p.runs.length, "run", "runs")} in your sessions</p></div>
    <section class="card"><h2 class="mt-0 text-lg font-bold">Score per run</h2>${chart(p.runs)}
      <p class="m-0 muted text-sm">Runs can come from different missions; the table below shows which.</p></section>
    <section class="card"><h2 class="mt-0 text-lg font-bold">Skills</h2>
      <p class="mt-0 muted text-sm">Latest result and the change since the first run that tested the skill.</p>
      <div class="grid gap-3">${p.competencies.map((c) => `<div>
        <div class="flex flex-wrap justify-between gap-2"><b>${esc(c.name)}</b><span>${c.latest}% ${changeTag(c.change)}</span></div>
        <div class="bar mt-1"><span style="width:${c.latest}%"></span></div>
        <div class="muted text-xs mt-1">${c.points.map((pt) => pt.percent + "%").join(", then ")}</div></div>`).join("")}</div></section>
    <section class="card overflow-x-auto"><h2 class="mt-0 text-lg font-bold">History</h2>
      <table class="table stack"><thead><tr><th>Date</th><th>Mission</th><th>Played as</th><th>Score</th><th>Badge</th><th></th></tr></thead><tbody>
      ${[...p.runs].reverse().map((r) => `<tr><td class="whitespace-nowrap">${formatDate(r.date)}</td><td>${esc(r.mission_title)}</td>
        <td>${esc(r.display_name)} <span class="tag">${MODE[r.identity_mode]}</span></td>
        <td class="whitespace-nowrap">${formatScore(r.score)} / ${formatScore(r.max_score)} (${r.percent}%)</td>
        <td>${r.rank_badge ? esc(r.rank_badge) : "in progress"}${r.completed ? "" : ' <span class="tag">unfinished</span>'}</td>
        <td><a class="btn btn-sm" href="/results/${r.participant_id}">Debrief</a></td></tr>`).join("")}</tbody></table></section>`;
}

api(`/api/players/${$("#profile").dataset.player}/history`).then(render).catch((error) => {
  $("#profile").innerHTML = `<p class="note note-warn">${esc(error.message)}</p>`;
});
