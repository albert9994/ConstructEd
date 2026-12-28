# Hackathon UI changes (`feat/hackathon-en-ux`)

Stack and architecture are unchanged: FastAPI, SQLite, local Tailwind, vanilla JS and the deterministic 3-layer evaluator. No new dependencies and no external requests.

## English everywhere
- UI, server errors, evaluator feedback, demo missions, facilitator panel, CSV export and docs are in English (`lang="en"`, `en-GB` dates).
- Page addresses are English: `/host`, `/dashboard`, `/missions/{id}`, `/sessions`, `/players`, `/results/{id}`, `/join?code=`, `/play/{id}`, `/report/{id}`.
- Demo facilitator: `host@demo.io` / `demo1234`. Demo missions: *Red Monday: Incident Response*, *The Vanished Manuscript*, *Operation London Express*.
- Word matching in the evaluator is English only.

## Command-center look
- Dark obsidian theme; amber and crimson for alerts, emerald and cyan for resolved systems and verified evidence.
- IBM Plex Sans and Mono, served from `static/fonts` (OFL licence).
- Two-column mission desk from 1100 px; single column with 44 px touch targets on phones.

## Game feel
- **Mission header:** status chip, clock with calm / warn / critical / overtime phases, room-by-room progress.
- **Evidence cards:** priority badge, Unread / Inspected / Flagged, flag from the card or the viewer. Flags are saved on the server.
- **Debrief:** three layers with meters, what was covered and missed, impact on the score, and a mission diagnostic in the final report.
- **Motion and sound:** short `transform` / `opacity` animations (off with reduced motion), Web Audio effects with a visible mute button.

## Judge mode
- **Launch Instant Demo** on the landing page: one tap into a live crisis, no account or PIN.
- **Open a demo control room:** the facilitator view of the same demo.
- New routes `POST /api/demo/launch` and `POST /api/demo/host`. They answer only when `DEMO_MODE=true`.

## Verified
- `pytest`: 94 passed.
- `tests/e2e_playwright.py` on iPhone 13 emulation, 375x812 and 1440x900: full flow, no console errors, no HTTP status 400 or higher, no external requests.
- Screenshot audit at 375x812 and 1440x900: no horizontal overflow. Some secondary buttons are 34 px high with a mouse; with touch they are 44 px.
- Not tested on real Safari or on a physical phone or projector.

## Before you merge or present
- `DEMO_MODE` is **on by default**: anyone who can reach the server can open the facilitator side. Set `DEMO_MODE=false` for a real class.
- An existing database keeps its old missions and history; the English demo content is added next to them. For a clean demo run `python seed.py --reset` (**deletes all data**).
- QR cards and bookmarks made with the old page addresses no longer open. PINs still work.
- One PIN-guessing test could fail at random because it used fixed PINs that might belong to a test player; it now picks unused ones.
