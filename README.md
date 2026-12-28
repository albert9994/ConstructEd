<p align="left">
  <img src="static/img/breakglass-logo.png" alt="Breakglass logo" width="96">
</p>

# Breakglass

**In case of emergency, break glass.** Crisis escape rooms with deterministic grading you can check.

[![Live Demo](https://img.shields.io/badge/Live_Demo-constructed.albert--bobic.club-ffb000?style=for-the-badge)](https://constructed.albert-bobic.club)
[![Tests](https://img.shields.io/badge/Tests-101_pytest_%2B_Playwright_E2E-2ee6a0?style=for-the-badge)](tests/)
[![Stack](https://img.shields.io/badge/Stack-FastAPI_%2B_SQLite_WAL-38d6f5?style=for-the-badge)](HOW_IT_WORKS.md)

> **Try it now in one tap:** open [https://constructed.albert-bobic.club](https://constructed.albert-bobic.club) and click **Launch Instant Demo** — no account, no app install, no PIN required.

![Breakglass landing page](docs/screenshots/01-landing.png)

---

## Problem & Solution

Most classroom exercises and corporate compliance modules end with a four-option quiz. Learners pass by elimination, then freeze when a real incident lands in their inbox with scattered facts, conflicting messages, and a ticking clock. Grading open-ended written responses manually does not scale, and sending answers to a raw LLM prompt produces scores that drift between runs, cost money per submission, and are hard to audit.

**Breakglass** turns lessons and crisis playbooks into live mobile escape rooms backed by a deterministic 3-layer evaluator:

- **Zero-friction play:** Players scan a QR code or type a 6-character room code, keep progress with a 4-digit PIN, investigate illustrated SVG scenes, flag evidence (`Unread` / `Inspected` / `Flagged`), crack server-verified combination locks, and write crisis dispatches under a live timer.
- **Instant, traceable debriefs:** Every written decision is graded locally in sub-millisecond time across three transparent layers — **Structure**, **Key Concepts**, and **Tone Traps** — showing every point earned, missed, or deducted.
- **Live Facilitator Command Center:** Watch room progress in real time, spot bottlenecks per question, broadcast Walkie-Talkie alerts to every phone, project a clean QR/map view without student names, and export CSV or printable PDF debriefs.

---

## How the 3-Layer Deterministic Evaluator Works

AI is optional at **authoring time** (to draft missions or rubrics for a human to review) and **never called during play**. Every written answer runs through plain, deterministic Python (`evaluator.py`, English Snowball stemming):

```mermaid
flowchart LR
    A["Player Written Answer<br/>(single attempt, server-side)"] --> L1["Layer 1: Structure (20%)<br/>min words · greeting · sign-off ·<br/>verifiable detail / timestamp"]
    L1 --> L2["Layer 2: Key Concepts (80%)<br/>Snowball word stems +<br/>author-defined aliases"]
    L2 --> L3["Layer 3: Tone Traps (-15% each)<br/>blame-shifting, panic,<br/>or dismissive phrases"]
    L3 --> OUT["Auditable 3-Layer Debrief<br/>0.3 ms median · $0 runtime cost ·<br/>same input = exact same score"]
```

- **Honest trade-off:** Deterministic matching grades structure, concepts, and tone rules consistently and cannot be prompt-injected, but it matches words rather than full semantic meaning. Because keyword stuffing is possible, Breakglass keeps every verbatim response readable in the facilitator debrief for spot-checking or formal assessment.

---

## Included Scenarios

All five English scenarios ship pre-loaded and can be launched from the landing page (**Instant Demo**) or duplicated, edited, and exported as JSON from the facilitator desk:

| Scenario | Category | Rooms | Est. Time | Highlights |
|---|---|---:|---:|---|
| **Demo Crisis: The Leaked Capstone Deck** *(Default Instant Demo)* | Education | 2 | 5 min | Shared folder goes public 10 minutes before stage; separate group-chat blame from Drive audit logs, crack locker `2044`, and handle a 60-second AV pivot. |
| **Zero-Hour Breach: Payment Gateway Outage** | Corporate | 3 | 18 min | Black Friday Eve 64% checkout drop; refute a VP's CDN red herring, contain token exfiltration (`7409`), calm a $2.4M ARR CTO, and deliver a boardroom decision brief. |
| **Red Monday: Incident Response** | Corporate | 3 | 25 min | Phishing triage under urgency pressure, angry client de-escalation, and executive recovery brief. |
| **The Vanished Manuscript** | Education | 3 | 20 min | British Museum archive mystery with document flips, cross-referenced logs, and formal reporting. |
| **Operation London Express** | Education | 3 | 20 min | Heathrow missed connection, hotel reception, and lost property communication drill. |

---

## Architecture & Stack

- **Backend:** Python 3.11+ · FastAPI · SQLAlchemy · SQLite in **WAL mode** (`PRAGMA busy_timeout=30000`, expanded pool) · strict Pydantic v2 schemas.
- **Frontend:** Jinja2 templates · vanilla JavaScript · locally bundled Tailwind CSS, IBM Plex fonts (OFL), inline SVG scenes, and synthesized Web Audio effects. **Zero external CDNs or network calls during play.**
- **Security:** `bcrypt` password hashing, `HttpOnly` JWT cookies (`Secure` behind HTTPS proxies), atomic in-memory rate limits on login/PIN/code attempts, strict per-request nonce CSP, server-side lock codes & rubrics, and strict JSON import sanitization (`<500 KB`).
- **Verification:** **101 automated `pytest` tests** (API, security, 3-layer grading on all scenarios, and 10-judge concurrent Instant Demo stress test) + **Playwright E2E suite** passing across iPhone 13 emulation, mobile (`375×812`), and desktop (`1440×900`) with zero console errors, zero HTTP ≥ 400 responses, and zero external requests.

Deep dives: [HOW_IT_WORKS.md](HOW_IT_WORKS.md) · [DEMO_SCRIPT.md](DEMO_SCRIPT.md) · [docs/HACKATHON_KIT.md](docs/HACKATHON_KIT.md) · [docs/Breakglass_Deck.pdf](docs/Breakglass_Deck.pdf)

---

## Screenshots Gallery

| Landing & Instant Demo (`1440×900`) | Active Command Room (`1440×900`) |
|---|---|
| ![Landing page](docs/screenshots/01-landing.png) | ![Active crisis room](docs/screenshots/02-crisis-room.png) |

| 3-Layer Evaluation Debrief (`1440×900`) | Mobile Player View (`375×812`) |
|---|---|
| ![3-Layer Evaluation Debrief](docs/screenshots/03-debrief-3layer.png) | ![Mobile player view](docs/screenshots/04-mobile-view.png) |

---

## Local Quickstart

Requires Python 3.11 or newer:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py
```

*(Or run `sh start.sh` to set up `.venv`, install dependencies, and start the server in one command.)*

Open `http://localhost:8000` on your computer (or the LAN address printed in the terminal from phones on the same network). Demo facilitator login when `DEMO_MODE=true`: `host@demo.io` / `demo1234`. Before deploying for a real class, copy `.env.example` to `.env`, create your own facilitator account, and set `DEMO_MODE=false` and `ALLOW_REGISTRATION=false`.

### Running the Test Suite

```sh
pip install -r requirements-dev.txt
pytest
playwright install chromium && python tests/e2e_playwright.py
```

---

## Team

Built by **Albert Bobic** and **Diana Nache** for **ConstructEd 2026**.
