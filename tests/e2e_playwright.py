"""Test cap-coadă în browser. Pornește serverul, apoi:

    pip install -r requirements-dev.txt && playwright install chromium
    python tests/e2e_playwright.py [http://localhost:8000] [folder_capturi]

Creează sesiuni și un jucător nou în baza de date a serverului testat.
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
    page.on("console", lambda m: problems.append(f"{who} consolă [{m.type}]: {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: problems.append(f"{who} excepție JS: {e}"))
    page.on("response", lambda r: problems.append(f"{who} HTTP {r.status}: {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: problems.append(f"{who} cerere eșuată: {r.url} {r.failure}") if "ERR_ABORTED" not in (r.failure or "") else None)


def shot(page, name: str, *, full: bool = True) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.wait_for_timeout(450)  # animațiile de intrare se termină
        page.screenshot(path=SHOTS / f"{name}.png", full_page=full)


def no_side_scroll(page, name: str) -> None:
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if overflow > 1:
        problems.append(f"{name}: pagina depășește ecranul cu {overflow}px pe orizontală")


def enter_code(page, code: str) -> None:
    for index, digit in enumerate(code):
        page.locator(f'[data-dial="{index}"]').press(digit)
    page.locator("#chest [data-try]").click()


def crack_chest(page, room_spec, shots: str = "") -> None:
    """Întâi un cod greșit, apoi cel corect; proba secretă ajunge în inventar."""
    chest = seed.DOSSIERS[room_spec["title"]]["chest"]
    code = chest["code"]
    page.locator(".hotspot.is-chest").click()
    dialog = page.locator("#chest")
    expect(dialog.locator(".dial")).to_have_count(len(code))
    expect(dialog).not_to_contain_text(chest["secret_title"])
    dialog.locator('[data-step="0:1"]').click()  # rotița se învârte și cu butoanele
    expect(dialog.locator('[data-dial="0"]')).to_have_text("1")
    enter_code(page, "9" * len(code))
    expect(dialog.locator(".chest-message")).to_contain_text("Cod greșit")
    no_side_scroll(page, "cufăr")
    if shots:
        shot(page, shots + "-cufar-gresit", full=False)
    enter_code(page, code)
    expect(dialog.locator(".chest-card.is-open")).to_contain_text(chest["secret_title"])
    if shots:
        shot(page, shots + "-cufar-deschis", full=False)
    dialog.locator("[data-close-chest]").click()
    expect(dialog).to_be_hidden()
    expect(page.locator(".hotspot.is-chest")).to_contain_text("Deschis")
    expect(page.locator("#inventory")).to_contain_text(chest["secret_title"])


def answer_room(page, room_spec, check_refresh: bool = False, shots: str = "", chest_done: bool = False) -> None:
    """Rezolvă lacătele pe rând; la final trebuie să apară ecranul de deblocare."""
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
            expect(counter).to_contain_text("1 din minimum")
            expect(counter).not_to_have_class(re.compile("is-ready"))
            form.locator("textarea").fill(text)
            expect(counter).to_have_class(re.compile("is-ready"))  # verde la min_words
            if shots:
                shot(page, shots + "-consola")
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
            page.reload()  # refresh în mijlocul camerei
            expect(page.locator(".lock.is-open")).to_have_count(1)
            expect(page.locator(".lock.is-open")).to_contain_text("10 / 10 p")
    expect(page.locator("#unlock")).to_be_visible()


def spot(page, title: str):
    return page.locator(".hotspot", has_text=title)


def open_probe(page, title: str, *, expected: str, flip: str = "", shots: str = "") -> None:
    spot(page, title).click()
    expect(page.locator("#clue")).to_be_visible()
    expect(page.locator("#clue")).to_contain_text(expected)
    no_side_scroll(page, f"proba {title}")
    if shots:
        shot(page, shots, full=False)
    if flip:
        back = page.locator("#clue .face-back")
        expect(back).to_be_hidden()
        page.get_by_role("button", name="Întoarce biletul").click()
        expect(back).to_be_visible()
        expect(back).to_contain_text(flip)
        if shots:
            shot(page, shots + "-spate", full=False)
    page.get_by_role("button", name="Închide proba").click()
    expect(page.locator("#clue")).to_be_hidden()
    expect(spot(page, title)).to_contain_text("Inspectat")
    expect(page.locator("#inventory")).to_contain_text(title)


# „iphone” este emulare în Chromium (ecran, atingere, user agent), nu Safari real.
def spam_report(browser, teacher, device: str) -> None:
    """Un răspuns de 0 puncte: mesajul e sincer și se adresează cititorului potrivit."""
    api = teacher.request
    mission = next(m for m in api.get(BASE + "/api/missions").json() if m["is_template"] and m["title"] == seed.LONDON["title"])
    session = api.post(BASE + "/api/sessions", data={"mission_id": mission["id"], "identity_mode": "anonymous"}).json()
    context = browser.new_context()
    page = context.new_page()
    watch(page, "spam")
    page.goto(BASE + "/intra")
    page.request.post(BASE + "/api/player/new")
    pid = page.request.post(BASE + "/api/join", data={"code": session["session_code"], "display_name": f"Zero {device}"}).json()["participant_id"]
    code = seed.DOSSIERS[seed.LONDON["rooms"][0]["title"]]["chest"]["code"]
    page.request.post(f"{BASE}/api/play/{pid}/chest", data={"room_index": 0, "code": code})
    questions = page.request.get(f"{BASE}/api/play/{pid}").json()["room"]["questions"]
    for question, answer in zip(questions, ["A", "A", "hhhjh"]):
        page.request.post(f"{BASE}/api/play/{pid}/answer", data={"question_id": question["id"], "answer": answer})
    api.post(f"{BASE}/api/sessions/{session['id']}/status", data={"status": "completed"})

    page.goto(f"{BASE}/raport/{pid}")
    expect(page.locator("#report")).to_contain_text("Răspuns incomplet")
    expect(page.locator("#report")).to_contain_text("Ce mai poți întări")
    expect(page.locator("#report")).to_contain_text("Ai scris 1 cuvânt.")
    expect(page.locator("#report")).not_to_contain_text("Un început bun")
    teacher.goto(f"{BASE}/rezultate/{pid}")
    expect(teacher.locator("#report")).to_contain_text("Ce mai poate întări")
    expect(teacher.locator("#report")).to_contain_text("A scris 1 cuvânt.")
    expect(teacher.locator("#report")).not_to_contain_text("Ai scris")
    context.close()


def museum_run(teacher, phone, device: str) -> None:
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="British Museum").filter(has_text="Șablon").get_by_role("button", name="Lansează").click()
    teacher.get_by_role("button", name="Lansează sesiunea").click()
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    phone.goto(f"{BASE}/intra?cod={teacher.locator('#code').inner_text()}")
    phone.locator("#name").fill(f"Detectiv {device}"[:24])
    phone.get_by_role("button", name="Începe misiunea").click()
    expect(phone.locator(".hotspot")).to_have_count(4)
    shot(phone, f"{device}-11-muzeu")
    no_side_scroll(phone, "muzeu camera 1")
    spot(phone, "E-mailul curatoarei").click()
    phone.get_by_role("button", name="Vezi și postscriptumul").click()
    expect(phone.locator("#clue .face-back")).to_contain_text("last check")
    phone.get_by_role("button", name="Închide proba").click()
    for number, room in enumerate(seed.MUSEUM["rooms"]):
        expect(phone.locator("h1")).to_contain_text(room["title"])
        no_side_scroll(phone, f"muzeu camera {number + 1}")
        answer_room(phone, room)
        expect(phone.locator("#unlock")).to_contain_text("40 / 40")
        phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("#report h1")).to_have_text("Comunicare Exemplară")
    shot(phone, f"{device}-11b-muzeu-raport")


def dashboard_tools(teacher, device: str) -> None:
    """Export, import (inclusiv fișier stricat) și asistentul de misiuni."""
    teacher.goto(BASE + "/dashboard")
    cards = teacher.locator("#missions article")
    card = cards.filter(has_text="British Museum").filter(has_text="Șablon")
    with teacher.expect_download() as download:
        card.get_by_role("link", name="Exportă JSON").click()
    raw = Path(download.value.path()).read_bytes()
    assert json.loads(raw)["format"] == "constructed-mission" and download.value.suggested_filename.endswith(".json")
    before = cards.count()
    teacher.locator("#import-file").set_input_files(files=[{"name": "stricat.json", "mimeType": "application/json", "buffer": b"{nu e json"}])
    expect(teacher.locator("#import-error")).to_contain_text("nu este un fișier JSON valid")
    expect(cards).to_have_count(before)
    teacher.locator("#import-file").set_input_files(files=[{"name": "muzeu.json", "mimeType": "application/json", "buffer": raw}])
    expect(cards).to_have_count(before + 1)
    expect(teacher.locator("#import-error")).to_be_hidden()

    teacher.get_by_role("button", name="Creează cu Asistentul").click()
    teacher.locator("#w-topic").fill(f"Fotosinteza ({device})")
    teacher.locator("#w-notions").fill("clorofila = pigmentul verde\nstomate = porii frunzei\nglucoza = zahărul produs")
    shot(teacher, "12-asistent", full=False)
    teacher.get_by_role("button", name="Generează misiunea").click()
    expect(teacher).to_have_url(re.compile(r"/misiuni/\d+$"))
    expect(teacher.locator("#editor")).to_contain_text("Schiță creată din șabloanele locale")
    expect(teacher.locator("[data-room]")).to_have_count(3)
    expect(teacher.locator("#editor")).to_contain_text("se potrivește noțiunii")
    no_side_scroll(teacher, "schiță în editor")
    shot(teacher, "12b-schita")


PLAYER_VIEWPORTS = ["iphone", "mobil", "desktop"]
VIEWPORTS = {
    "mobil": {"viewport": {"width": 360, "height": 740}, "is_mobile": True, "has_touch": True},
    "desktop": {"viewport": {"width": 1366, "height": 850}},
}


def run(browser, device: str, settings: dict) -> None:
    teacher = browser.new_context(viewport={"width": 1366, "height": 900}).new_page()
    watch(teacher, "profesor")

    # 1. login demo
    teacher.goto(BASE + "/autor")
    teacher.get_by_role("button", name="Completează date demo").click()
    teacher.get_by_role("button", name="Intră în cont").click()
    expect(teacher).to_have_url(BASE + "/dashboard")
    expect(teacher.get_by_text("Operațiunea London Express").first).to_be_visible()
    shot(teacher, "01-dashboard")

    # 2. editor + generator de barem pe o copie (misiunile cu istoric sunt blocate)
    card = teacher.locator("article", has_text="London Express").filter(has_text="Șablon").first
    card.get_by_role("button", name="Duplică").click()
    expect(teacher).to_have_url(re.compile(r"/misiuni/\d+$"))
    teacher.locator('[data-act="r-edit"]').first.click()
    expect(teacher.locator("[data-clue]")).to_have_count(3)
    expect(teacher.locator("#c-code")).to_be_hidden()  # secțiunile sunt pliate
    for fold in ("#fold-hints", "#fold-clues", "#fold-chest"):
        teacher.locator(f"{fold} > summary").click()
    expect(teacher.locator("#c-code")).to_have_value("2312")
    teacher.locator("[data-remove-clue]").last.click()
    teacher.locator("#add-clue").click()
    last = teacher.locator("[data-clue]").last
    last.locator('[data-field="kind"]').select_option("policy")
    last.locator('[data-field="title"]').fill("Regulament intern")
    last.locator('[data-field="body"]').fill("Program: 09:00 - 17:00")
    teacher.locator("#r-hint").fill("Citește toate probele.")
    teacher.locator("#c-title").fill("Servieta mea")
    teacher.locator("#c-code").fill("4207")
    shot(teacher, "02a-editor-camera", full=False)
    teacher.get_by_role("button", name="Salvează camera").click()
    expect(teacher.get_by_text("Probă: Regulament intern")).to_be_visible()
    expect(teacher.get_by_text("Cufăr 4207: Servieta mea")).to_be_visible()

    teacher.locator('[data-act="q-new"]').first.click()
    teacher.locator("#q-type").select_option("free_text")
    teacher.locator("#q-prompt").fill("Scrie un email scurt prin care ceri amânarea unei întâlniri.")
    teacher.locator("#q-ideal").fill("Bună ziua, îmi pare rău, dar vă rog să reprogramăm întâlnirea pe vineri la ora 10. Cu stimă, Dan")
    teacher.get_by_role("button", name="Generează Barem Automat (AI)").click()
    expect(teacher.locator("[data-concept]").first).to_be_visible()
    before = teacher.locator("[data-remove-term]").count()
    teacher.locator('[data-new-term="keywords_with_aliases:0"]').fill("scuzați-mă")
    teacher.locator('[data-add-term="keywords_with_aliases:0"]').click()
    expect(teacher.locator("[data-remove-term]")).to_have_count(before + 1)
    teacher.get_by_text("Testează baremul pe un răspuns").click()
    teacher.locator("#rb-sample").fill("Bună ziua, scuzați-mă, putem reprogramăm pe vineri la ora 10? Cu stimă, Dan")
    teacher.locator("#rb-test").click()
    expect(teacher.locator("#rb-result")).to_contain_text("din 20 de puncte")
    shot(teacher, "02-editor-barem")
    teacher.get_by_role("button", name="Salvează întrebarea").click()
    expect(teacher.locator("#question-dialog")).to_be_hidden()
    expect(teacher.get_by_text("Scrie un email scurt prin care ceri amânarea")).to_be_visible()

    # 3. lansare sesiune anonimă
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="London Express").filter(has_text="Șablon").first.get_by_role("button", name="Lansează").click()
    teacher.get_by_role("button", name="Lansează sesiunea").click()
    expect(teacher).to_have_url(re.compile(r"/sesiuni/\d+$"))
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    code = teacher.locator("#code").inner_text()
    join_url = teacher.locator("#url").inner_text()
    assert f"cod={code}" in join_url, join_url
    teacher.wait_for_function("document.querySelector('#qr').naturalWidth > 100")

    # 4. jucător nou pe telefon
    phone_ctx = browser.new_context(**settings)
    phone = phone_ctx.new_page()
    watch(phone, "elev")
    phone.goto(BASE + "/")
    expect(phone.get_by_role("heading", name="Intru într-o misiune")).to_be_visible()
    expect(phone.get_by_role("heading", name="Sunt Profesor / HR")).to_be_visible()
    no_side_scroll(phone, "pagina de start")
    shot(phone, f"{device}-03a-start")
    phone.locator("#code").fill(code.lower())
    phone.get_by_role("button", name="Intru în cameră").click()
    expect(phone).to_have_url(f"{BASE}/intra?cod={code}")
    phone.get_by_role("button", name="Prima dată aici").click()
    expect(phone.locator("#new-pin")).to_have_text(re.compile(r"^\d{4}$"))
    pin = phone.locator("#new-pin").inner_text()
    phone.wait_for_function("document.querySelector('#qr').naturalWidth > 100")
    shot(phone, "03-legitimatie")
    no_side_scroll(phone, "legitimație")
    with phone.expect_download() as download:
        phone.get_by_role("link", name="Salvează legitimația").first.click()
    card_path = download.value.path()
    assert Path(card_path).read_bytes().startswith(b"\x89PNG")
    if SHOTS:
        download.value.save_as(SHOTS / "legitimatie.png")
    phone.get_by_role("button", name="Am salvat-o, mergi mai departe").click()
    expect(phone.locator("#mission-title")).to_contain_text("London Express")
    phone.locator("#name").fill("Baterie <b>x</b>")
    phone.get_by_role("button", name="Începe misiunea").click()
    expect(phone).to_have_url(re.compile(r"/joc/\d+$"))
    participant = phone.url.rsplit("/", 1)[1]
    expect(phone.locator("#who")).to_have_text("Baterie <b>x</b>")  # fără injectare HTML
    expect(phone.locator(".story")).to_be_visible()
    expect(phone.locator("body")).to_have_attribute("data-theme", "education")
    expect(phone.locator("#map .node")).to_have_count(3)
    expect(phone.locator("#map .node.is-locked")).to_have_count(2)
    shot(phone, f"{device}-04-camera1")
    no_side_scroll(phone, "camera 1")
    expect(phone.locator(".hotspot")).to_have_count(4)
    mute = phone.locator("#mute")
    mute.click()
    expect(mute).to_have_attribute("aria-pressed", "true")
    mute.click()
    open_probe(phone, "Boarding pass", expected="BA 412", flip="Servietă", shots=f"{device}-04b-boarding")
    open_probe(phone, "Valiza cu etichetă", expected="13:50", shots=f"{device}-04c-valiza")
    expect(phone.locator(".hint p")).to_have_count(0)
    phone.get_by_text("Cere un indiciu").click()
    phone.get_by_role("button", name="Arată indiciul 1").click()
    expect(phone.locator(".hint p")).to_have_count(1)
    phone.get_by_role("button", name="Vreau un indiciu mai concret").click()
    expect(phone.locator(".hint p")).to_have_count(2)
    phone.reload()  # inventarul vine de pe server
    expect(spot(phone, "Boarding pass")).to_contain_text("Inspectat")
    expect(phone.locator("#inv-count")).to_have_text("2")
    phone.locator("#inventory [data-item]").first.click()
    expect(phone.locator("#clue")).to_be_visible()
    phone.get_by_role("button", name="Închide proba").click()

    # 5. camera 1, cu refresh în mijloc
    answer_room(phone, seed.LONDON["rooms"][0], check_refresh=True, shots=f"{device}-05")
    expect(phone.locator("#unlock")).to_contain_text("UȘĂ DEBLOCATĂ")
    expect(phone.locator("#unlock")).to_contain_text("40 / 40")
    shot(phone, f"{device}-05b-deblocat", full=False)
    phone.get_by_role("button", name="Revezi lacătele").click()
    expect(phone.locator("#room-done")).to_be_visible()
    phone.reload()  # camera terminată rămâne deschisă după refresh
    phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("h1")).to_contain_text("Recepția hotelului")
    expect(phone.locator("#map .node.is-done")).to_have_count(1)

    # 6. dashboard live + pauză
    expect(teacher.locator("#participants")).to_contain_text("Baterie <b>x</b>", timeout=8000)
    expect(teacher.locator("#participants")).to_contain_text("Camera 2/3", timeout=8000)
    shot(teacher, "06-live")
    no_side_scroll(teacher, "monitorizare live")
    phone.locator(".hotspot:not(.is-chest)").first.click()
    teacher.get_by_role("button", name="Pauză").click()
    expect(phone.locator("#paused")).to_be_visible(timeout=10000)
    expect(phone.locator("#clue")).to_be_hidden()  # fereastra probei nu rămâne peste pauză
    teacher.get_by_role("button", name="Reia sesiunea").click()
    expect(phone.locator("#paused")).to_be_hidden(timeout=10000)

    # 6a. walkie-talkie: mesaj scris, închis, apoi mesaj rapid peste o probă deschisă
    banner = phone.locator("#broadcast")
    teacher.locator("#radio-text").fill("Uitați-vă <b>atent</b> la voucher!")
    teacher.get_by_role("button", name="Trimite", exact=True).click()
    expect(teacher.locator("#radio-last")).to_contain_text("Uitați-vă <b>atent</b>")
    expect(banner).to_be_visible(timeout=10000)
    expect(banner).to_contain_text("Transmisie Coordonator")
    expect(banner).to_contain_text("Uitați-vă <b>atent</b> la voucher!")  # text, nu HTML
    no_side_scroll(phone, "mesaj de la organizator")
    shot(phone, f"{device}-06c-statie", full=False)
    banner.get_by_role("button", name="Închide mesajul").click()
    expect(banner).to_be_hidden()
    phone.reload()
    expect(phone.locator(".story")).to_be_visible()
    phone.wait_for_timeout(1000)
    expect(banner).to_be_hidden()  # închis rămâne închis
    phone.locator(".hotspot:not(.is-chest)").first.click()
    teacher.get_by_role("button", name="Mai aveți 5 minute!").click()
    expect(banner).to_be_visible(timeout=10000)
    expect(phone.locator("#clue #broadcast")).to_have_count(1)  # deasupra ferestrei modale
    banner.get_by_role("button", name="Închide mesajul").click()  # și se poate închide de acolo
    expect(banner).to_be_hidden()
    expect(phone.locator("#clue")).to_be_visible()
    phone.get_by_role("button", name="Închide proba").click()

    # 6b. Mod Proiector și export CSV
    session_url = teacher.url
    with teacher.context.expect_page() as popup:
        teacher.get_by_role("link", name="Mod Proiector").click()
    projector = popup.value
    watch(projector, "proiector")
    expect(projector.locator("#code")).to_have_text(code)
    expect(projector.locator(".proj-node")).to_have_count(4)
    expect(projector.locator(".proj-node").nth(1).locator(".proj-number")).to_have_text("1")
    expect(projector.locator("#projector")).not_to_contain_text("Baterie")  # fără nume pe ecranul clasei
    projector.wait_for_function("document.querySelector('#qr').naturalWidth > 100")
    above = projector.evaluate("document.querySelector('.proj-map').getBoundingClientRect().top > document.querySelector('#qr').getBoundingClientRect().bottom - 2")
    assert above, "harta clasei trebuie să stea sub codul QR"
    shot(projector, "06b-proiector", full=False)
    projector.close()
    with teacher.expect_download() as export:
        teacher.get_by_role("link", name="Exportă CSV").click()
    data = Path(export.value.path()).read_bytes()
    assert data.startswith(b"\xef\xbb\xbf") and "Baterie <b>x</b>" in data.decode("utf-8-sig")
    assert teacher.url == session_url

    # 7. același PIN pe alt „dispozitiv” reia din camera 2
    laptop_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    laptop = laptop_ctx.new_page()
    watch(laptop, "elev-laptop")
    laptop.goto(BASE + "/intra")
    laptop.get_by_role("button", name="Am deja un PIN").click()
    laptop.locator("#pin").fill(pin)
    laptop.get_by_role("button", name="Continuă", exact=True).click()
    laptop.locator(f'#games a[href="/joc/{participant}"]').click()
    expect(laptop.locator("h1")).to_contain_text("Recepția hotelului")
    laptop_ctx.close()

    # 8. camerele 2 și 3, apoi raportul
    for number in (1, 2):
        answer_room(phone, seed.LONDON["rooms"][number])
        phone.locator("#unlock [data-advance]").click()
    expect(phone).to_have_url(f"{BASE}/raport/{participant}")
    expect(phone.locator("#report h1")).to_have_text("Comunicare Exemplară")
    expect(phone.locator("#report")).to_contain_text("100%")
    expect(phone.locator("#report")).to_contain_text("Dosarul final")
    expect(phone.locator("#report")).to_contain_text("Ai evadat!")
    expect(phone.locator("#report")).to_contain_text("Spărgător de Seifuri")
    expect(phone.get_by_role("button", name="Printează / Salvează PDF")).to_be_visible()
    phone.emulate_media(media="print")
    expect(phone.locator("[data-print]")).to_be_hidden()
    phone.emulate_media(media="screen")
    expect(phone.locator("#report")).to_contain_text("Răspunsul tău")
    expect(phone.locator("body")).to_have_attribute("data-theme", "education")
    shot(phone, f"{device}-07-raport")
    no_side_scroll(phone, "raport")

    # 9. încheiere + analiză longitudinală
    teacher.once("dialog", lambda d: d.accept())
    teacher.get_by_role("button", name="Încheie sesiunea").click()
    expect(teacher.locator("#tags")).to_contain_text("Încheiată")
    # raportul aceluiași jucător, citit de profesor
    teacher.goto(BASE + "/jucatori")
    teacher.locator("#search").fill(pin)
    teacher.get_by_role("link", name="Evoluție").click()
    expect(teacher.locator("#profile")).to_contain_text("1 rundă în sesiunile tale")
    teacher.get_by_role("link", name="Raport").first.click()
    report = teacher.locator("#report")
    expect(report).to_contain_text("Răspunsul jucătorului")
    expect(report).to_contain_text("A ales")
    for forbidden in ("Răspunsul tău", "Ai ales", "Ai scris", "Ai acoperit", "Dosarul final"):
        expect(report).not_to_contain_text(forbidden)
    expect(teacher.locator("body")).to_have_attribute("data-theme", "platform")
    stray = teacher.evaluate("(document.querySelector('#report').innerText.match(/%[A-Za-z]+/g) || []).join()")
    assert not stray, f"caractere rătăcite lângă %: {stray}"
    shot(teacher, "07b-raport-autor")

    spam_report(browser, teacher, device)

    teacher.goto(BASE + "/jucatori")
    teacher.locator("#search").fill("1024")
    teacher.get_by_role("link", name="Evoluție").click()
    expect(teacher.locator("#profile h1")).to_have_text("Andrei Popescu")
    expect(teacher.locator("#profile svg circle")).to_have_count(3)
    expect(teacher.locator("#profile")).to_contain_text("Tastatură")
    shot(teacher, "08-evolutie")
    no_side_scroll(teacher, "evoluție jucător")
    teacher.get_by_role("link", name="Raport").first.click()
    expect(teacher.locator("#report h1")).to_be_visible()

    # 10. sesiune corporate identificată, prima cameră
    teacher.goto(BASE + "/dashboard")
    teacher.locator("article", has_text="Audit de Criză").first.get_by_role("button", name="Lansează").click()
    teacher.locator('input[value="identified"]').check()
    teacher.get_by_role("button", name="Lansează sesiunea").click()
    expect(teacher.locator("#code")).to_have_text(re.compile(r"^[A-Z2-9]{6}$"))
    code = teacher.locator("#code").inner_text()
    phone.goto(f"{BASE}/intra?cod={code}")
    expect(phone.locator("#name-label")).to_contain_text("Numele tău real")
    phone.locator("#name").fill("Elena Dumitrescu")
    phone.get_by_role("button", name="Începe misiunea").click()
    expect(phone.locator("body")).to_have_attribute("data-theme", "corporate")
    expect(phone.locator(".story")).to_be_visible()
    expect(phone.locator("#badge")).to_contain_text("INCIDENT ACTIV")
    shot(phone, f"{device}-09-corporate")
    no_side_scroll(phone, "corporate camera 1")
    teacher.get_by_role("button", name="Mai aveți 5 minute!").click()
    expect(phone.locator("#broadcast")).to_contain_text("Alertă Command Center", timeout=10000)
    phone.locator("[data-close-broadcast]").click()
    spot(phone, "Inbox: email suspect").click()
    expect(phone.locator("#clue")).not_to_contain_text("ceo-corp-urgent.net")
    shot(phone, f"{device}-09b-email", full=False)
    phone.get_by_role("button", name="Arată Raw Headers").click()
    expect(phone.locator(".reveal mark", has_text="ceo-corp-urgent.net")).to_be_visible()
    expect(phone.locator(".reveal")).to_contain_text("SEC-4471")
    no_side_scroll(phone, "antet email")
    shot(phone, f"{device}-09c-antet", full=False)
    phone.get_by_role("button", name="Închide proba").click()
    answer_room(phone, seed.CRISIS["rooms"][0], shots=f"{device}-09d")
    expect(phone.locator("#unlock")).to_contain_text("ETAPĂ SECURIZATĂ")
    shot(phone, f"{device}-09e-etapa", full=False)
    phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("h1")).to_contain_text("Client furios")
    no_side_scroll(phone, "corporate")
    for number in (1, 2):
        answer_room(phone, seed.CRISIS["rooms"][number])
        phone.locator("#unlock [data-advance]").click()
    expect(phone.locator("#report h1")).to_be_visible()

    # 10b. misiunea British Museum, toate cele 3 camere
    museum_run(teacher, phone, device)
    dashboard_tools(teacher, device)

    # 11. link din QR-ul legitimației: autentificare fără PIN
    key_ctx = browser.new_context()
    key_page = key_ctx.new_page()
    watch(key_page, "qr")
    cookies = {c["name"]: c["value"] for c in phone_ctx.cookies()}
    assert "ce_player" in cookies
    import sqlite3, config  # noqa: E401  (citim cheia din baza serverului local)
    database = Path(config.DATABASE_URL.removeprefix("sqlite:///"))
    key = sqlite3.connect(database).execute("select player_uuid from players where access_pin=?", (pin,)).fetchone()[0]
    key_page.goto(f"{BASE}/intra#k={key}")
    expect(key_page.locator("#me-pin")).to_have_text(pin)
    assert "#k=" not in key_page.url
    for context in list(browser.contexts):
        context.close()


with sync_playwright() as p:
    browser = p.chromium.launch()
    for device in PLAYER_VIEWPORTS:
        print(f"Jucător pe {device}…", flush=True)
        run(browser, device, VIEWPORTS.get(device) or p.devices["iPhone 13"])
    browser.close()

if problems:
    print("PROBLEME:\n" + "\n".join(problems))
    sys.exit(1)
print("OK: flux complet fără erori în consolă și fără răspunsuri HTTP >= 400.")
