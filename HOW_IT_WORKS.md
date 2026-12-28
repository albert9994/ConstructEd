# How ConstructEd works

## A player's path

```mermaid
flowchart TD
    subgraph author["Preparation (facilitator)"]
        edit["Mission editor:<br>rooms, evidence, lock code, hints, rubric"]
        ai["Assistant: AI model (optional) or local templates<br>(mission draft and rubric; the author checks them)"]
        ai -.-> edit
        file["JSON file<br>(export / import)"] <--> edit
    end
    edit --> live["Live session: code + QR"]
    live --> auth["Passwordless entry:<br>QR or code, then a 4-digit PIN"]
    demo["Instant Demo<br>(DEMO_MODE only)"] --> scene
    auth --> mode{"Mode chosen at launch"}
    mode -->|Anonymous| nick["Callsign"]
    mode -->|Real names| real["Real name"]
    nick --> scene
    real --> scene
    subgraph room["One room (repeats)"]
        scene["Scene and evidence cards"] --> inv["Inventory<br>(turned ticket, email headers, log)"]
        inv --> chest["Lock with a 3 or 4 digit code"]
        scene --> gates["Gates cleared in order"]
        chest -->|unseals the last gate| gates
    end
    gates --> eval
    subgraph eval["Deterministic 3-layer evaluation"]
        s1["1. Structure"] --> s2["2. Concepts and aliases"] --> s3["3. Tone traps"]
    end
    eval --> report["Visual debrief"]
    report --> out["Live dashboard, projector mode,<br>CSV, PDF, history per PIN"]
```

No AI model is called during play. The same answer always gets the same score.

## What the browser knows and what stays on the server

```mermaid
sequenceDiagram
    participant P as Phone
    participant S as Server (FastAPI)
    participant D as SQLite
    P->>S: GET /api/play/{id}
    S->>D: current room and progress
    S-->>P: story, evidence, active gate (no rubric, no lock code)
    P->>S: POST /discover (inspected, turned, checked, flagged)
    S->>D: progress_json
    P->>S: POST /chest {code}
    S-->>P: closed or open (the secret file arrives only on opening)
    P->>S: POST /answer
    S->>D: the evaluator's score
    S-->>P: debrief and the next gate
```

- **The lock** seals only the last gate of a room, and the server enforces it. After two hints the player may ask for the code, so nobody gets stuck during a lesson. The lock does not change the score; the “Safecracker” badge is given only if every lock was opened without the code being shown.
- **Refresh or another phone:** inspected and flagged evidence, the opened lock and the answers are in the database. An unsent draft, the hint level and the mute choice stay in that browser.
- **Flagging is not reading:** a flagged card stays “unread” until it is opened.
- **The back of a document** reaches the browser with the evidence. Someone who opens developer tools can read it; the lock code itself is not sent.

## Walkie-talkie

The facilitator's message is stored on the session (text, sequence number, time). Phones pick it up with the status poll they already run every 4 seconds, so no WebSockets are needed. A dismissed banner stays dismissed in that browser; a new message opens it again. Only the latest message is kept.

## Components

| File | Role |
|---|---|
| `routers/player.py` | the game: state, discoveries, lock, answers, advancing |
| `routers/demo.py` | Instant Demo and the demo control room (DEMO_MODE only) |
| `routers/sessions.py`, `export.py` | live sessions, projector, CSV |
| `services.py`, `evaluator.py` | scoring, badges, progress, debrief |
| `mission_io.py`, `wizard.py` | strictly validated export / import and mission drafts |
| `seed.py` | the demo missions: scenes, evidence, codes, hints |
| `static/js/play.js`, `scenes.js` | the mission screen and the SVG drawings |
| `static/js/feedback.js`, `report.js` | the 3-layer debrief and the final diagnostic |
| `static/js/sound.js`, `confetti.js` | synthesised sound (Web Audio) and confetti, no external files |

Everything is served locally: no CDNs, and no fonts or images fetched from the internet.
