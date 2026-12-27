/* Afișarea feedback-ului (folosită în joc, în raport și la testarea baremului). */
"use strict";

/* `author`: cine citește este profesorul/HR-ul, deci textele vorbesc despre jucător. */
function feedbackHTML(submission, { author = false } = {}) {
  const f = submission.feedback;
  if (f.type === "objective") {
    return `<div class="note ${f.is_correct ? "note-ok" : "note-warn"}">
      <p class="m-0 font-semibold">${esc(f.human_readable_feedback)}</p>
      <p class="m-0 mt-1 text-sm">${author ? "A ales" : "Ai ales"}: ${esc(submission.answer_text)}${f.is_correct ? "" : `<br>Varianta corectă: ${esc(submission.correct_text)}`}</p>
    </div>`;
  }
  const checks = f.structure_check.checks.map((c) =>
    `<li>${c.passed ? "✓" : "✗"} ${esc(c.label)}${c.detail && !c.passed ? ` <span class="muted">(${esc(c.detail)})</span>` : ""}</li>`).join("");
  const matched = f.matched_concepts.map((m) => `<span class="tag tag-ok">✓ ${esc(m.concept)}</span>`).join("");
  const missed = f.missed_concepts.map((m) =>
    `<li><b>${esc(m.concept)}</b>: de exemplu ${m.examples.map((e) => `„${esc(e)}”`).join(", ")}</li>`).join("");
  const traps = f.tone_traps_triggered.map((t) =>
    `<div class="note note-bad text-sm">${esc(t.warning)} <b>(−${formatScore(t.penalty)} p)</b></div>`).join("");
  return `<div class="grid gap-3">
    <p class="m-0 font-semibold">${esc(f.human_readable_feedback)}</p>
    ${traps}
    ${matched ? `<div class="flex flex-wrap gap-1.5">${matched}</div>` : ""}
    ${missed ? `<div class="note note-warn text-sm"><b>${author ? "Ce mai poate întări" : "Ce mai poți întări"}</b><ul class="m-0 mt-1 pl-5 list-disc">${missed}</ul></div>` : ""}
    ${checks ? `<div class="text-sm"><b>Structură (${formatScore(f.structure_check.score)} din ${formatScore(f.structure_check.max)} p)</b><ul class="m-0 mt-1 p-0 list-none">${checks}</ul></div>` : ""}
    ${submission.answer !== undefined ? `<details class="text-sm"><summary class="cursor-pointer muted">${author ? "Răspunsul jucătorului" : "Răspunsul tău"}</summary><p class="m-0 mt-1 whitespace-pre-line">${esc(submission.answer)}</p></details>` : ""}
  </div>`;
}
