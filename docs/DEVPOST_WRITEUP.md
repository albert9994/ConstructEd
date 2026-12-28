# Breakglass: Devpost submission (ConstructEd 2026)

## Fields

**Tagline** (54 of 60 characters)

> In case of emergency, break glass — auditable crisis drills

**Built With** (add as tags)

`python`, `fastapi`, `uvicorn`, `sqlite`, `sqlalchemy`, `pydantic`, `jinja2`, `javascript`, `html5`, `css`, `tailwindcss`, `svg`, `web-audio-api`, `snowball`, `pytest`, `playwright`

**Live Demo**

https://constructed.albert-bobic.club

**Team:** Albert Bobic and Diana Nache

---

## Story (paste everything below this line)

## Inspiration

Most training ends with a quiz. You pick one of four answers, pass, and move on. Real situations do not come with four answers. An email says it is urgent, the evidence is scattered, and someone is waiting for you to write back.

We wanted people to practise that last part: deciding, and then putting the decision into words. Grading those words is the hard bit. By hand it is slow. A raw LLM prompt is quick, but the same answer can get a different score on the next run, and it is hard to show a student or an auditor exactly why.

## What it does

Breakglass turns a lesson or a crisis playbook into an escape room played on phones.

- **Join in seconds.** Scan a QR code, get a 4-digit PIN, pick a callsign. No email, no app. Judges can press **Launch Instant Demo** on [constructed.albert-bobic.club](https://constructed.albert-bobic.club) and drop straight into *Demo Crisis: The Leaked Capstone Deck* (5 minutes) in one tap.
- **Work the room.** Search an illustrated scene, open evidence cards (marked Unread, Inspected or Flagged), turn documents over, check raw email headers.
- **Crack the lock.** A code hidden in the evidence unseals the final gate. Hints are there so nobody stays stuck.
- **Write under pressure.** A clock runs while you write the incident report, the reply to an angry client or the brief for your director.
- **Read your debrief.** Each written answer is scored in three layers: structure, key concepts and tone. You see what you covered, what you missed and what cost you points.
- **Run the room.** The facilitator watches progress live, sees which question trips people up, broadcasts messages to every phone, shows a projector view and exports results to CSV or a printable debrief.

Five ready-made English missions ship pre-loaded: *Demo Crisis: The Leaked Capstone Deck* (5-minute classroom/jury demo, default on Instant Demo), *Zero-Hour Breach: Payment Gateway Outage* (18-minute corporate SOC & boardroom crisis), *Red Monday: Incident Response*, *The Vanished Manuscript*, and *Operation London Express*. Missions can also be imported and exported as strictly validated JSON.

## How we built it

- **Server:** FastAPI with SQLite in WAL mode (`busy_timeout` + connection pooling for concurrent rooms) through SQLAlchemy, strict Pydantic validation, one process on one machine.
- **Interface:** Jinja2 templates and vanilla JavaScript, with a local Tailwind build. Scenes are SVG and sounds are generated with the Web Audio API. There are no external CDNs, fonts or images.
- **Evaluator:** plain, deterministic Python (English).
  1. *Structure* checks length, greeting, sign-off and a verifiable detail.
  2. *Key concepts* matches word stems (Snowball) against the aliases the author listed.
  3. *Tone traps* take points for blame-shifting, panic or dismissive phrases.

  It calls no model. In our benchmark it evaluated an answer in about 0.3 ms (median, one server CPU core, network not included).
- **Authoring:** a wizard drafts a three-room mission from local templates, or with Gemini or OpenAI if you add your own key. A person reviews it before anyone plays. AI never grades.
- **Testing:** 101 automated pytest tests (covering API security, 3-layer grading across scenarios, and 10 simultaneous judges launching Instant Demo), plus a Playwright end-to-end run on iPhone emulation, 375×812 and 1440×900.

## Challenges we ran into

- **Being honest about keyword grading.** Deterministic scoring is consistent and explainable, but it does not understand meaning. When we tried a string of keywords with a greeting and a sign-off, it got full marks. So the facilitator can read every answer word for word, and we present the score as fast, traceable feedback, not as a final judgment.
- **Keeping secrets off the phone.** Lock codes, rubrics and sealed gates stay on the server until the player earns them.
- **A shared room is a hostile environment.** We added rate limits for PIN and code guessing, tested double taps, identical nicknames and paused sessions, and escaped everything players type.
- **Phones have opinions.** Sound on iOS only starts after a touch, small screens punish every extra line in the header, and the same screen still has to work on a projector.

## Accomplishments we're proud of

- A debrief that shows its working: every point traces back to a check, a concept or a tone trap.
- One click from the landing page to a live incident.
- The whole room runs from one laptop on a local network.
- Our end-to-end run finishes with no console errors, no failed requests and no external requests.

## What we learned

- Where AI sits matters. It is useful for drafting content that a person then checks. For grading, we preferred something we can explain line by line.
- Atmosphere does real work. A clock and a flagged email change how carefully people read.
- Saying what a tool cannot do is part of building it.

## What's next for Breakglass

- Pilots with real classes and onboarding groups.
- A check against keyword stuffing, and word stemming for more languages.
- Team rooms where each player holds different clues.
- Gradebook export for learning platforms such as Moodle.
- A shared library of scenario packs.
