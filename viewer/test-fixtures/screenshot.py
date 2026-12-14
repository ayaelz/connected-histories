"""Visual smoke test: opens dist/index.html, exercises the main paths, saves screenshots, reports console errors."""
import pathlib
from playwright.sync_api import sync_playwright
here = pathlib.Path(__file__).resolve().parent
url = (here.parent / "dist" / "index.html").as_uri()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(url); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(here / "shot_start.png"))
    pg.click("button.chip[data-polity='Byzantine Empire']"); pg.wait_for_timeout(1300)
    pg.screenshot(path=str(here / "shot_byzantine.png"))
    print("panel:", pg.inner_text("#panel")[:300].replace("\n", " | "))
    pg.click("button.chip[data-polity='Ottoman Empire']"); pg.wait_for_timeout(1300)
    pg.screenshot(path=str(here / "shot_ottoman.png"))
    # click a point on land
    m = pg.locator("#map").bounding_box()
    pg.mouse.click(m["x"] + m["width"] * 0.55, m["y"] + m["height"] * 0.45); pg.wait_for_timeout(800)
    pg.screenshot(path=str(here / "shot_point.png"))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    pg.check("#layers input[value=traditions]"); pg.wait_for_timeout(800)
    pg.screenshot(path=str(here / "shot_traditions.png"))
    print("console errors:", errors or "none")
    b.close()
