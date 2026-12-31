"""Page tests: the Remove page. Run them with python tests/test_ui.py."""
from uifake import *

def item(i, title, kind="tv", added="2026-12-01T10:00:00Z", size=10**9, watched=0, episodes=10, kept=False):
    return {"id": i, "kind": kind, "title": title, "year": 2020, "added": added, "size": size, "files": 3, "seasons": 1 if kind == "tv" else 0, "watched": watched, "episodes": episodes, "kept": kept}
ITEMS = [item("tv:1", "Outmatched", added="2026-12-30T10:00:00Z", watched=2), item("movies:2", "Proxies", "movies", added="2026-12-31T10:00:00Z", watched=1, episodes=1, size=3 * 10**9),
         item("tv:3", "Old Favourite", added="2026-01-01T10:00:00Z", watched=10, kept=True)]
PLAN = {"done": 1, "errors": [], "token": "abc", "plans": [{"id": "tv:1", "name": "Outmatched (2020)", "files": 10, "size": 2 * 10**9, "recycleDays": 7, "torrents": [{"name": "Pack", "size": 1}],
        "copies": ["torrents/tv/x.mkv"], "copySize": 5, "plex": {"watched": 2, "trash": True}, "episodes": 10, "seerr": True, "errors": []}]}
def open_rm(b, width=1280, **more):
    p = open_page(b, width, **{"remove": {"items": ITEMS, "errors": [], "connected": {"sonarr": True, "radarr": True}, "readOnly": False, "log": []}, "plan": PLAN, **more})
    goto(p, "Remove"); p.wait_for_selector("#content .drow"); return p
def names(p): return p.eval_on_selector_all("#content .drow b", "els=>els.map(e=>e.textContent)")

def t_rm_list(b):
    p = open_rm(b)
    assert p.inner_text("#title") == "Remove" and p.evaluate("location.hash") == "#remove" and p.locator(".search").is_visible()
    assert names(p) == ["Proxies (2020)", "Outmatched (2020)", "Old Favourite (2020)"], names(p)   # newest first
    assert "2 of 10 watched" in p.inner_text("#content .drow:has-text('Outmatched')") and p.locator("#content .drow:has-text('Old Favourite') input").is_disabled()
    p.check(".rtools input"); assert names(p) == ["Outmatched (2020)"], names(p)
    p.uncheck(".rtools input"); p.click(".remove [role=tab]:has-text('Movies')"); assert names(p) == ["Proxies (2020)"]
    p.click(".remove [role=tab]:has-text('All')"); p.fill("#q", "outm"); p.wait_for_function("document.querySelectorAll('#content .drow').length===1")
    assert not p.errors, p.errors

def t_rm_delete_needs_the_word(b):
    p = open_rm(b)
    p.click("#content .drow:has-text('Outmatched') .dpick"); p.click("#bar button:text-is('Delete everywhere')"); p.wait_for_selector("#modal.show")
    t = p.inner_text("#modal")
    for words in ("In the recycle bin for 7 days", "gone for good", "your watched marks (2 of 10)", "Seerr request"): assert words in t, (words, t)
    ok = p.locator("#modal button:text-is('Delete everywhere')")
    assert posted("/api/remove-preview") == [{"ids": ["tv:1"]}] and ok.is_disabled() and not posted("/api/remove")
    p.fill("#modal input", "DELETE"); ok.click()
    for _ in range(100):
        if posted("/api/remove"): break
        p.wait_for_timeout(50)
    assert posted("/api/remove") == [{"ids": ["tv:1"], "token": "abc"}] and not p.errors, (S["calls"], p.errors)

def t_rm_keep(b):
    p = open_rm(b); p.click("#content .drow:has-text('Outmatched') button:text-is('Keep')")
    for _ in range(100):
        if posted("/api/ignore"): break
        p.wait_for_timeout(50)
    assert posted("/api/ignore") == [{"lib": "remove", "paths": ["remove:tv:1"]}], S["calls"]

def t_rm_phone(b):
    p = open_rm(b, 390)
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    p.click("#content .drow:has-text('Outmatched') .dpick"); assert p.locator("#bar button:text-is('Delete everywhere')").is_visible()
