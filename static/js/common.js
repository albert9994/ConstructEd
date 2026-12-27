/* Utilitare comune. Tot textul venit de la utilizatori trece prin esc() înainte de innerHTML. */
"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
}

class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

async function api(path, { method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined || typeof body === "string" ? body : JSON.stringify(body), // text = fișier JSON trimis ca atare
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError("Nu pot contacta serverul. Verifică rețeaua și încearcă din nou.", 0);
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "A apărut o problemă. Încearcă din nou.";
    throw new ApiError(detail, response.status);
  }
  return data;
}

function toast(message, kind = "") {
  const host = $("#toasts");
  const node = document.createElement("div");
  node.className = "toast" + (kind === "bad" ? " toast-bad" : "");
  node.textContent = message;
  // Un <dialog> modal acoperă restul paginii: mesajul trebuie pus în el ca să se vadă.
  const openDialog = $("dialog[open]");
  if (openDialog) { node.style.marginTop = ".75rem"; openDialog.append(node); }
  else host.append(node);
  setTimeout(() => node.remove(), 4500);
}

const showError = (error) => toast(error.message || String(error), "bad");

/* Rulează acțiunea cu butonul dezactivat (fără dublu-click) și afișează eroarea. */
async function busy(button, action) {
  if (button) button.disabled = true;
  try { return await action(); }
  catch (error) { showError(error); }
  finally { if (button) button.disabled = false; }
}

const formatDate = (iso) => new Date(iso).toLocaleDateString("ro-RO", { day: "numeric", month: "short", year: "numeric" });
const formatScore = (value) => Number(value).toLocaleString("ro-RO", { maximumFractionDigits: 1 });
/* Acord românesc: 1 punct, 2 puncte, 20 de puncte, 1,5 puncte. */
function plural(value, one, many) {
  const number = Number(value);
  if (Math.abs(number) === 1) return `${number} ${one}`;
  const withDe = Number.isInteger(number) && number !== 0 && (number % 100 === 0 || number % 100 >= 20);
  return `${formatScore(number)} ${withDe ? "de " : ""}${many}`;
}
const CATEGORY = { education: "Educație", corporate: "Corporate" };
const MODE = { anonymous: "Anonim", identified: "Identificat" };
const STATUS = { active: "Activă", paused: "În pauză", completed: "Încheiată" };
const statusTag = (status) =>
  `<span class="tag ${status === "active" ? "tag-ok" : status === "paused" ? "tag-warn" : ""}">${STATUS[status]}</span>`;

/* localStorage poate lipsi (mod privat): îl folosim doar pentru comodități. */
const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* ignorat */ } },
  del(key) { try { localStorage.removeItem(key); } catch { /* ignorat */ } },
};

/* Pe telefon tabelele devin fișe: fiecare celulă își ia eticheta din capul de tabel. */
function labelCells() {
  for (const table of $$("table.stack")) {
    const heads = $$("thead th", table).map((th) => th.textContent.trim());
    for (const row of $$("tbody tr", table)) {
      [...row.cells].forEach((cell, i) => { if (cell.colSpan === 1 && heads[i]) cell.dataset.label = heads[i]; });
    }
  }
}
new MutationObserver(labelCells).observe(document.body, { childList: true, subtree: true });

/* În PDF apar și răspunsurile pliate. */
window.addEventListener("beforeprint", () => $$("details").forEach((d) => { d.open = true; }));

document.addEventListener("click", async (event) => {
  if (event.target.closest("[data-print]")) window.print();
  if (event.target.closest("[data-logout]")) {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    location.href = "/";
  }
});
