"""Page tests: the Downloads page and its Settings. Run them with python tests/test_ui.py."""
from uifake import *

def drow(i, name, problem, plan, attention=True, private=False, kept="", keys=(), titled=True, imp=False, search=True, remove=True):
    return {"id": i, "name": name, "file": name + ".release", "rule": "stalled", "problem": problem, "plan": plan, "attention": attention, "private": private, "kept": kept, "keys": list(keys),
            "titled": titled, "progress": 0.4, "size": 10**9, "can": {"import": imp, "search": search, "remove": remove}}
ROWS = [drow("h1", "Orbit Crew", "stalled 6 days, 1 seed", "would remove, search again"),
        drow("h2", "Silent Cargo", "waiting to import: series title mismatch", "you decide", imp=True, private=True),
        drow("h3", "Ray Gunn", "stalled 2 days, 0 seeds", "keeps trying", attention=False, kept="download", keys=["qbit:h3"], search=False, remove=False),
        drow("h4", "Home Show", "seeding", "", attention=False, search=False)]
def state(**kw): return downloads(**{"items": ROWS, **kw})
def open_dl(b, width=1280, **more):
    p = open_page(b, width, **{"downloads": state(), **more}); goto(p, "Downloads"); p.wait_for_selector("#content .drow, #content .empty"); return p
def names(p): return p.eval_on_selector_all("#content .drow b", "els=>els.map(e=>e.textContent)")
def tick(p, name): p.click("#content .drow:has-text('%s') .dpick" % name)
def bar_button(p, name): return p.locator("#bar button:text-is('%s')" % name)
def wait_post(p, path, n=1):
    for _ in range(100):
        if len(posted(path)) >= n: return posted(path)
        p.wait_for_timeout(50)
    raise AssertionError(("not posted", path, S["calls"]))

def t_dl_list(b):
    p = open_dl(b)
    assert p.inner_text("#title") == "Downloads" and p.evaluate("location.hash") == "#downloads" and p.locator(".search").is_visible()
    assert "Needs attention (2)" in p.inner_text(".downloads .tabs") and "All (4)" in p.inner_text(".downloads .tabs") and names(p) == ["Orbit Crew", "Silent Cargo"], names(p)
    t = p.inner_text("#content .drow:has-text('Orbit Crew')"); assert "stalled 6 days, 1 seed" in t and "would remove, search again" in t, t
    assert "off: nothing happens on its own" in p.inner_text("#content") and "private" in p.inner_text("#content .drow:has-text('Silent Cargo')")
    wait_post(p, "/api/downloads-check")
    p.click(".downloads [role=tab]:has-text('All')"); assert len(names(p)) == 4
    t = p.inner_text("#content .drow:has-text('Ray Gunn')"); assert "keeping, stalled 2 days" in t and "Stop ignoring" in t, t
    p.fill("#q", "cargo"); p.wait_for_function("document.querySelectorAll('#content .drow').length===1")
    p.fill("#q", "nothing like it"); p.wait_for_selector("#content .empty:has-text('No matches')")
    p.fill("#q", ""); n = len(posted("/api/downloads-check")); p.click("#hact button:text-is('Check now')"); wait_post(p, "/api/downloads-check", n + 1)
    p.reload(); p.wait_for_selector("#content .drow"); assert p.inner_text("#title") == "Downloads" and not p.errors, p.errors

def t_dl_actions(b):
    p = open_dl(b); assert not p.locator("#bar").is_visible()
    tick(p, "Orbit Crew"); tick(p, "Silent Cargo"); assert "2 ticked" in p.inner_text("#bar")
    bar_button(p, "Remove and search again").click(); t = p.inner_text("#modal")
    assert "Remove 2 downloads and search again?" in t and "data of 2 downloads is deleted" in t and "1 is from a private tracker" in t, t
    p.click("#modal button:text-is('Cancel')"); assert not posted("/api/downloads-act") and "2 ticked" in p.inner_text("#bar")
    bar_button(p, "Import").click(); t = p.inner_text("#modal"); assert "Import 1 download?" in t and "Nothing is deleted" in t and "1 of the ticked is left as it is" in t, t
    p.click("#modal button:text-is('Import')"); assert wait_post(p, "/api/downloads-act") == [{"do": "import", "ids": ["h2"]}]
    assert "Import asked for 1 download" in toast(p); p.wait_for_function("getComputedStyle(document.querySelector('#bar')).display==='none'")
    tick(p, "Orbit Crew"); bar_button(p, "Remove, keep files").click(); assert "No file is deleted" in p.inner_text("#modal")
    p.click("#modal button:text-is('Remove')"); assert wait_post(p, "/api/downloads-act", 2)[-1] == {"do": "remove", "ids": ["h1"]}
    tick(p, "Orbit Crew"); assert bar_button(p, "Import").is_disabled()
    S["actError"] = "Orbit Crew: it is kept: press Stop ignoring first"; bar_button(p, "Resume").click(); p.click("#modal button:text-is('Resume')")
    p.wait_for_selector("#toast.show:has-text('it is kept')")

def t_dl_keep(b):
    p = open_dl(b); p.click("#content button[aria-label='Keep: Orbit Crew']")
    assert wait_post(p, "/api/ignore") == [{"lib": "downloads", "paths": ["h1"], "title": False}] and "automation leaves it alone" in toast(p)
    p.click("#toast button:text-is('Undo')"); assert wait_post(p, "/api/unignore") == [{"lib": "downloads", "paths": ["qbit:h1"]}]
    p.click("#content button[aria-label='Keep title: Orbit Crew']"); assert wait_post(p, "/api/ignore", 2)[-1]["title"] is True
    tick(p, "Orbit Crew"); tick(p, "Silent Cargo"); bar_button(p, "Keep").click(); assert wait_post(p, "/api/ignore", 3)[-1]["paths"] == ["h1", "h2"]
    p.click(".downloads [role=tab]:has-text('All')"); p.click("#content button[aria-label='Stop ignoring: Ray Gunn']"); assert wait_post(p, "/api/unignore", 2)[-1]["paths"] == ["qbit:h3"]

def t_dl_states(b):
    p = open_dl(b, downloads=state(readOnly=True), readOnly=True); tick(p, "Silent Cargo")
    assert bar_button(p, "Import").is_disabled() and bar_button(p, "Remove, keep files").is_disabled() and not bar_button(p, "Keep").is_disabled()
    p = open_dl(b, downloads=state(items=[], error="Sonarr did not answer (is it running? check the address)")); t = p.inner_text("#content")
    assert "Nothing was judged" in t and "Sonarr did not answer" in t, t
    p = open_dl(b, downloads=state(items=[], connected={"qbit": False, "sonarr": True, "radarr": True}, checked="")); assert "Connect qBittorrent first" in p.inner_text("#content")
    p.click("#content button:text-is('Go to Connections')"); p.wait_for_selector("input[aria-label='qBittorrent password']")

def t_dl_settings(b):
    kept = [{"lib": "downloads", "group": "Ray Gunn", "name": "this download", "cat": "every rule", "when": "2026-12-27", "rules": [], "path": "qbit:h3"},
            {"lib": "tv", "group": "Show A", "name": "S01/alt.mkv", "cat": "dup", "when": "2026-12-20", "path": "media/tv/Show A/S01/alt.mkv"}]
    p = open_page(b, 1280)
    p.route("**/api/all", lambda r: r.fulfill(response=r.fetch(), json={**r.fetch().json(), "ignored": kept, "conn": {"qbitUrl": "http://192.168.1.20:8080", "qbitSet": True, "qbitUserSet": True}}))
    p.reload(); p.wait_for_selector(".poster")
    settings(p, "Cleaning"); t = p.inner_text("#content"); assert "Kept (ignored) items: 1" in t and "Show A" in t and "Ray Gunn" not in t, t
    p.click(TABBAR + ":text-is('Downloads')"); t = p.inner_text("#content")
    assert "Fix download problems automatically" in t and "Kept (ignored) downloads and titles: 1" in t and "Ray Gunn" in t and "Show A" not in t, t
    auto = p.locator("input[aria-label='Fix download problems automatically']"); assert not auto.is_checked()
    assert p.locator("input[aria-label='Slow']").is_checked() is False and p.locator("input[aria-label='Stalled']").is_checked()
    assert p.input_value("input[aria-label='Stalled: hours without progress']") == "24" and p.input_value("input[aria-label='Minutes between checks']") == "10"
    boxes = p.locator(".krules input"); assert boxes.count() == 5 and all(boxes.nth(n).is_checked() for n in range(5))
    p.click(".krules label:has-text('Slow')"); assert wait_post(p, "/api/ignore") == [{"lib": "downloads", "paths": ["qbit:h3"], "rules": ["stalled", "metadata", "failed", "seeding"]}]
    auto = p.locator("input[aria-label='Fix download problems automatically']"); auto.check(); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    assert posted("/api/settings")[-1]["dlAuto"] is True and posted("/api/settings")[-1]["dlRules"]["slow"]["on"] is False
    p.click(TABBAR + ":text-is('Connections')"); assert p.get_attribute("input[aria-label='qBittorrent password']", "value") in (None, "") and "saved" in p.get_attribute("input[aria-label='qBittorrent password']", "placeholder")
    p.click("button:text-is('Test qBittorrent')"); assert "qBittorrent works" in toast(p)
    assert not p.errors, p.errors

def t_dl_phone(b):
    long = drow("z", "A Very Long Show Title " * 4, "waiting to import: " + "a long message " * 6, "you decide (another download uses the same files)", private=True)
    p = open_dl(b, 390, downloads=state(items=ROWS + [long])); tick(p, "Orbit Crew")
    assert no_h_scroll(p) and short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
