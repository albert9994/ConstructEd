/* Shared helpers. Every piece of user-supplied text goes through esc() before innerHTML. */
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
      body: body === undefined || typeof body === "string" ? body : JSON.stringify(body), // a string is a JSON file sent as is
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError("Cannot reach the server. Check your connection and try again.", 0);
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.";
    throw new ApiError(detail, response.status);
  }
  return data;
}

function toast(message, kind = "") {
  const host = $("#toasts");
  const node = document.createElement("div");
  node.className = "toast" + (kind === "bad" ? " toast-bad" : "");
  node.textContent = message;
  // A modal <dialog> covers the page, so the message has to go inside it to be seen.
  const openDialog = $("dialog[open]");
  if (openDialog) { node.style.marginTop = ".75rem"; openDialog.append(node); }
  else host.append(node);
  setTimeout(() => node.remove(), 4500);
}

const showError = (error) => toast(error.message || String(error), "bad");

/* Runs the action with the button disabled (no double submit) and shows any error. */
async function busy(button, action) {
  if (button) button.disabled = true;
  try { return await action(); }
  catch (error) { showError(error); }
  finally { if (button) button.disabled = false; }
}

const formatDate = (iso) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const formatScore = (value) => Number(value).toLocaleString("en-GB", { maximumFractionDigits: 1 });
const plural = (value, one, many) => `${formatScore(value)} ${Math.abs(Number(value)) === 1 ? one : many}`;
const CATEGORY = { education: "Education", corporate: "Corporate" };
const MODE = { anonymous: "Anonymous", identified: "Real names" };
const STATUS = { active: "Live", paused: "Paused", completed: "Ended" };
const statusTag = (status) =>
  `<span class="tag ${status === "active" ? "tag-ok" : status === "paused" ? "tag-warn" : ""}">${STATUS[status]}</span>`;

/* localStorage may be unavailable (private mode): it only holds conveniences. */
const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* ignored */ } },
  del(key) { try { localStorage.removeItem(key); } catch { /* ignored */ } },
};

/* On phones tables become cards: each cell takes its label from the table head. */
function labelCells() {
  for (const table of $$("table.stack")) {
    const heads = $$("thead th", table).map((th) => th.textContent.trim());
    for (const row of $$("tbody tr", table)) {
      [...row.cells].forEach((cell, i) => { if (cell.colSpan === 1 && heads[i]) cell.dataset.label = heads[i]; });
    }
  }
}
new MutationObserver(labelCells).observe(document.body, { childList: true, subtree: true });

/* Folded answers appear in the PDF too. */
window.addEventListener("beforeprint", () => $$("details").forEach((d) => { d.open = true; }));

/* A quiet terminal tick under buttons and choices (only where sound.js is loaded). */
document.addEventListener("click", (event) => {
  if (typeof sound !== "undefined" && event.target.closest(".btn, .choice, [data-tick]")) sound.tick();
});

document.addEventListener("click", async (event) => {
  if (event.target.closest("[data-print]")) window.print();
  if (event.target.closest("[data-logout]")) {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    location.href = "/";
  }
});
