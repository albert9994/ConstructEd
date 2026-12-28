/* The debrief for one answer (used in the game, in the report and in the rubric preview). */
"use strict";

const meter = (value, max) => (max > 0 ? Math.round(100 * Math.min(1, Math.max(0, value / max))) : 0);

/* One evaluation layer: title, score, meter and details. */
function layerHTML(title, value, percent, body) {
  const tone = percent >= 80 ? "" : percent >= 40 ? "is-part" : "is-low";
  return `<li class="layer ${tone}">
    <div class="layer-head"><b>${title}</b><span class="layer-score">${value}</span></div>
    <div class="bar" aria-hidden="true"><span style="width:${percent}%"></span></div>
    ${body}</li>`;
}

const points = (part) => `${formatScore(part.score)} / ${formatScore(part.max)} pts`;

/* `author`: the reader is the facilitator, so the texts talk about the player. */
function feedbackHTML(submission, { author = false } = {}) {
  const f = submission.feedback;
  if (f.type === "objective") {
    return `<div class="note ${f.is_correct ? "note-ok" : "note-warn"}">
      <p class="m-0 font-semibold">${esc(f.human_readable_feedback)}</p>
      <p class="m-0 mt-1 text-sm">${author ? "They chose" : "You chose"}: ${esc(submission.answer_text)}${f.is_correct ? "" : `<br>Right call: ${esc(submission.correct_text)}`}</p>
    </div>`;
  }

  const layers = [];
  if (f.structure_check.max > 0) {
    const checks = f.structure_check.checks.map((c) =>
      `<li><span class="${c.passed ? "hit" : "miss"}" aria-label="${c.passed ? "Done" : "Missing"}">${c.passed ? "✓" : "✗"}</span> ${esc(c.label)}${c.detail && !c.passed ? ` <span class="muted">(${esc(c.detail)})</span>` : ""}</li>`).join("");
    layers.push(layerHTML("Layer 1: Structure", points(f.structure_check), meter(f.structure_check.score, f.structure_check.max), `<ul>${checks}</ul>`));
  }
  if (f.concept_check.max > 0) {
    const matched = f.matched_concepts.map((m) => `<li><span class="hit" aria-label="Covered">✓</span> ${esc(m.concept)} <span class="muted">(+${formatScore(m.points)})</span></li>`).join("");
    const missed = f.missed_concepts.map((m) =>
      `<li><span class="miss" aria-label="Missed">✗</span> ${esc(m.concept)} <span class="muted">(worth ${formatScore(m.points)}; try ${m.examples.map((e) => `“${esc(e)}”`).join(" or ")})</span></li>`).join("");
    layers.push(layerHTML("Layer 2: Key concepts", points(f.concept_check), meter(f.concept_check.score, f.concept_check.max), `<ul>${matched}${missed}</ul>`));
  }
  const penalty = f.tone_traps_triggered.reduce((sum, t) => sum + t.penalty, 0);
  const traps = f.tone_traps_triggered.map((t) =>
    `<li><span class="miss" aria-label="Penalty">✗</span> ${esc(t.warning)} <b>(−${formatScore(t.penalty)} pts)</b></li>`).join("");
  layers.push(layerHTML("Layer 3: Tone", penalty ? `−${formatScore(penalty)} pts` : "Clean",
    penalty ? meter(f.max_score - penalty * 3, f.max_score) : 100,
    traps ? `<ul>${traps}</ul>` : '<p class="m-0 text-sm muted">No tone traps triggered.</p>'));

  // The layers below list what was covered and missed, so the headline keeps only the verdict.
  const headline = f.human_readable_feedback.split(/ (?=Covered:|Missing:|Structure gaps:|Watch the tone:)/)[0];
  const verdict = f.is_passed === undefined ? "" : f.is_passed ? " Clears the pass mark." : " Below the pass mark.";
  return `<div class="debrief">
    <p class="debrief-verdict">${esc(headline)}</p>
    <ul class="layers" aria-label="Three-layer evaluation">${layers.join("")}</ul>
    <p class="m-0 impact ${f.is_passed === false ? "is-failed" : ""}"><b>Impact: ${formatScore(f.score)} of ${plural(f.max_score, "point", "points")}.</b>${verdict}</p>
    ${submission.answer !== undefined ? `<details class="text-sm"><summary class="cursor-pointer muted">${author ? "The player's message" : "Your message"}</summary><p class="m-0 mt-1 whitespace-pre-line wrap-any">${esc(submission.answer)}</p></details>` : ""}
  </div>`;
}
