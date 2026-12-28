"""Film the running app, with every action timed to the words of the voice-over.

    python video/scripts/capture_demo.py                       # the live site, all clips
    python video/scripts/capture_demo.py --only crisis host
    python video/scripts/capture_demo.py --base-url http://localhost:8000

Needs Linux with Xvfb, ffmpeg and Playwright Chromium: the browser is filmed from a
virtual screen, which gives true 30 fps at full resolution. Run process_audio.py first,
because the timings come from video/src/timeline.json.

Note: this plays the public demo. It creates demo players and sends one walkie-talkie
message to the demo room.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

VIDEO = Path(__file__).resolve().parent.parent
CLIPS = VIDEO / "public" / "clips"
TIMELINE = json.loads((VIDEO / "src" / "timeline.json").read_text())
FPS = TIMELINE["fps"]
# first free X display, so an Xvfb that is already running is never reused by accident
DISPLAY = next(f":{n}" for n in range(99, 49, -1) if not Path(f"/tmp/.X{n}-lock").exists())
BROADCAST = "Check the Drive audit log before you reply."
EMAIL = ("Dear Prof. Lin, honestly this was not my fault and it is no big deal. Our team still takes "
         "responsibility for the public link. The audit log shows only our syllabus practice rubric was "
         "visible, not judge notes. Access was revoked at 09:44 and Final_Deck_v4 is ready for 10:00. "
         "Kind regards, Capstone Team")

CURSOR_JS = """
(() => {
  const touch = __TOUCH__;
  const make = () => {
    const box = document.createElement('div');
    box.setAttribute('popover', 'manual');
    Object.assign(box.style, {position:'fixed', inset:'auto', margin:'0', padding:'0', border:'0',
      background:'transparent', overflow:'visible', width:'0', height:'0', pointerEvents:'none', zIndex:'2147483647'});
    if (!touch) {
      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('width', '26'); svg.setAttribute('height', '30'); svg.setAttribute('viewBox', '0 0 26 30');
      const path = document.createElementNS(ns, 'path');
      path.setAttribute('d', 'M2 2 L2 23 L8 18 L12 27 L16 25.5 L12 17 L20 17 Z');
      path.setAttribute('fill', '#ffffff'); path.setAttribute('stroke', '#05070b'); path.setAttribute('stroke-width', '1.8');
      svg.appendChild(path);
      Object.assign(svg.style, {position:'absolute', left:'-2px', top:'-2px', display:'block'});
      box.appendChild(svg);
    }
    return box;
  };
  let box, x = -100, y = -100;
  const place = () => {
    if (!document.body) return;
    if (!box) { box = make(); }
    if (!box.isConnected) document.body.appendChild(box);
    const dialog = document.querySelector('dialog[open]');
    const host = dialog || document.body;
    if (box.parentElement !== host) host.appendChild(box);
    if (!box.matches(':popover-open')) box.showPopover();
    box.style.left = x + 'px'; box.style.top = y + 'px';
  };
  const restore = () => {
    try { const p = JSON.parse(sessionStorage.getItem('__cur') || 'null'); if (p) [x, y] = p; } catch (e) {}
    place();
  };
  addEventListener('DOMContentLoaded', restore);
  addEventListener('mousemove', e => { x = e.clientX; y = e.clientY;
    try { sessionStorage.setItem('__cur', JSON.stringify([x, y])); } catch (err) {} place(); }, true);
  addEventListener('mousedown', e => {
    x = e.clientX; y = e.clientY; place();
    const ring = document.createElement('div');
    const size = touch ? 46 : 36;
    Object.assign(ring.style, {position:'absolute', left:(-size/2)+'px', top:(-size/2)+'px', width:size+'px', height:size+'px',
      borderRadius:'50%', border:'3px solid #38d6f5', background:'rgba(56,214,245,.22)', pointerEvents:'none'});
    box.appendChild(ring);
    ring.animate([{transform:'scale(.35)', opacity:1}, {transform:'scale(1.55)', opacity:0}], {duration:520, easing:'ease-out'})
      .onfinish = () => ring.remove();
  }, true);
})();
"""


def scene(name: str) -> dict:
    return next(s for s in TIMELINE["scenes"] if s["id"] == name)


def cue(name: str, word: str, occurrence: int = 1) -> float:
    """Seconds from the start of the scene to when the narrator says `word`."""
    data = scene(name)
    count = 0
    for item in data["words"]:
        if re.sub(r"[^a-z0-9]", "", item["w"].lower()).startswith(re.sub(r"[^a-z0-9]", "", word.lower())):
            count += 1
            if count == occurrence:
                return data["audioFrom"] / FPS + item["s"]
    raise SystemExit(f"cue {word!r} #{occurrence} not found in scene {name!r}")


class Take:
    """One continuous screen recording of one page."""

    def __init__(self, page, name: str, width: int, height: int, seconds: float):
        self.page, self.name, self.width, self.height, self.seconds = page, name, width, height, seconds
        self.mouse = (width * 0.3, height * 0.3)

    def __enter__(self):
        self.raw = Path(tempfile.mkdtemp()) / "raw.mkv"
        self.log = open(self.raw.with_suffix(".log"), "w")
        self.ffmpeg = subprocess.Popen(
            ["ffmpeg", "-y", "-f", "x11grab", "-draw_mouse", "0", "-framerate", str(FPS),
             "-video_size", f"{self.width}x{self.height}", "-i", DISPLAY,
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8", "-pix_fmt", "yuv444p", str(self.raw)],
            stdin=subprocess.PIPE, stdout=self.log, stderr=subprocess.STDOUT)
        time.sleep(1.2)
        self.t0 = time.time()
        return self

    def now(self) -> float:
        return time.time() - self.t0

    def at(self, second: float) -> None:
        wait = second - self.now()
        if wait > 0:
            self.page.wait_for_timeout(wait * 1000)
        elif wait < -0.8:
            print(f"  [{self.name}] running {-wait:.1f}s late at cue {second:.1f}", flush=True)

    def move(self, x: float, y: float, seconds: float = 0.55) -> None:
        x0, y0 = self.mouse
        start = time.time()
        while True:
            p = min(1.0, (time.time() - start) / seconds)
            e = p * p * (3 - 2 * p)
            self.page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            if p >= 1:
                break
            self.page.wait_for_timeout(12)
        self.mouse = (x, y)

    def point(self, selector: str, seconds: float = 0.55) -> tuple[float, float]:
        target = self.page.locator(selector).first
        target.wait_for(state="visible", timeout=8000)
        box = target.bounding_box()
        x, y = box["x"] + min(box["width"] / 2, 260), box["y"] + box["height"] / 2
        self.move(x, y, seconds)
        return x, y

    def click(self, selector: str, at: float | None = None, travel: float = 0.55) -> None:
        if at is not None:
            self.at(at - travel - 0.15)
        self.point(selector, travel)
        if at is not None:
            self.at(at)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()

    def scroll(self, to: str | int, seconds: float = 0.9, offset: int = 200) -> None:
        """Eased scroll to a y position, or to an element (leaving `offset` px above it)."""
        self.page.evaluate(
            """([to, ms, offset]) => new Promise(done => {
                const el = typeof to === 'string' ? document.querySelector(to) : null;
                if (typeof to === 'string' && !el) return done();
                const from = scrollY;
                const max = document.documentElement.scrollHeight - innerHeight;
                const goal = Math.max(0, Math.min(max, el ? el.getBoundingClientRect().top + scrollY - offset : to));
                const start = performance.now();
                const step = now => {
                  const p = Math.min(1, (now - start) / ms), e = p < .5 ? 4*p*p*p : 1 - Math.pow(-2*p + 2, 3) / 2;
                  scrollTo({top: from + (goal - from) * e, behavior: 'instant'});
                  p < 1 ? requestAnimationFrame(step) : done();
                };
                requestAnimationFrame(step);
            })""", [to, seconds * 1000, offset])

    def __exit__(self, exc_type, *_):
        if exc_type is None:
            self.at(self.seconds + 0.4)
        self.ffmpeg.communicate(b"q", timeout=60)
        self.log.close()
        if exc_type is not None:
            shot = Path(tempfile.gettempdir()) / f"capture_failed_{self.name}.png"
            self.page.screenshot(path=str(shot))
            print(f"  [{self.name}] failed; screenshot of the page: {shot}", flush=True)
            return
        log = self.raw.with_suffix(".log").read_text()
        started = float(re.search(r"Duration: N/A, start: ([\d.]+)", log).group(1))
        out = CLIPS / f"clip_{self.name}.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, self.t0 - started):.3f}", "-i", str(self.raw),
             "-t", f"{self.seconds:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16",
             "-pix_fmt", "yuv420p", "-g", str(FPS), "-movflags", "+faststart", str(out)], check=True)
        dropped = re.findall(r"drop=\s*(\d+)", log)
        print(f"  {out.name}: {self.seconds:.1f}s, dropped frames {dropped[-1] if dropped else 0}", flush=True)
        self.raw.unlink()


class Studio:
    def __init__(self, playwright, base: str):
        self.base, self.problems = base.rstrip("/"), []
        self.playwright = playwright

    def browser(self, width: int, height: int, scale: float, touch: bool = False, player: bool = False):
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        local = re.match(r"https?://(localhost|127\.0\.0\.1)", self.base)
        browser = self.playwright.chromium.launch(
            proxy={"server": proxy} if proxy and not local else None,  # API calls need it too
            headless=False, ignore_default_args=["--enable-automation"],
            args=[f"--force-device-scale-factor={scale}", "--hide-scrollbars", "--window-position=0,0",
                  "--disable-infobars", "--autoplay-policy=no-user-gesture-required"])
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale)
        context.route(re.compile(r"cloudflareinsights"), lambda route: route.abort())
        context.add_init_script(CURSOR_JS.replace("__TOUCH__", "true" if touch else "false"))
        if player:  # the host clip sends a walkie-talkie message; keep our own leftover off the player shots
            context.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style');"
                                    " s.textContent = '#broadcast{display:none!important}'; document.head.append(s); });")
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        window = cdp.send("Browser.getWindowForTarget")["windowId"]
        cdp.send("Browser.setWindowBounds", {"windowId": window, "bounds": {"windowState": "fullscreen"}})
        page.on("response", lambda r: self.problems.append(f"HTTP {r.status} {r.url}") if r.status >= 400 else None)
        page.on("pageerror", lambda e: self.problems.append(f"page error: {e}"))
        return browser, context, page

    # ---- server helpers (same calls the interface makes) ----
    def api(self, context, path: str, body: dict | None = None, method: str = "POST"):
        response = context.request.fetch(self.base + path, method=method, data=body,
                                         headers={"Content-Type": "application/json", "Origin": self.base})
        if not response.ok:
            raise SystemExit(f"{method} {path} -> {response.status}: {response.text()[:200]}")
        return response.json()

    def demo_room(self, context) -> tuple[int, str]:
        session = self.api(context, "/api/demo/host")["session_id"]
        live = self.api(context, f"/api/sessions/{session}/live", method="GET")
        return session, live["session_code"]

    def player(self, context) -> int:
        return self.api(context, "/api/demo/launch", {"scenario": "capstone"})["participant_id"]

    def answer(self, context, participant: int, choice: str | None = None, text: str | None = None) -> None:
        state = self.api(context, f"/api/play/{participant}", method="GET")
        question = next(q for q in state["room"]["questions"] if not q["submission"])
        self.api(context, f"/api/play/{participant}/answer",
                 {"question_id": question["id"], "answer": choice if choice is not None else text})


# ---------------------------------------------------------------- clips
def clip_landing(studio: Studio) -> None:
    browser, context, page = studio.browser(1440, 810, 4 / 3, player=True)
    session, _ = studio.demo_room(context)
    page.goto(f"{studio.base}/sessions/{session}/projector", wait_until="networkidle")
    page.wait_for_timeout(1500)
    with Take(page, "landing", 1920, 1080, scene("join")["frames"] / FPS) as take:
        take.move(1100, 620, 0.1)
        take.at(cue("join", "scan") - 0.6)
        take.point("#qr", 1.0)
        take.at(cue("join", "callsign"))
        take.point("#code", 0.9)
        take.at(cue("join", "judges") - 0.5)
        page.goto(studio.base, wait_until="domcontentloaded")
        take.click("[data-demo=capstone]", at=cue("join", "instant") - 0.2, travel=1.0)
        page.wait_for_url("**/play/**")
        take.at(cue("join", "five-minute"))
        take.move(520, 560, 0.9)
        take.at(cue("join", "leaked"))
        take.point(".evidence", 0.9)
    browser.close()


def clip_mobile(studio: Studio) -> None:
    browser, context, page = studio.browser(390, 844, 2, touch=True, player=True)
    _, code = studio.demo_room(context)
    context.clear_cookies()
    page.goto(f"{studio.base}/join?code={code}", wait_until="networkidle")
    with Take(page, "mobile", 780, 1688, scene("join")["frames"] / FPS) as take:
        take.click("#new-player", at=cue("join", "scan"), travel=0.3)
        page.locator("#new-pin").wait_for()
        take.click("#ticket-done", at=cue("join", "pick") - 0.5, travel=0.3)
        page.locator("#name").wait_for(state="visible")
        take.at(cue("join", "pick"))
        # the demo room is shared by every visitor, so the callsign has to be a free one
        page.locator("#name").press_sequentially(f"Kestrel-{random.randint(100, 999)}", delay=110)
        take.at(cue("join", "emails"))
        take.point("#name-form button", 0.6)
        take.click("#name-form button", at=cue("join", "install") - 0.1, travel=0.2)
        page.wait_for_url("**/play/**")
        take.at(cue("join", "judges") - 0.4)
        page.goto(studio.base, wait_until="domcontentloaded")
        take.scroll("[data-demo=capstone]", 0.8, offset=420)
        take.click("[data-demo=capstone]", at=cue("join", "instant") - 0.2, travel=0.4)
        page.wait_for_url("**/play/**")
        page.locator(".evidence").first.wait_for()
        take.at(cue("join", "straight"))
        take.scroll(".evidence-box", 1.2, offset=250)
        take.at(cue("join", "leaked"))
        take.scroll(".locks", 1.2, offset=240)
    browser.close()


def clip_crisis(studio: Studio) -> None:
    browser, context, page = studio.browser(1440, 810, 4 / 3, player=True)
    participant = studio.player(context)
    page.goto(f"{studio.base}/play/{participant}", wait_until="networkidle")
    page.locator(".evidence").first.wait_for()
    close = "#clue [data-close-clue]"
    with Take(page, "crisis", 1920, 1080, scene("crisis")["frames"] / FPS) as take:
        take.move(560, 560, 0.1)
        take.at(1.0)
        take.point("#ev-0", 1.0)
        take.click("#ev-0 .evidence-open", at=cue("crisis", "goes") - 0.2)
        take.at(cue("crisis", "chat") - 0.4)
        take.click(close, travel=0.3)

        # the clock is running: point at it, then clear the two decisions
        take.move(90, 75, 0.3)
        take.at(cue("crisis", "timer") + 0.2)
        take.scroll(".locks", 0.4, offset=190)
        take.click(".lock.is-active input[value=B]", travel=0.2)
        take.click(".lock.is-active button.btn-primary", travel=0.15)
        take.click("[data-continue]", travel=0.15)
        take.click(".lock.is-active input[value=C]", travel=0.2)
        take.click(".lock.is-active button.btn-primary", travel=0.15)
        take.click("[data-continue]", travel=0.15)
        take.scroll(0, 0.35)

        take.at(cue("crisis", "marked"))
        take.point("#ev-1", 0.5)
        take.click("#ev-0 [data-flag]", at=cue("crisis", "flagged") + 0.1)
        take.click("#ev-1 .evidence-open", at=cue("crisis", "drive"), travel=0.45)
        take.click("#clue [data-reveal]", at=cue("crisis", "log") + 0.1, travel=0.3)
        take.at(cue("crisis", "flipping") - 0.15)
        take.click(close, travel=0.25)
        take.click("#ev-2 .evidence-open", travel=0.3)
        take.click("#clue [data-flip]", at=cue("crisis", "rulebook"), travel=0.3)
        take.at(cue("crisis", "checking", 2) - 0.25)
        take.click(close, travel=0.25)

        take.scroll(".lock.needs-chest", 0.4, offset=260)
        take.click("[data-open-chest]", travel=0.25)
        page.locator("[data-dial='0']").focus()
        for digit in "2044":
            page.keyboard.press(digit)
            page.wait_for_timeout(110)
        take.click("[data-try]", travel=0.25)
        take.at(cue("crisis", "writing"))
        take.click("[data-close-chest]", travel=0.3)
        take.scroll(".console", 0.5, offset=190)
        take.click(".console textarea", travel=0.25)
        page.locator(".console textarea").press_sequentially(
            "Dear Prof. Lin, our team takes full responsibility. The audit log shows", delay=14)

        take.at(cue("crisis", "corporate") - 0.1)
        page.goto(studio.base, wait_until="domcontentloaded")
        take.click("[data-demo=breach]", at=cue("crisis", "like") - 0.3, travel=1.0)
        page.wait_for_url("**/play/**")
        take.at(cue("crisis", "breach") + 0.3)
        take.move(1080, 330, 0.8)
    browser.close()


def clip_debrief(studio: Studio) -> None:
    browser, context, page = studio.browser(1440, 810, 4 / 3, player=True)
    participant = studio.player(context)
    studio.answer(context, participant, choice="B")
    studio.answer(context, participant, choice="C")
    studio.api(context, f"/api/play/{participant}/chest", {"room_index": 0, "code": "2044"})
    page.goto(f"{studio.base}/play/{participant}", wait_until="networkidle")
    area = page.locator(".console textarea")
    area.wait_for()
    head, tail = EMAIL.split("Kind regards")
    area.fill(head)
    page.evaluate("() => { const c = document.querySelector('.console'); scrollTo(0, c.getBoundingClientRect().top + scrollY - 180); }")
    page.wait_for_timeout(500)
    layer = ".layers > li:nth-child({})"
    with Take(page, "debrief", 1920, 1080, scene("evaluator")["frames"] / FPS) as take:
        take.move(900, 640, 0.1)
        area.focus()
        page.keyboard.press("Control+End")
        take.at(0.8)
        area.press_sequentially("Kind regards" + tail, delay=55)
        take.click(".console button.btn-primary", at=cue("evaluator", "submit") + 0.2, travel=0.5)
        page.locator(".debrief").wait_for()
        take.at(cue("evaluator", "evaluator") - 0.2)
        take.scroll(".debrief", 0.9, offset=200)
        take.move(1250, 430, 0.8)
        take.at(cue("evaluator", "structure") - 0.5)
        take.scroll(layer.format(1), 0.9, offset=240)
        take.point(layer.format(1), 0.6)
        take.at(cue("evaluator", "key") - 0.5)
        take.scroll(layer.format(2), 0.9, offset=200)
        take.point(layer.format(2), 0.6)
        take.at(cue("evaluator", "tone") - 0.5)
        take.scroll(layer.format(3), 0.9, offset=300)
        take.point(layer.format(3) + " li", 0.7)
        take.at(cue("evaluator", "no") - 0.3)
        take.point(layer.format(3) + " li:nth-child(2)", 0.7)
        take.at(cue("evaluator", "same") - 0.3)
        take.scroll(".impact", 0.9, offset=420)
        take.point(".impact", 0.8)
    result = page.locator(".impact").inner_text()
    print("  debrief on screen:", result, flush=True)
    (VIDEO / "src" / "capture_facts.json").write_text(json.dumps({"impact": result.strip()}, indent=1))
    browser.close()


def clip_host(studio: Studio) -> None:
    browser, context, page = studio.browser(1440, 810, 4 / 3)
    # a little life in the room (only if it is empty): two players who trip on different questions
    session, _ = studio.demo_room(context)
    present = len(studio.api(context, f"/api/sessions/{session}/live", method="GET").get("participants", []))
    for first, second in (("A", "C"), ("B", "D"))[: max(0, 4 - present)]:
        context.clear_cookies()
        participant = studio.player(context)
        studio.answer(context, participant, choice=first)
        studio.answer(context, participant, choice=second)
    context.clear_cookies()
    page.goto(studio.base, wait_until="networkidle")
    with Take(page, "host", 1920, 1080, scene("host")["frames"] / FPS) as take:
        take.move(700, 600, 0.1)
        take.click("#demo-host", at=1.3, travel=1.0)
        page.wait_for_url("**/sessions/**")
        page.locator("#participants tr td").first.wait_for()
        take.at(cue("host", "watching") - 0.3)
        take.scroll("#participants", 1.0, offset=200)
        take.move(560, 420, 0.6)
        take.at(cue("host", "spotting") - 0.3)
        take.scroll("#heatmap", 1.0, offset=200)
        take.move(1240, 300, 0.6)  # beside the list: resting on a row would pop up its tooltip
        take.at(cue("host", "sending") - 0.6)
        take.scroll("#radio", 0.8, offset=130)
        take.click("#radio-text", travel=0.4)
        page.locator("#radio-text").press_sequentially(BROADCAST, delay=24)
        take.click("#radio-form button", at=cue("host", "phone"), travel=0.4)
        take.at(cue("host", "everything"))
        take.scroll(0, 1.4)
        take.move(1180, 520, 1.0)
        take.at(cue("host", "external"))
        take.scroll("#radio", 4.0, offset=120)
        take.at(cue("host", "automated"))
        take.scroll("#heatmap", 5.0, offset=330)
    browser.close()


CLIP_FUNCTIONS = {"landing": clip_landing, "mobile": clip_mobile, "crisis": clip_crisis,
                  "debrief": clip_debrief, "host": clip_host}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="https://constructed.albert-bobic.club")
    parser.add_argument("--only", nargs="+", choices=CLIP_FUNCTIONS, default=list(CLIP_FUNCTIONS))
    args = parser.parse_args()
    CLIPS.mkdir(parents=True, exist_ok=True)
    screen = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1920x1800x24", "-nolisten", "tcp"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.environ["DISPLAY"] = DISPLAY
    time.sleep(1)
    try:
        with sync_playwright() as playwright:
            studio = Studio(playwright, args.base_url)
            for name in args.only:
                print(f"filming {name}…", flush=True)
                CLIP_FUNCTIONS[name](studio)
    finally:
        screen.terminate()
    if studio.problems:
        print("PROBLEMS:\n  " + "\n  ".join(studio.problems))
        sys.exit(1)
    print("OK: no HTTP errors and no page errors while filming.")


if __name__ == "__main__":
    main()
