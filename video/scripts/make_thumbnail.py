"""Builds docs/devpost_thumbnail.png (1200x800, under 1 MB) from the app's logo, fonts and a real screenshot.

    python video/scripts/make_thumbnail.py
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "devpost_thumbnail.png"
LOGO = ROOT / "static" / "img" / "breakglass-logo.png"
SHOT = ROOT / "docs" / "screenshots" / "02-crisis-room.png"
FONTS = ROOT / "static" / "fonts"


def face(family: str, file: str, weight: int) -> str:
    return f"@font-face{{font-family:'{family}';font-weight:{weight};src:url('{(FONTS / file).as_uri()}')}}"


# the part of the screenshot worth reading at thumbnail size: evidence cards and the first decision
CROP_X, CROP_Y, CROP_W, CROP_H = 744, 164, 630, 662
ZOOM = 550 / CROP_W

HTML = f"""<!doctype html><meta charset="utf-8"><style>
{face('S', 'ibm-plex-sans-latin-600-normal.woff2', 600)}
{face('S', 'ibm-plex-sans-latin-700-normal.woff2', 700)}
{face('M', 'ibm-plex-mono-latin-700-normal.woff2', 700)}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:800px;overflow:hidden;position:relative;color:#e6ebf2;font-family:S;background:#070b12}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(148,163,184,.065) 1px,transparent 1px),
  linear-gradient(90deg,rgba(148,163,184,.065) 1px,transparent 1px);background-size:48px 48px}}
.glow{{position:absolute;inset:0;background:radial-gradient(620px 500px at 12% 16%,rgba(255,176,0,.22),transparent 70%),
  radial-gradient(720px 620px at 82% 68%,rgba(56,214,245,.22),transparent 70%)}}
.cracks{{position:absolute;left:0;top:0;opacity:.2}}
.left{{position:absolute;left:58px;top:54px;width:530px}}
.logo{{width:214px;display:block;filter:drop-shadow(0 0 34px rgba(255,176,0,.45))}}
h1{{font-size:101px;line-height:1.08;letter-spacing:-3.6px;margin-top:18px}}
h2{{font-size:42px;line-height:1.22;font-weight:600;color:#ffb000;margin-top:14px;letter-spacing:-.6px}}
.pills{{display:flex;flex-direction:column;align-items:flex-start;gap:13px;margin-top:36px}}
.pill{{font:700 25px M;padding:11px 22px;border-radius:999px;display:flex;align-items:center;gap:13px;white-space:nowrap}}
.pill i{{width:11px;height:11px;border-radius:6px;background:currentColor;box-shadow:0 0 14px currentColor}}
.pill span{{color:#e6ebf2}}
.stage{{position:absolute;left:602px;top:92px;width:550px;perspective:1800px}}
.browser{{width:550px;border-radius:18px;overflow:hidden;background:#141b27;transform:rotateY(-11deg) rotateX(4deg) rotate(1.3deg);
  box-shadow:-34px 56px 90px rgba(0,0,0,.72),0 0 0 1px rgba(148,163,184,.3),0 0 70px rgba(56,214,245,.16)}}
.bar{{height:42px;display:flex;align-items:center;gap:9px;padding:0 17px}}
.bar b{{width:13px;height:13px;border-radius:7px}}
.bar em{{font:700 15px M;font-style:normal;color:#93a1b8;margin-left:18px;background:#0b1019;padding:5px 18px;border-radius:7px}}
.view{{width:550px;height:{CROP_H * ZOOM:.0f}px;overflow:hidden;position:relative;background:#07090d}}
.view img{{position:absolute;width:{1440 * ZOOM:.0f}px;left:{-CROP_X * ZOOM:.0f}px;top:{-CROP_Y * ZOOM:.0f}px}}
</style>
<div class="grid"></div><div class="glow"></div>
<svg class="cracks" width="1200" height="800" fill="none" stroke="#cfefff" stroke-width="1.4">
 <path d="M168 150 L40 0 M168 150 L232 0 M168 150 L420 22 L520 0 M168 150 L0 118 M168 150 L0 300 M168 150 L360 196 L470 188
          M92 62 L204 48 L262 100 M92 62 L64 130 L112 222 M262 100 L250 178"/>
</svg>
<div class="left">
  <img class="logo" src="{LOGO.as_uri()}">
  <h1>Breakglass</h1>
  <h2>In case of emergency,<br>break glass.</h2>
  <div class="pills">
    <div class="pill" style="border:1px solid #ffb00080;background:#ffb0001a;color:#ffb000"><i></i><span>Crisis Escape Rooms</span></div>
    <div class="pill" style="border:1px solid #2ee6a080;background:#2ee6a01a;color:#2ee6a0"><i></i><span>3-Layer Grading</span></div>
    <div class="pill" style="border:1px solid #38d6f580;background:#38d6f51a;color:#38d6f5"><i></i><span>&lt;1ms Deterministic</span></div>
  </div>
</div>
<div class="stage"><div class="browser">
  <div class="bar"><b style="background:#ff5f57"></b><b style="background:#febc2e"></b><b style="background:#28c840"></b>
    <em>constructed.albert-bobic.club</em></div>
  <div class="view"><img src="{SHOT.as_uri()}"></div>
</div></div>
"""


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        page_file = Path(folder) / "thumbnail.html"
        page_file.write_text(HTML, encoding="utf-8")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1200, "height": 800})
            page.goto(page_file.as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(OUT))
            browser.close()
    if OUT.stat().st_size >= 1_000_000:
        Image.open(OUT).convert("RGB").quantize(256, dither=Image.Dither.FLOYDSTEINBERG).save(OUT)
    with Image.open(OUT) as image:
        print(f"{OUT.relative_to(ROOT)}: {image.width}x{image.height}, {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
