"""End-to-end browser test. Start the server (DEMO_MODE=true), then:

    pip install -r requirements-dev.txt && playwright install chromium
    python tests/e2e_playwright.py [http://localhost:8000] [screenshot_dir]

Creates sessions and players in the database of the server under test.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import expect, sync_playwright  # noqa: E402

import seed  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
problems: list[str] = []


def watch(page, who: str) -> None:
    page.on("console", lambda m: problems.append(f"{who} console [{m.type}]: {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: problems.append(f"{who} JS exception: {e}"))
    page.on("response", lambda r: problems.append(f"{who} HTTP {r.status}: {r.url}") if r.status >= 400 else None)
    page.on("request", lambda r: problems.append(f"{who} external request: {r.url}") if r.url.startswith(("http://", "https://")) and not r.url.startswith(BASE) else None)
    page.on("requestfailed", lambda r: problems.append(f"{who} failed request: {r.url} {r.failure}") if "ERR_ABORTED" not in (r.failure or "") else None)


def shot(page, name: str, *, full: bool = True) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.wait_for_timeout(450)  # let the entry animations finish
        page.screenshot(path=SHOTS / f"{name}.png", full_page=full)


def no_side_scroll(page, name: str) -> None:
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if overflow > 1:
        problems.append(f"{name}: the page overflows horizontally by {overflow}px")


def enter_code(page, code: str) -> None:
    for index, digit in enumerate(code):
        page.locator(f'[data-dial="{index}"]').press(digit)
    page.locator("#chest [data-try]").click()


def crack_chest(page, room_spec, shots: str = "") -> None:
    """A wrong code first, then the right one; the secret file lands in the inventory."""
    chest = seed.DOSSIERS[room_spec["title"]]["chest"]
    code = chest["code"]
    page.locator(".hotspot.is-chest").click()
    dialog = page.locator("#chest")
    expect(dialog.locator(".dial")).to_have_count(len(code))
    expect(dialog).not_to_contain_text(chest["secret_title"])
    dialog.locator('[data-step="0:1"]').click()  # the dial also turns with its buttons
    expect(dialog.locator('[data-dial="0"]')).to_have_text("1")
    enter_code(page, "9" * len(code))
    expect(dialog.locator(".chest-message")).to_contain_text("Wrong code")
    no_side_scroll(page, "lock")
    if shots:
        shot(page, shots + "-lock-wrong", full=False)
    enter_code(page, code)
    expect(dialog.locator(".chest-card.is-open")).to_contain_text(chest["secret_title"])
    if shots:
        shot(page, shots + "-lock-open", full=False)
    dialog.locator("[data-close-chest]").click()
    expect(dialog).to_be_hidden()
    expect(page.locator(".hotspot.is-chest")).to_contain_text("Open ✓")
    expect(page.locator("#inventory")).to_contain_text(chest["secret_title"])


def answer_room(page, room_spec, check_refresh: bool = False, shots: str = "", chest_done: bool = False) -> None:
    """Solve the gates in order; the unlock screen must appear at the end."""
    questions = room_spec["questions"]
    for index, spec in enumerate(questions):
        if index == len(questions) - 1 and not chest_done:
            expect(page.locator(".lock.needs-chest")).to_have_count(1)
            expect(page.locator("form[data-question]")).to_have_count(0)
            crack_chest(page, room_spec, shots)
        expect(page.locator(".lock.is-active")).to_have_count(1)
        expect(page.locator(".lock.is-locked")).to_have_count(len(questions) - index - 1)
        form = page.locator("form[data-question]")
        expect(form).to_have_count(1)
        if spec["q_type"] == "free_text":
            text = spec["rubric_json"]["ideal_answer"]
            counter = form.locator("[data-count]")
            form.locator("textarea").fill("abc")
            expect(counter).to_contain_text("1 of at least")
            expect(counter).not_to_have_class(re.compile("is-ready"))
            form.locator("textarea").fill(text)
            expect(counter).to_have_class(re.compile("is-ready"))  # green once min_words is reached
            if shots:
                shot(page, shots + "-console")
            if check_refresh:
                page.reload()
                expect(page.locator("form[data-question] textarea")).to_have_value(text)
        else:
            page.locator(f'input[name="answer"][value="{spec["correct_option_id"]}"]').check()
        form.locator(".btn-primary").click()
        expect(page.locator(".lock.just-unlocked")).to_have_count(1)
        if shots and spec["q_type"] == "free_text":
            shot(page, shots + "-feedback")
        page.locator("[data-continue]").click()
        if check_refresh and index == 0:
            page.reload()  # refresh in the middle of a room
            expect(page.locator(".lock.is-open")).to_have_count(1)
            expect(page.locator(".lock.is-open")).to_contain_text("10 / 10 pts")
    expect(page.locator("#unlock")).to_be_visible()


def spot(page, title: str):
    return page.locator(".hotspot", has_text=title)


def open_probe(page, title: str, *, expected: str, flip: str = "", shots: str = "") -> None:
    spot(page, title).click()
    expect(page.locator("#clue")).to_be_visible()
    expect(page.locator("#clue")).to_contain_text(expected)
    no_side_scroll(page, f"evidence {title}")
    if shots:
        shot(page, shots, full=False)
    if flip:
        back = page.locator("#clue .face-back")
        expect(back).to_be_hidden()
        page.locator("#clue [data-flip]").click()
        expect(back).to_be_visible()
        expect(back).to_contain_text(flip)
        if shots:
            shot(page, shots + "-back", full=False)
    page.locator("#clue [data-close-clue]").click()
    expect(page.locator("#clue")).to_be_hidden()
    expect(spot(page, title)).to_contain_text("Inspected")
    expect(page.locator("#inventory")).to_contain_text(title)


# "iphone" is Chromium emulation (screen, touch, user agent), not real Safari.
def spam_report(browser, teacher, device: str) -> None:
    """A zero-point answer: the message is honest and addresses the right reader."""
    api = teacher.request
    mission = next(m for m in api.get(BASE + "/api/missions").json() if m["is_template"] and m["title"] == seed.LONDON["title"])
    session = api.post(BASE + "/api/sessions", data={"mission_id": mission["id"], "identity_mode": "anonymous"}).json()
    context = browser.new_context()
    page = context.new_page()
    watch(page, "spam")
    page.goto(BASE + "/join")
    page.request.post(BASE + "/api/player/new")
    pid = page.request.post(BASE + "/api/join", data={"code": session["session_code"], "display_name": f"Zero {device}"}).json()["participant_id"]
    code = seed.DOSSIERS[seed.LONDON["rooms"][0]["title"]]["chest"]["code"]
    page.request.post(f"{BASE}/api/play/{pid}/chest", data={"room_index": 0, "code": code})
    questions = page.request.get(f"{BASE}/api/play/{pid}").json()["room"]["questions"]
    for question, answer in zip(questions, ["A", "A", "hhhjh"]):
        page.request.post(f"{BASE}/api/play/{pid}/answer", data={"question_id": question["id"], "answer": answer})
    api.post(f"{BASE}/api/sessions/{session['id']}/status", data={"status": "completed"})

    page.goto(f"{BASE}/report/{pid}")
    expect(page.locator("#report")).to_contain_text("Incomplete response")
    expect(page.locator("#report")).to_contain_text("What you missed")
    expect(page.locator("#report")).to_contain_text("You wrote 1 word.")
    expect(page.locator("#report")).not_to_contain_text("Right direction")
    teacher.goto(f"{BASE}/results/{pid}")
    expect(teacher.locator("#report")).to_contain_text("What they missed")
    expect(teacher.locator("#report")).to_contain_text("The player wrote 1 word.")
    expect(teacher.locator("#report")).not_to_contain_text("You wrote")
    context.close()


def museum_run(teacher, phone, device: str) -> None:
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="Vanished Manuscript").filter(has_text="Template").get_by_role("button", name="Launch", exact=True).click()
    teacher.get_by_role("button", name="Launch session").click()
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    phone.goto(f"{BASE}/join?code={teacher.locator('#code').inner_text()}")
    phone.locator("#name").fill(f"Detective {device}"[:24])
    phone.get_by_role("button", name="Start the mission").click()
    expect(phone.locator(".hotspot")).to_have_count(4)
    shot(phone, f"{device}-11-museum")
    no_side_scroll(phone, "museum room 1")
    spot(phone, "Curator's email").click()
    phone.get_by_role("button", name="Read the postscript").click()
    expect(phone.locator("#clue .face-back")).to_contain_text("last check")
    phone.locator("#clue [data-close-clue]").click()
    for number, room in enumerate(seed.MUSEUM["rooms"]):
        expect(phone.locator("h1")).to_contain_text(room["title"])
        no_side_scroll(phone, f"museum room {number + 1}")
        answer_room(phone, room)
        expect(phone.locator("#unlock")).to_contain_text("40 / 40")
        phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("#report h1")).to_have_text("Master Communicator")
    shot(phone, f"{device}-11b-museum-report")


def dashboard_tools(teacher, device: str) -> None:
    """Export, import (including a broken file) and the mission assistant."""
    teacher.goto(BASE + "/dashboard")
    cards = teacher.locator("#missions article")
    card = cards.filter(has_text="Vanished Manuscript").filter(has_text="Template")
    with teacher.expect_download() as download:
        card.get_by_role("link", name="Export JSON").click()
    raw = Path(download.value.path()).read_bytes()
    assert json.loads(raw)["format"] == "constructed-mission" and download.value.suggested_filename.endswith(".json")
    before = cards.count()
    teacher.locator("#import-file").set_input_files(files=[{"name": "broken.json", "mimeType": "application/json", "buffer": b"{not json"}])
    expect(teacher.locator("#import-error")).to_contain_text("not a valid JSON file")
    expect(cards).to_have_count(before)
    teacher.locator("#import-file").set_input_files(files=[{"name": "museum.json", "mimeType": "application/json", "buffer": raw}])
    expect(cards).to_have_count(before + 1)
    expect(teacher.locator("#import-error")).to_be_hidden()

    teacher.get_by_role("button", name="Build with the Assistant").click()
    teacher.locator("#w-topic").fill(f"Photosynthesis ({device})")
    teacher.locator("#w-notions").fill("chlorophyll = the green pigment\nstomata = the pores of a leaf\nglucose = the sugar the plant makes")
    shot(teacher, "12-assistant", full=False)
    teacher.get_by_role("button", name="Generate mission").click()
    expect(teacher).to_have_url(re.compile(r"/missions/\d+$"))
    expect(teacher.locator("#editor")).to_contain_text("Draft built")
    expect(teacher.locator("[data-room]")).to_have_count(3)
    expect(teacher.locator("#editor")).to_contain_text("Which explanation matches")
    no_side_scroll(teacher, "draft in editor")
    shot(teacher, "12b-draft")


PLAYER_VIEWPORTS = ["iphone", "mobile", "projector"]
VIEWPORTS = {
    "mobile": {"viewport": {"width": 375, "height": 812}, "is_mobile": True, "has_touch": True},
    "projector": {"viewport": {"width": 1440, "height": 900}},
}


def instant_demo(browser, device: str, settings: dict) -> None:
    """A judge goes from the landing page through the 5-minute Capstone demo to the 3-layer debrief and Host View."""
    context = browser.new_context(**settings)
    page = context.new_page()
    watch(page, "judge")
    page.goto(BASE + "/")
    no_side_scroll(page, "landing")
    page.get_by_role("button", name="Launch Instant Demo").click()
    expect(page).to_have_url(re.compile(r"/play/\d+$"), timeout=5000)
    expect(page.locator("#badge")).to_contain_text("Case open", timeout=5000)
    expect(page.locator(".evidence")).to_have_count(3)
    expect(page.locator("#hud")).to_have_attribute("data-phase", "calm")
    mute = page.locator("#mute")
    mute.click()
    expect(mute).to_contain_text("Muted")
    page.reload()
    expect(page.locator("#mute")).to_contain_text("Muted")  # the choice is remembered
    page.locator(".ev-flag").first.click()
    page.locator(".evidence-open").first.click()
    expect(page.locator("#clue-flag")).to_contain_text("Flagged")
    page.locator("#clue [data-close-clue]").click()
    expect(page.locator("#ev-0")).to_have_class(re.compile("is-flagged"))
    shot(page, f"{device}-00-instant-demo")
    no_side_scroll(page, "instant demo")

    # Play through both rooms of the 5-minute Capstone Demo to the 3-Layer Debrief
    for idx, room in enumerate(seed.CAPSTONE["rooms"]):
        answer_room(page, room)
        page.locator("#unlock [data-advance]").click()
        if idx == 0:
            expect(page.locator("h1")).to_contain_text(seed.CAPSTONE["rooms"][1]["title"])
    expect(page).to_have_url(re.compile(r"/report/\d+$"))
    expect(page.locator("#report")).to_contain_text("Final debrief")
    expect(page.locator("#report")).to_contain_text("100%")
    no_side_scroll(page, "instant demo debrief")

    # Host View via "Open a demo control room"
    page.goto(BASE + "/")
    page.locator("#demo-host").click()
    expect(page).to_have_url(re.compile(r"/sessions/\d+$"), timeout=5000)
    expect(page.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    no_side_scroll(page, "instant demo host view")
    context.close()


def run(browser, device: str, settings: dict) -> None:
    teacher = browser.new_context(viewport={"width": 1366, "height": 900}).new_page()
    watch(teacher, "facilitator")

    # 1. login demo
    teacher.goto(BASE + "/host")
    teacher.get_by_role("button", name="Fill in the demo account").click()
    teacher.locator("#login button:not([type=button])").click()
    expect(teacher).to_have_url(BASE + "/dashboard")
    expect(teacher.get_by_text("Operation London Express").first).to_be_visible()
    shot(teacher, "01-dashboard")

    # 2. editor + rubric generator on a copy (missions with history are locked)
    card = teacher.locator("article", has_text="London Express").filter(has_text="Template").first
    card.get_by_role("button", name="Duplicate").click()
    expect(teacher).to_have_url(re.compile(r"/missions/\d+$"))
    teacher.locator('[data-act="r-edit"]').first.click()
    expect(teacher.locator("[data-clue]")).to_have_count(3)
    expect(teacher.locator("#c-code")).to_be_hidden()  # the sections are folded
    for fold in ("#fold-hints", "#fold-clues", "#fold-chest"):
        teacher.locator(f"{fold} > summary").click()
    expect(teacher.locator("#c-code")).to_have_value("2312")
    teacher.locator("[data-remove-clue]").last.click()
    teacher.locator("#add-clue").click()
    last = teacher.locator("[data-clue]").last
    last.locator('[data-field="kind"]').select_option("policy")
    last.locator('[data-field="title"]').fill("Staff rulebook")
    last.locator('[data-field="body"]').fill("Hours: 09:00 - 17:00")
    teacher.locator("#r-hint").fill("Read every piece of evidence.")
    teacher.locator("#c-title").fill("My briefcase")
    teacher.locator("#c-code").fill("4207")
    shot(teacher, "02a-editor-room", full=False)
    teacher.get_by_role("button", name="Save room").click()
    expect(teacher.get_by_text("Evidence: Staff rulebook")).to_be_visible()
    expect(teacher.get_by_text("Lock 4207: My briefcase")).to_be_visible()

    teacher.locator('[data-act="q-new"]').first.click()
    teacher.locator("#q-type").select_option("free_text")
    teacher.locator("#q-prompt").fill("Write a short email asking to postpone a meeting.")
    teacher.locator("#q-ideal").fill("Hello, I am sorry, but could we please move the meeting to Friday at 10? Kind regards, Dan")
    teacher.get_by_role("button", name="Auto-build rubric (AI)").click()
    expect(teacher.locator("[data-concept]").first).to_be_visible()
    before = teacher.locator("[data-remove-term]").count()
    teacher.locator('[data-new-term="keywords_with_aliases:0"]').fill("excuse me")
    teacher.locator('[data-add-term="keywords_with_aliases:0"]').click()
    expect(teacher.locator("[data-remove-term]")).to_have_count(before + 1)
    teacher.get_by_text("Test the rubric on an answer").click()
    teacher.locator("#rb-sample").fill("Hello, excuse me, can we move the meeting to Friday at 10? Kind regards, Dan")
    teacher.locator("#rb-test").click()
    expect(teacher.locator("#rb-result")).to_contain_text("of 20 points")
    shot(teacher, "02-editor-rubric")
    teacher.get_by_role("button", name="Save question").click()
    expect(teacher.locator("#question-dialog")).to_be_hidden()
    expect(teacher.get_by_text("Write a short email asking to postpone")).to_be_visible()

    # 3. launch an anonymous session
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="London Express").filter(has_text="Template").first.get_by_role("button", name="Launch", exact=True).click()
    teacher.get_by_role("button", name="Launch session").click()
    expect(teacher).to_have_url(re.compile(r"/sessions/\d+$"))
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    code = teacher.locator("#code").inner_text()
    join_url = teacher.locator("#url").inner_text()
    assert f"code={code}" in join_url, join_url
    teacher.wait_for_function("document.querySelector('#qr').naturalWidth > 100")

    # 4. a new player on a phone
    phone_ctx = browser.new_context(**settings)
    phone = phone_ctx.new_page()
    watch(phone, "player")
    phone.goto(BASE + "/")
    expect(phone.get_by_role("heading", name="Join your mission")).to_be_visible()
    expect(phone.get_by_role("heading", name="Run a session")).to_be_visible()
    no_side_scroll(phone, "landing")
    shot(phone, f"{device}-03a-landing")
    phone.locator("#code").fill(code.lower())
    phone.get_by_role("button", name="Enter the room").click()
    expect(phone).to_have_url(f"{BASE}/join?code={code}")
    phone.get_by_role("button", name="First time here").click()
    expect(phone.locator("#new-pin")).to_have_text(re.compile(r"^\d{4}$"))
    pin = phone.locator("#new-pin").inner_text()
    phone.wait_for_function("document.querySelector('#qr').naturalWidth > 100")
    shot(phone, "03-access-card")
    no_side_scroll(phone, "access card")
    with phone.expect_download() as download:
        phone.get_by_role("link", name="Save access card").first.click()
    card_path = download.value.path()
    assert Path(card_path).read_bytes().startswith(b"\x89PNG")
    if SHOTS:
        download.value.save_as(SHOTS / "access-card.png")
    phone.get_by_role("button", name="Saved, carry on").click()
    expect(phone.locator("#mission-title")).to_contain_text("London Express")
    phone.locator("#name").fill("Battery <b>x</b>")
    phone.get_by_role("button", name="Start the mission").click()
    expect(phone).to_have_url(re.compile(r"/play/\d+$"))
    participant = phone.url.rsplit("/", 1)[1]
    expect(phone.locator("#who")).to_have_text("Battery <b>x</b>")  # no HTML injection
    expect(phone.locator(".story")).to_be_visible()
    expect(phone.locator("body")).to_have_attribute("data-theme", "education")
    expect(phone.locator("#map .stage-step")).to_have_count(3)
    expect(phone.locator("#map .stage-step:not(.is-current):not(.is-done)")).to_have_count(2)
    shot(phone, f"{device}-04-room1")
    no_side_scroll(phone, "room 1")
    expect(phone.locator(".evidence.is-unread")).to_have_count(3)
    expect(phone.locator(".hotspot")).to_have_count(4)
    mute = phone.locator("#mute")
    mute.click()
    expect(mute).to_have_attribute("aria-pressed", "true")
    mute.click()
    open_probe(phone, "Boarding pass", expected="BA 412", flip="Briefcase", shots=f"{device}-04b-boarding")
    open_probe(phone, "Tagged suitcase", expected="13:50", shots=f"{device}-04c-suitcase")
    expect(phone.locator(".evidence.is-inspected")).to_have_count(2)
    flag = phone.locator(".ev-flag").first  # flagging never counts as reading the evidence
    flag.click()
    expect(flag).to_have_attribute("aria-pressed", "true")
    expect(phone.locator(".evidence.is-flagged.is-unread")).to_have_count(1)
    expect(phone.locator("#inv-count")).to_have_text("2")
    expect(phone.locator(".hint p")).to_have_count(0)
    phone.get_by_text("Request a hint").click()
    phone.get_by_role("button", name="Show hint 1").click()
    expect(phone.locator(".hint p")).to_have_count(1)
    phone.get_by_role("button", name="Give me a more specific hint").click()
    expect(phone.locator(".hint p")).to_have_count(2)
    phone.reload()  # inventory and flags come from the server
    expect(spot(phone, "Boarding pass")).to_contain_text("Inspected")
    expect(phone.locator(".evidence.is-flagged")).to_have_count(1)
    expect(phone.locator("#inv-count")).to_have_text("2")
    phone.locator("#inventory [data-item]").first.click()
    expect(phone.locator("#clue")).to_be_visible()
    phone.locator("#clue [data-close-clue]").click()

    # 5. room 1, with a refresh in the middle
    answer_room(phone, seed.LONDON["rooms"][0], check_refresh=True, shots=f"{device}-05")
    expect(phone.locator("#unlock")).to_contain_text("Door unlocked!")
    expect(phone.locator("#unlock")).to_contain_text("40 / 40")
    shot(phone, f"{device}-05b-unlocked", full=False)
    phone.get_by_role("button", name="Review the gates").click()
    expect(phone.locator("#room-done")).to_be_visible()
    phone.reload()  # a finished room stays open after a refresh
    phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("h1")).to_contain_text("Front desk")
    expect(phone.locator("#map .stage-step.is-done")).to_have_count(1)

    # 6. live dashboard + pause
    expect(teacher.locator("#participants")).to_contain_text("Battery <b>x</b>", timeout=8000)
    expect(teacher.locator("#participants")).to_contain_text("Room 2/3", timeout=8000)
    shot(teacher, "06-live")
    no_side_scroll(teacher, "live monitor")
    phone.locator(".hotspot:not(.is-chest)").first.click()
    teacher.get_by_role("button", name="Pause").click()
    expect(phone.locator("#paused")).to_be_visible(timeout=10000)
    expect(phone.locator("#clue")).to_be_hidden()  # the evidence window does not stay on top of the pause screen
    teacher.get_by_role("button", name="Resume session").click()
    expect(phone.locator("#paused")).to_be_hidden(timeout=10000)

    # 6a. walkie-talkie: typed message, dismissed, then a quick one over open evidence
    banner = phone.locator("#broadcast")
    teacher.locator("#radio-text").fill("Look <b>closely</b> at the voucher!")
    teacher.get_by_role("button", name="Send", exact=True).click()
    expect(teacher.locator("#radio-last")).to_contain_text("Look <b>closely</b>")
    expect(banner).to_be_visible(timeout=10000)
    expect(banner).to_contain_text("Coordinator transmission")
    expect(banner).to_contain_text("Look <b>closely</b> at the voucher!")  # text, not HTML
    no_side_scroll(phone, "facilitator message")
    shot(phone, f"{device}-06c-radio", full=False)
    banner.get_by_role("button", name="Dismiss message").click()
    expect(banner).to_be_hidden()
    phone.reload()
    expect(phone.locator(".story")).to_be_visible()
    phone.wait_for_timeout(1000)
    expect(banner).to_be_hidden()  # dismissed stays dismissed
    phone.locator(".hotspot:not(.is-chest)").first.click()
    teacher.get_by_role("button", name="5 minutes left!").click()
    expect(banner).to_be_visible(timeout=10000)
    expect(phone.locator("#clue #broadcast")).to_have_count(1)  # above the modal window
    banner.get_by_role("button", name="Dismiss message").click()  # and it can be dismissed from there
    expect(banner).to_be_hidden()
    expect(phone.locator("#clue")).to_be_visible()
    phone.locator("#clue [data-close-clue]").click()

    # 6b. projector mode and CSV export
    session_url = teacher.url
    with teacher.context.expect_page() as popup:
        teacher.get_by_role("link", name="Projector mode").click()
    projector = popup.value
    watch(projector, "projector")
    expect(projector.locator("#code")).to_have_text(code)
    expect(projector.locator(".proj-node")).to_have_count(4)
    expect(projector.locator(".proj-node").nth(1).locator(".proj-number")).to_have_text("1")
    expect(projector.locator("#projector")).not_to_contain_text("Battery")  # no names on the big screen
    projector.wait_for_function("document.querySelector('#qr').naturalWidth > 100")
    above = projector.evaluate("document.querySelector('.proj-map').getBoundingClientRect().top > document.querySelector('#qr').getBoundingClientRect().bottom - 2")
    assert above, "the room map must sit below the QR code"
    shot(projector, "06b-projector", full=False)
    projector.close()
    with teacher.expect_download() as export:
        teacher.get_by_role("link", name="Export CSV").click()
    data = Path(export.value.path()).read_bytes()
    assert data.startswith(b"\xef\xbb\xbf") and "Battery <b>x</b>" in data.decode("utf-8-sig")
    assert teacher.url == session_url

    # 7. the same PIN on another device resumes in room 2
    laptop_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    laptop = laptop_ctx.new_page()
    watch(laptop, "player-laptop")
    laptop.goto(BASE + "/join")
    laptop.get_by_role("button", name="I already have a PIN").click()
    laptop.locator("#pin").fill(pin)
    laptop.get_by_role("button", name="Continue", exact=True).click()
    laptop.locator(f'#games a[href="/play/{participant}"]').click()
    expect(laptop.locator("h1")).to_contain_text("Front desk")
    laptop_ctx.close()

    # 8. rooms 2 and 3, then the report
    for number in (1, 2):
        answer_room(phone, seed.LONDON["rooms"][number])
        phone.locator("#unlock [data-advance]").click()
    expect(phone).to_have_url(f"{BASE}/report/{participant}")
    expect(phone.locator("#report h1")).to_have_text("Master Communicator")
    expect(phone.locator("#report")).to_contain_text("100%")
    expect(phone.locator("#report")).to_contain_text("Final debrief")
    expect(phone.locator("#report")).to_contain_text("You escaped!")
    expect(phone.locator("#report")).to_contain_text("Safecracker")
    expect(phone.locator("#report")).to_contain_text("Mission diagnostic")
    expect(phone.get_by_role("button", name="Print / Save PDF")).to_be_visible()
    phone.emulate_media(media="print")
    expect(phone.locator("[data-print]")).to_be_hidden()
    phone.emulate_media(media="screen")
    expect(phone.locator("#report")).to_contain_text("Your message")
    expect(phone.locator("body")).to_have_attribute("data-theme", "education")
    shot(phone, f"{device}-07-report")
    no_side_scroll(phone, "report")

    # 9. end the session + progress over time
    teacher.once("dialog", lambda d: d.accept())
    teacher.get_by_role("button", name="End session").click()
    expect(teacher.locator("#tags")).to_contain_text("Ended")
    # the same player's report, read by the facilitator
    teacher.goto(BASE + "/players")
    teacher.locator("#search").fill(pin)
    teacher.get_by_role("link", name="Progress").click()
    expect(teacher.locator("#profile")).to_contain_text("1 run in your sessions")
    teacher.get_by_role("link", name="Debrief").first.click()
    report = teacher.locator("#report")
    expect(report).to_contain_text("The player's message")
    expect(report).to_contain_text("They chose")
    for forbidden in ("Your message", "You chose", "You wrote", "What you", "Final debrief"):
        expect(report).not_to_contain_text(forbidden)
    expect(teacher.locator("body")).to_have_attribute("data-theme", "platform")
    stray = teacher.evaluate("(document.querySelector('#report').innerText.match(/%[A-Za-z]+/g) || []).join()")
    assert not stray, f"stray characters next to %: {stray}"
    shot(teacher, "07b-report-facilitator")

    spam_report(browser, teacher, device)

    teacher.goto(BASE + "/players")
    teacher.locator("#search").fill("1024")
    teacher.get_by_role("link", name="Progress").click()
    expect(teacher.locator("#profile h1")).to_have_text("Alex Carter")
    expect(teacher.locator("#profile svg circle")).to_have_count(3)
    expect(teacher.locator("#profile")).to_contain_text("Keyboard")
    shot(teacher, "08-progress")
    no_side_scroll(teacher, "player progress")
    teacher.get_by_role("link", name="Debrief").first.click()
    expect(teacher.locator("#report h1")).to_be_visible()

    # 10. a corporate session with real names
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="Red Monday").first.get_by_role("button", name="Launch", exact=True).click()
    teacher.locator('input[value="identified"]').check()
    teacher.get_by_role("button", name="Launch session").click()
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    code = teacher.locator("#code").inner_text()
    phone.goto(f"{BASE}/join?code={code}")
    expect(phone.locator("#name-label")).to_contain_text("Your real name")
    phone.locator("#name").fill("Elena Carter")
    phone.get_by_role("button", name="Start the mission").click()
    expect(phone.locator("body")).to_have_attribute("data-theme", "corporate")
    expect(phone.locator(".story")).to_be_visible()
    expect(phone.locator("#badge")).to_contain_text("Incident live")
    shot(phone, f"{device}-09-corporate")
    no_side_scroll(phone, "corporate room 1")
    teacher.get_by_role("button", name="5 minutes left!").click()
    expect(phone.locator("#broadcast")).to_contain_text("Command Center alert", timeout=10000)
    phone.locator("[data-close-broadcast]").click()
    spot(phone, "Inbox: flagged email").click()
    expect(phone.locator("#clue")).not_to_contain_text("ceo-corp-urgent.net")
    shot(phone, f"{device}-09b-email", full=False)
    phone.get_by_role("button", name="Show raw headers").click()
    expect(phone.locator(".reveal mark", has_text="ceo-corp-urgent.net")).to_be_visible()
    expect(phone.locator(".reveal")).to_contain_text("SEC-4471")
    no_side_scroll(phone, "email headers")
    shot(phone, f"{device}-09c-headers", full=False)
    phone.locator("#clue [data-close-clue]").click()
    answer_room(phone, seed.CRISIS["rooms"][0], shots=f"{device}-09d")
    expect(phone.locator("#unlock")).to_contain_text("Stage secured")
    shot(phone, f"{device}-09e-stage", full=False)
    phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("h1")).to_contain_text("Client on the line")
    no_side_scroll(phone, "corporate")
    for number in (1, 2):
        answer_room(phone, seed.CRISIS["rooms"][number])
        phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("#report h1")).to_be_visible()

    # 10b. the museum mission, all 3 rooms
    museum_run(teacher, phone, device)
    dashboard_tools(teacher, device)

    # 11. the access-card QR link signs in without a PIN
    key_ctx = browser.new_context()
    key_page = key_ctx.new_page()
    watch(key_page, "qr-link")
    cookies = {c["name"]: c["value"] for c in phone_ctx.cookies()}
    assert "ce_player" in cookies
    import sqlite3, config  # noqa: E401  (read the key from the local server's database)
    database = Path(config.DATABASE_URL.removeprefix("sqlite:///"))
    key = sqlite3.connect(database).execute("select player_uuid from players where access_pin=?", (pin,)).fetchone()[0]
    key_page.goto(f"{BASE}/join#k={key}")
    expect(key_page.locator("#me-pin")).to_have_text(pin)
    assert "#k=" not in key_page.url
    for context in list(browser.contexts):
        context.close()


with sync_playwright() as p:
    browser = p.chromium.launch()
    for device in PLAYER_VIEWPORTS:
        print(f"Player on {device}…", flush=True)
        settings = VIEWPORTS.get(device) or p.devices["iPhone 13"]
        instant_demo(browser, device, settings)
        run(browser, device, settings)
    browser.close()

if problems:
    print("PROBLEMS:\n" + "\n".join(problems))
    sys.exit(1)
print("OK: full flow with no console errors, no HTTP >= 400 and no external requests.")
