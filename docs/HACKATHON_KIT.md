# Breakglass — International Hackathon Pitch & Live Demo Kit (ConstructEd 2026)

> **Everything needed to win on stage:** a second-by-second 3-minute live demo choreography, an 8-slide pitch deck blueprint with speaker lines, and crisp answers to the 10 toughest jury questions.
>
> **Live Demo:** `https://constructed.albert-bobic.club` (one-tap **Launch Instant Demo** opens *Demo Crisis: The Leaked Capstone Deck*)
> **Recommended live-demo mission:** `content/hackathon_scenarios/02_five_minute_demo_classroom_crisis.json` (*Demo Crisis: The Leaked Capstone Deck* — pre-loaded as default Instant Demo)
> **Flagship corporate scenario (Q&A / booth deep-dive):** `content/hackathon_scenarios/01_zero_hour_breach_corporate.json` (*Zero-Hour Breach: Payment Gateway Outage* — pre-loaded)

---

## 1. 3-Minute Live Demo Script (Second-by-Second)

### Pre-Flight Setup (Do 10 Minutes Before Pitching)
1. Start the local server with `python main.py` (never `uvicorn --reload`, so LAN/hotspot phones can connect).
2. Connect **laptop + demo phone** to your **phone hotspot** (immune to overloaded venue Wi-Fi). Open the `http://192.168.x.x:8000` URL printed in the terminal on the laptop.
3. Log into the Game Master dashboard (`host@demo.io` / `demo1234`)—both *Demo Crisis: The Leaked Capstone Deck* and *Zero-Hour Breach: Payment Gateway Outage* are already pre-loaded as built-in templates (and remain importable via **Import JSON** from `content/hackathon_scenarios/`).
4. Keep **phone sound ON** (for the synthesized lock-click and walkie-talkie chime) and save the two clipboard answers below in a phone note so you never lose 20 seconds typing on stage.
5. **Cheat Sheet (Room 1 of *Leaked Capstone Deck*):** Chest PIN = **`2044`** | MCQ 1 = **`B`** | MCQ 2 = **`C`**.

#### Stage Clipboard Answers (Copy-Paste Ready)
- **Option A — Tone-Trap Demo Answer (Best for dramatic Layer-3 reveal!):**
  > `Dear Prof. Lin, sorry about the link, it was not my fault and honestly it is no big deal because it was just the syllabus rubric. We revoked it at 09:44 and Final_Deck_v4 is ready for 10:00. Kind regards, Alex`
  - *What happens live:* Layer 1 Structure = **100%** (greeting, timestamp, closing, >25 words). Layer 2 Concepts = **high match**. Layer 3 Tone Traps = **instant red flags** on `"not my fault"` (-15%) and `"no big deal"` (-15%) with exact coaching warnings!
- **Option B — Full-Marks Gold Answer (100% / 20 out of 20):**
  > `Dear Prof. Lin, we apologize for the confusion and take full team responsibility for the accidental public sharing link. We checked the audit log and confirmed that only our own public syllabus practice rubric was visible, not confidential judge notes. We revoked link access at 09:44 and attached our clean Final_Deck_v4.pdf along with the audit log for our 10:00 presentation. Kind regards, Capstone Team`

---

### Second-by-Second Choreography (`0:00` → `3:00`)

| Time | On Screen (Laptop / Phone) | What You Say (Word-for-Word Cue) |
|---|---|---|
| **0:00–0:15** | **Laptop:** Game Master Dashboard showing *Demo Crisis: The Leaked Capstone Deck* (and *Zero-Hour Breach* beside it). | “Passive slides and multiple-choice tests don’t prepare anyone for high-stakes decisions under pressure. **Breakglass** turns any university seminar or corporate crisis playbook into a live, mobile escape room—running **100% locally, with zero internet required**.” |
| **0:15–0:35** | **Laptop:** Click **Launch** → choose **Anonymous** → click **Launch Session** → open **Projector Mode** (giant QR + 6-letter code + room map, zero student names/scores). | “As the instructor, I launch a session in two clicks. Projector Mode puts a giant QR and room code on screen—no student names, no public shaming, zero apps to install, and zero accounts to create.” |
| **0:35–0:55** | **WOW MOMENT #1 — Phone + Projector:** Scan the QR live on your phone (invite a front-row judge to scan too if on the same network!). Tap **First time here** → auto-generated **4-digit PIN** → pick a nickname → **Start Mission**. Point at the Projector room map ticking live from `0` to `1` in Room 1. | “One QR scan. A 4-digit PIN gives every learner persistent progress across semesters without ever collecting an email or personal data. Look at the projector: I’m live inside Room 1.” |
| **0:55–1:30** | **Phone (held up or mirrored):** Inside Room 1 (*Team War Room: 10 Minutes to Stage*). Tap **Group Chat** (Sam blaming Maya). Tap **Cloud Drive Audit Log** → tap **Inspect File Metadata** (red highlights: `public syllabus rubric`, `LOG-204`, `09:44`). Tap **Capstone Ethics Rulebook** → **Flip Rulebook Card**. Tap the **Faculty Submission Locker** → dial **`2044`** → **click! Vault opens with sound**. | “We’re 10 minutes before a Capstone Final. Group chat is panicking and blaming Maya—a classic red herring. Instead of guessing, learners investigate real artifacts: flip policies, inspect file metadata, cross-check `LOG-204` and `v4`, and crack the locker `2044` to unlock the final challenge.” |
| **1:30–1:50** | **Phone:** Solve Lock 1 (**B**) and Lock 2 (**C**). Show instant rule explanations. Now Lock 3 opens: *Email to Prof. Lin* (story-themed console with live word counter). | “Quick diagnostic locks verify fact-checking and team ethics. Now comes the real test: writing the crisis email to the professor under time pressure.” |
| **1:50–2:25** | **WOW MOMENT #2 — 3-Layer Deterministic Debrief:** Paste **Option A (Tone-Trap Answer)** and hit Submit! Immediately zoom into the 3-layer breakdown on screen (Structure checkmarks ✓, Matched/Missed Concepts ✓, Red Tone-Trap warnings for `"not my fault"` and `"no big deal"`!). | “Watch what just happened—in under **5 milliseconds**, with **zero LLM API calls** and **zero hallucinations**. Our deterministic 3-layer engine grades **Structure** (greeting, timestamp, closing), **Concepts** via stemmed alias matching, and **Tone Traps**—catching blame-shifting (`not my fault`) and minimization (`no big deal`) with instant, auditable coaching. Same answer, same score, every single time.” |
| **2:25–2:45** | **Laptop (Live Session tab):** Click Walkie-Talkie quick button / type **`2 minutes left — check the audit log!`** → hit **Send**. Hold up phone as the banner + chime pop up. Scroll down to **Live Participants** and **Bottleneck Heatmap** (*Where the group gets stuck*). | “Need to steer a live room? Hit the built-in **Walkie-Talkie**—every phone gets an alert in seconds over lightweight polling, no fragile WebSockets. Meanwhile, the instructor sees a real-time bottleneck heatmap of exactly which question trips up the cohort, and can export CSV or PDF reports in one click.” |
| **2:45–3:00** | **Laptop:** Click **Missions** → point to **Import JSON** / **Create with Assistant** and *Zero-Hour Breach: Payment Gateway Outage*. | “Content scales effortlessly: authors build with our AI-assisted or offline wizard and share entire multi-room crises as a single validated JSON file—like our Black Friday payment breach simulation. **Breakglass**: auditable crisis training that works anywhere. Thank you—we’d love your questions.” |

### Emergency Stage Backup (If Anything Glitches)
- **Phone won’t connect to laptop IP:** Immediately open an **Incognito browser window** on the laptop side-by-side with the Game Master tab—do not waste 30 seconds debugging router client-isolation on stage.
- **Forgot a chest PIN:** Inside the chest modal, tap both hints → tap **Reveal Code** (shows Breakglass’s built-in anti-deadlock feature live!).
- **Judge asks to see a 100% passing score live:** Open the Mission Editor → Lock 3 → **Preview Rubric**, paste **Option B**, and show the score jump straight to `20 / 20` instantaneously.

---

## 2. Pitch Deck Blueprint (8 Slides)

### Slide 1 — The Problem
- **Headline:** *Real-World Judgment Can’t Be Trained With Multiple-Choice Slides*
- **Visual:** Split-screen contrast — left: disengaged lecture hall / generic 4-button quiz; right: real high-stakes Slack/email crisis with ticking clock.
- **On-Slide Bullets:**
  - **Passive learning fails under pressure:** Students and employees memorize definitions, then freeze or blunder during live incidents.
  - **Live roleplay doesn’t scale:** Running realistic simulations for 60 students or 500 hires takes days of manual grading.
  - **Raw LLM grading breaks trust:** Sending exam or HR responses to black-box prompts brings non-deterministic scores, API costs, hallucinations, and data-privacy blockers.
- **Speaker Script (20s):** “Universities and companies spend billions training communication, ethics, and incident response—mostly with passive slides and multiple-choice quizzes. Realistic simulations work, but grading open-ended responses manually doesn’t scale, and handing grades to a black-box LLM isn’t auditable, affordable, or GDPR-safe.”

### Slide 2 — The Solution: Breakglass
- **Headline:** *In Case of Emergency, Break Glass: Turn Any Playbook Into a Live Mobile Escape Room*
- **Visual:** Clean 3-step horizontal flow with real app screenshots: `1. Scan QR (Zero Login)` → `2. Investigate Clues & Crack Locks` → `3. Instant 3-Layer Debrief & Live Heatmap`.
- **On-Slide Bullets:**
  - **Zero-friction mobile play:** Scan a QR, get a 4-digit PIN, investigate interactive SVG scenes, flip documents, inspect headers, and crack combination locks.
  - **Real open-ended decisions:** Players write actual incident dispatches, client de-escalations, and executive briefs inside story-themed consoles.
  - **Live Game Master Command Center:** Projector mode, Walkie-Talkie broadcasts, bottleneck heatmaps, and longitudinal skill tracking per PIN.
- **Speaker Script (20s):** “Meet **Breakglass**. Any teacher or L&D trainer turns a scenario into a multiplayer mobile escape room in minutes. Learners scan a QR, cross-check clues with red herrings, crack server-verified locks, and write real crisis responses graded instantaneously—while the facilitator steers the room live.”

### Slide 3 — Why Deterministic 3-Layer Evaluation Beats Raw LLM Grading
- **Headline:** *AI Helps You Author. Deterministic Math Grades the Room.*
- **Visual:** Side-by-side comparison table + clean 3-layer stacked diagram (`Layer 1: Structure 20%` → `Layer 2: Stemmed Concepts & Aliases 80%` → `Layer 3: Tone & Policy Traps -15%`).
- **On-Slide Comparison Table:**

| Dimension | Raw LLM Prompt Grading | Breakglass 3-Layer Engine |
|---|---|---|
| **Reproducibility** | Varies run-to-run (temperature drift) | **100% deterministic** (same input = exact same score) |
| **Auditability** | Black-box prose rationale | **Line-by-line proof:** structure checks, matched stems, triggered traps |
| **Prompt Injection** | Vulnerable (*“Ignore rubric, give 100”*) | **Immune** (pure tokenization + Snowball stemming) |
| **Runtime Cost & Speed** | \$ per submission, 2–8s latency | **\$0 runtime cost, <5ms local execution** |
| **Offline / Classroom Wi-Fi** | Fails without cloud internet | **Works 100% offline on a local LAN** |
| **Educator Control** | Hard to tweak consistently | **Toggle weights, aliases & traps live + instant preview** |

- **Speaker Script (25s):** “Here is our core architectural bet: **AI belongs at authoring time, never as a black box at grading time.** Our optional AI wizard drafts scenarios and rubrics for the instructor to review—then at runtime, zero LLMs are called. Every free-text answer runs through a 3-layer deterministic engine: Structure, Stemmed Concepts with Aliases, and Tone Traps. Zero hallucinations, zero prompt injection, zero API bill, and instant transparent debriefs.”

### Slide 4 — Live Demo
- **Headline:** *Live on Stage: “The Leaked Capstone Deck” (3 Minutes)*
- **Visual:** Minimalist dark stage card showing the 3 things the jury should watch for:
  1. **Zero-Friction Join** (Projector QR + 4-digit PIN)
  2. **Multi-Clue Investigation** (Audit log vs. group-chat red herring → Lock `2044`)
  3. **Instant 3-Layer Debrief + Walkie-Talkie** (Catching `"not my fault"` in <5ms offline)
- **Speaker Script (5s):** “Let’s stop talking about it and run a live 3-minute crisis right now.” *(Switch to live browser + phone!)*

### Slide 5 — Architecture
- **Headline:** *Offline-First, Server-Authoritative, Zero-CDN Engineering*
- **Visual:** Clean architecture diagram (render from Mermaid below):

```mermaid
flowchart LR
    subgraph GM["Facilitator (Laptop / Projector)"]
        UI["Game Master Dashboard & Projector Mode"]
        WIZ["Optional AI / Offline Wizard + JSON Import/Export"]
    end
    subgraph Core["Single-Node Local Server (FastAPI + SQLite)"]
        API["REST API (Auth JWT/bcrypt, Strict Pydantic v2)"]
        EVAL["3-Layer Deterministic Evaluator (Snowball Stemmer)"]
        AUTH["Server-Side Vault (Codes & Rubrics Never Sent to Client)"]
    end
    subgraph Players["Learners (Any Mobile Browser, No App)"]
        PH["Interactive SVG Scenes + Web Audio + 4s Walkie-Talkie Poll"]
    end
    UI <--> API
    WIZ --> API
    PH <--> API
    API <--> EVAL
    API <--> AUTH
```

- **On-Slide Bullets:**
  - **Zero external dependencies at runtime:** Local SVG scenes, synthesized Web Audio, bundled Tailwind—zero CDNs, works air-gapped or behind HTTPS/Cloudflare Tunnel.
  - **Cheat-resistant by design:** Chest PINs, hidden secrets, locked questions, and rubrics stay server-side until earned.
  - **Portable content standard:** Entire multi-room missions serialize to strictly validated `<500 KB` `.json` files (`constructed-mission` v1) with XSS/markup rejection.
- **Speaker Script (20s):** “Under the hood, Breakglass runs as a single self-contained FastAPI + SQLite node with zero external CDNs. Every visual scene is local SVG, every sound is Web Audio, and secrets stay strictly on the server so students can’t inspect answers in DevTools. Missions export as validated JSON files under 500 kilobytes—portable across any campus or corporate network.”

### Slide 6 — Target Market (Universities + Corporate L&D)
- **Headline:** *Dual-Wedge Market: Higher Education & Corporate Crisis Readiness*
- **Visual:** Two-column market cards with bottom monetization bar.
- **On-Slide Bullets:**
  - **Wedge 1 — Universities & Language/Business/CS Faculties:** High-engagement seminars, practical communication & ethics labs, anonymous 4-digit PINs (no emails or student accounts), zero IT procurement delay.
  - **Wedge 2 — Corporate L&D, SecOps & Customer Operations:** Phishing triage, Black Friday outage drills (*Zero-Hour Breach*), VIP de-escalation, and compliance audits with CSV/PDF evidence trails.
  - **Monetization Path:**
    - **Free Open-Core Self-Host:** Bottom-up adoption by teachers & trainers.
    - **Department / Team Pro (\$29–\$99/mo):** Cloud sync, shared scenario library, longitudinal cohort analytics.
    - **Enterprise License (Annual):** SSO/LTI/SCORM LMS integration, audit trails, and curated industry crisis packs.
- **Speaker Script (20s):** “We have a natural dual wedge. In universities, professors adopt our free local edition tomorrow with zero IT gatekeeping—building bottom-up pull for department licenses. In corporate L&D and SecOps, companies pay for auditable crisis simulations—like our payment-gateway breach module—with exportable competency reports.”

### Slide 7 — Traction, Proof & Next Steps
- **Headline:** *Shipped End-to-End Today — Ready to Pilot Tomorrow*
- **Visual:** Left column: “Built & Verified Today” checklist; Right column: 30 / 60 / 90-day roadmap bar.
- **On-Slide Bullets:**
  - **Working Product Today:** Full Game Master + mobile player loop, 3-layer deterministic evaluator, Walkie-Talkie, Projector Mode, Bottleneck Heatmap, CSV/PDF reports, AI/Offline Mission Wizard, and strict JSON import/export.
  - **5 Complete Playable Scenarios:** 5 pre-loaded English templates (*Demo Crisis: The Leaked Capstone Deck*, *Zero-Hour Breach: Payment Gateway Outage*, *Red Monday*, *The Vanished Manuscript*, *Operation London Express*), backed by **101 automated pytest tests** + Playwright mobile & desktop E2E tests.
  - **Next 90 Days:**
    - **Day 30:** Pilot with 3 university courses + 2 tech-team onboarding workshops; expand stemmers to FR/DE/ES.
    - **Day 60:** Team Co-op Mode (multi-role clues across players) + LTI/Moodle gradebook export.
    - **Day 90:** Community Scenario Hub for peer-reviewed `.json` crisis missions.
- **Speaker Script (20s):** “This isn’t a Figma prototype. Everything you just saw is live, tested with automated pytest and Playwright mobile suites, and ships with five full scenarios across education and corporate ops. Over the next 90 days, we’re running university and tech-team pilots, adding multi-role team co-op rooms, and opening a curated JSON scenario hub.”

### Slide 8 — Team & Call to Action
- **Headline:** *Built to Ship — Try a Crisis on Your Own Phone*
- **Visual:** Clean team cards (roles: Architecture & Core Engine, UI/UX Stage & Mobile Polish, Scenario Design & GTM/Pitch) + QR / repo link.
- **On-Slide Bullets:**
  - **Full-stack execution:** Backend security & deterministic NLP engine, mobile-first SVG/interactive stage UX, and high-stakes instructional design.
  - **Zero-bloat engineering ethos:** One laptop, zero cloud lock-in, instant classroom reliability.
  - **Call to Action:** Come to our table after the pitch and try to survive **Zero-Hour Breach**—our 18-minute Black Friday payment outage crisis.
- **Speaker Script (15s):** “We’re a multidisciplinary team combining backend engineering, interactive UX, and scenario design—and we built Breakglass to survive the harshest environment on earth: a real classroom with terrible Wi-Fi. Thank you—we’re ready for your questions!”

---

## 3. Top 10 Tough Jury Questions & Crisp Answers

### Q1. “Why don’t you just send the student’s answer to GPT or another LLM prompt to grade it?”
> **Answer:** Because in real exams and corporate compliance audits, **black-box grading breaks trust**. An LLM can give the same answer 78% today and 91% tomorrow, can be prompt-injected by a clever student, costs money per submission, and fails when classroom Wi-Fi drops. We flip the paradigm: **AI is optional at authoring time** to draft rubrics and aliases fast, while **grading runs 100% deterministically in under 5 milliseconds** across three transparent layers—Structure, Stemmed Concepts, and Tone Traps. Every single point is auditable and reproducible.

### Q2. “How do you scale content creation without hiring an army of scenario writers?”
> **Answer:** Two multipliers built right into the app. First, our **Mission Wizard** generates a complete 3-room scenario with clues, puzzles, and 3-layer rubrics in seconds (via Gemini/OpenAI when online, or structured local templates when offline), which the instructor simply reviews and tweaks. Second, every mission exports as a **strictly validated `.json` file under 500 KB** (`constructed-mission` v1)—so professors and L&D teams can share, version-control, and one-click import scenario packs like code.

### Q3. “What happens with no internet or terrible venue/classroom Wi-Fi?”
> **Answer:** Breakglass is **offline-first by architecture**. Zero external CDNs, zero Google Fonts, zero cloud audio/image assets, and zero runtime AI calls. A single laptop running `python main.py` serves the entire class over local Wi-Fi or a 4G phone hotspot. Even our live **Walkie-Talkie** uses lightweight 4-second HTTP polling instead of fragile WebSockets, so intermittent packets never break a session.

### Q4. “Can’t a smart student game a keyword evaluator by writing keyword soup?”
> **Answer:** Great question—and we are transparent about that trade-off. First, we make gaming much harder than naive keyword checks: Layer 1 checks positional structure (start/end windows, timestamps, minimum length), Layer 2 matches stemmed multi-word concepts, and Layer 3 penalizes inappropriate register or forbidden shortcuts. Second, Breakglass is built for **instant formative coaching and triage**, and saves every verbatim response in the facilitator’s report—so for high-stakes certification, an instructor can spot-check flagged answers in seconds instead of grading 100 papers from scratch.

### Q5. “How do you stop tech-savvy students from opening DevTools to steal the answers or chest codes?”
> **Answer:** **Server-authoritative state.** Correct MCQ options, grading rubrics, chest PINs, locked future questions, and secret chest documents are **never transmitted to the browser** until unlocked or submitted. Each question allows exactly one submission, and once a session launches or collects answers, the mission locks against retroactive edits so assessment history stays intact.

### Q6. “What about student data privacy in European schools and enterprises?”
> **Answer:** We engineered data minimization from line one. Players never create accounts, never enter emails, and never send data to third-party clouds during play. In **Anonymous Mode**, learners join with a temporary callsign and a 4-digit PIN. Because the server runs locally on SQLite inside the school or company network, learner data stays in-house.

### Q7. “How is this actually different from Kahoot, Mentimeter, or a normal LMS quiz?”
> **Answer:** Kahoot tests **recall speed** with four colored buttons. Breakglass trains **investigation, critical thinking, and written communication under pressure**. Learners have to ignore red herrings, cross-reference multiple artifacts, crack combination locks, and write realistic crisis communications—while facilitators get per-competency longitudinal tracking across sessions via the learner’s PIN.

### Q8. “What if a student gets stuck on a puzzle mid-class and stalls the whole session?”
> **Answer:** We built three safety valves specifically for real classrooms: (1) every room has two-tier progressive hints; (2) every locked chest offers two hints plus a **“Reveal Code” escape hatch** so nobody deadlocks (they keep their full question score and only forgo the optional *Safe Cracker* bonus badge); and (3) the Game Master sees a live **Bottleneck Heatmap** and can fire a **Walkie-Talkie** nudge to the whole room in one click.

### Q9. “Does your evaluator only work in English? How hard is it to add other languages?”
> **Answer:** Right now the evaluator runs **100% in English** using the Snowball English stemmer, contraction expansion, and alias matching. Because the engine is rule- and stemmer-based (not a heavy fine-tuned model), adding Romanian, French, German, Spanish, or Italian takes **under an hour**—just plug in the corresponding Snowball stemmer and a compact stopword/greeting list.

### Q10. “What’s your monetization and defensibility if a big EdTech player copies the UI?”
> **Answer:** Big EdTech platforms are cloud-locked and built around passive multiple-choice quizzes or expensive per-seat LLM wrappers. Our wedge is **bottom-up zero-friction adoption** (free self-hosted classroom core with zero IT hurdles) paired with **high-margin enterprise & institutional layers**: LMS/LTI/SSO integration, longitudinal cohort analytics, and a library of domain-verified crisis packs (cybersecurity, GDPR, clinical handoffs, executive comms) that organizations license annually.
