# ConstructEd

ConstructEd turns a lesson or a training drill into a crisis-room escape game on any phone. Players scan a QR code, search illustrated rooms, flag evidence, crack combination locks and write answers that are scored on the spot. The teacher or HR facilitator watches the whole room live.

It runs on one computer on the local network: FastAPI, SQLite and plain JavaScript, with no build step and nothing fetched from the internet while you play. Fonts, styles and sounds are all local.

[How it works, with diagrams](HOW_IT_WORKS.md) · [3-minute demo script](DEMO_SCRIPT.md)

## Start (Python 3.11 or newer)

```sh
sh start.sh
```

or step by step:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On Debian / Ubuntu, if `venv` is missing: `sudo apt install python3-venv`. On Windows: `py -m venv .venv`, `.venv\Scripts\activate`, then the same commands.

The terminal prints two addresses: one for this computer (`http://localhost:8000`) and one for phones (`http://192.168.x.x:8000`). The database (`data/constructed.db`) is created and seeded on first start.

> `uvicorn main:app --reload` is handy for development, but it only listens on your own computer. In class, start with `python main.py`, otherwise phones cannot get in.

## For judges: one click

On the landing page, **Launch Instant Demo** puts you in the middle of *Red Monday: Incident Response* with a generated callsign: no account, PIN or code. Two more links start the other missions, and **Open a demo control room** signs you in on the facilitator side of the same demo. All of this exists only while `DEMO_MODE=true`.

## Demo accounts and data

| | |
|---|---|
| Facilitator | `host@demo.io` / `demo1234` (button “Fill in the demo account”) |
| Players with history | PIN `1024` (Alex Carter), PIN `2048` (Maya Bennett) |
| Missions | “Red Monday: Incident Response” (corporate), “The Vanished Manuscript” and “Operation London Express” (education) |

`python seed.py --reset`, with the server stopped, deletes everything and restores the initial data.

## What the player does

- **Reads the situation.** A fixed mission header shows the status of the incident, a clock that shifts from cyan to amber to red, and progress room by room. Past zero it counts overtime and blocks nothing.
- **Works the evidence.** Every room has an illustrated scene and a list of evidence cards with a priority (Critical, High, Routine) and a state (Unread, Inspected, Flagged). What gets inspected goes into the inventory and stays at hand while writing.
- **Finds what is hidden.** Some documents turn over; others have a check button, such as the raw headers of an email.
- **Cracks the lock.** A 3 or 4 digit code is hidden in the evidence. After two hints the player may ask for the code, so nobody gets stuck.
- **Clears the gates in order.** The last gate of a room needs the lock opened. Written answers go into an in-story console with a word counter.
- **Gets a debrief.** Each written answer is broken down into three layers (structure, key concepts, tone) with what was covered, what was missed and the impact on the score. The final report adds the layers up over the mission.

Sound effects are synthesised in the browser and have a visible mute button in the mission header. Evidence, flags, hints and locks never change the score.

On screens 1100 px and wider, the mission is laid out as a two-column desk: briefing and scene on the left, evidence and gates on the right.

## What the facilitator does

- Launches an **anonymous** or **real-name** session and follows progress live (refreshed every 3 seconds), with pause and end.
- **Walkie-talkie:** sends a typed or quick message to every player in the session. It appears within seconds as a banner, with a short beep unless muted. Players who join more than 10 minutes later do not see it.
- **Build with the Assistant:** category, topic, level and tone produce a 3-room draft. With `GEMINI_API_KEY` or `OPENAI_API_KEY` an AI model writes it (check everything it produces, including whether the codes follow from the evidence). Without a key it comes from local templates.
- **Export / Import JSON:** a whole mission in one file of at most 500 KB. Import rejects unknown fields, wrong types and HTML. The file contains answers and codes, so do not send it to players.
- **Projector mode:** large QR code, room code, how many are connected and how many are in each room or finished. No names or scores on screen.
- **Export CSV:** participants, PIN, score per room, total, badges and time (comma-separated, UTF-8).
- **Print / Save PDF:** the session summary or one player's debrief.
- **Edit missions:** story, questions and rubric, plus hints, evidence (with priority) and locks. Missions with answers or an open session are locked; use “Duplicate”.

## Before a class or a workshop

1. The computer and the phones must be on the same network. Some school and company networks block traffic between devices; use a hotspot then.
2. Allow port 8000 through the firewall (Ubuntu: `sudo ufw allow 8000/tcp`).
3. Test once from a phone by scanning the session QR code.
4. **Close the demo access**, otherwise anyone on the network can sign in as facilitator and see the answers. Copy `.env.example` to `.env`, start once, create your own account, then set `DEMO_MODE=false` and `ALLOW_REGISTRATION=false` and restart.
5. QR codes contain the computer's address. If the IP changes, old QR codes stop working, but PINs keep working.

## Access from the internet (reverse proxy or Cloudflare Tunnel)

1. In `.env`: `PUBLIC_BASE_URL=https://constructed.example.com`, `HOST=127.0.0.1`, `DEMO_MODE=false`, `ALLOW_REGISTRATION=false`. **Create your account before you publish the address**: with the demo open, anyone in the world could sign in as facilitator.
2. Cloudflare Tunnel: `cloudflared tunnel --url http://127.0.0.1:8000` for a quick try; for your own domain, a named tunnel pointing at the same URL.
3. With nginx or another proxy, keep the `Host` header and send `X-Forwarded-Proto` and `X-Forwarded-For` (`proxy_set_header Host $host;` and so on).
4. QR codes then use the public address and cookies are marked `Secure`. If the proxy runs on another machine, put its IP in `FORWARDED_ALLOW_IPS`.
5. Start on boot: see [`deploy/constructed.service`](deploy/constructed.service).

## Upgrading from an older version

Stop the server, take a copy (`cp -r data ../constructed-data-backup`), then start the new version. New columns are added without deleting anything, and the demo missions and `host@demo.io` are added if `DEMO_MODE=true`. Missions and history already in the database keep their original text and language. For a clean English demo database, run `python seed.py --reset` (**this deletes all data**).

Page addresses changed to English (`/join`, `/play/…`, `/report/…`, `/sessions`, …). Bookmarks and access-card QR codes made with an older version no longer open; PINs still work.

## How answers are scored (`evaluator.py`)

Deterministic, with no AI during play.

1. **Structure** (20% by default): minimum word count, greeting, sign-off, a verifiable detail.
2. **Key concepts** (the rest): any one alias earns the concept's points; English word stems are compared.
3. **Tone traps:** each forbidden phrase costs 15% of the score by default.

Each question has one attempt. A room's pass mark does not block progress; it only marks the room “Needs work”.

**A limit to know:** the evaluator looks for words and phrases, it does not understand meaning. A string of keywords can earn points. For official grades, read the answers in the debrief.

## Automatic rubric (`rubric_generator.py`) and mission assistant (`wizard.py`)

Used only while you set up content. With `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` the rubric is requested from an LLM; without a key, or on error, a simpler local generator is used. Check the ticks, add aliases and try “Test the rubric on an answer”.

With an API key, the task and ideal answer (rubric) or the topic and notions (assistant) are sent to the chosen provider. Do not send personal data.

## Security and limits

- bcrypt passwords, JWT sessions in HttpOnly cookies, rate limits on password, PIN and code attempts, a strict Content Security Policy.
- **A 4-digit PIN is not a strong password.** A persistent classmate can guess someone else's. Do not attach sensitive data to it. There are at most 10,000 players.
- On the local network the server speaks HTTP. For access from outside, put it behind HTTPS.
- One server process.
- Each facilitator sees only their own sessions and the history from those sessions.
- A skilled player can read the back of a document in the browser before turning it over. Rubrics and lock codes are not sent.

## Tests

```sh
pip install -r requirements-dev.txt
pytest
playwright install chromium
python main.py                      # in one terminal
python tests/e2e_playwright.py      # in another; adds test data to the local database
```

The phone tests use iPhone emulation in Chromium, not Safari.

## Layout

```
main.py  config.py  database.py  models.py  schemas.py  security.py  deps.py
services.py  evaluator.py  rubric_generator.py  wizard.py  mission_io.py
seed.py  export.py  qr.py  netinfo.py
routers/     auth, missions, sessions, player, demo, pages
templates/   Jinja2 pages
static/      CSS, JavaScript, fonts (IBM Plex, OFL licence), Tailwind (MIT licence)
deploy/      systemd service
tests/       pytest + Playwright
```
