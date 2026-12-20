"""Page tests: Organise (one folder per film). The 1.1.1 suite has no Organise-only test: Organise is covered by t_ac7 (phone layout)
and t_ac8 (it opens) in test_ui_library.py, which stay as they are. MCUX3-9 (FR-14, FR-17) restyles the page in the new shell, hides the TV tab (Q4),
puts the plan in collection cards with a sticky move bar, and swaps the native confirm() for the shared modal(). The same /api/split, POST /api/split
and /api/split-undo calls as 1.1.1. The fake server's /api/split holds one film, so these tests answer GET /api/split themselves with page.route
(a plan of 3 collections, 9 films, one of them blocked); the POSTs go to the fake, which records them (posted()). Run with python tests/test_ui.py."""
import json
from uifake import *
from test_ui_menu import theme   # the real kNAS palettes laid over the fake's flat tokens

def film(fid, coll, name, size, blocked="", src=None):
    src = src or fid.split("/")[-1]
    return {"id": fid, "collection": coll, "film": name, "size": size, "blocked": blocked,
            "files": [{"from": "media/movies/%s/%s" % (coll, src), "to": "media/movies/%s/%s" % (name, src)}]}
PLAN = [film("l1", "Lantern Trilogy", "Lantern Trilogy Part 1 (2012)", 9_800_000_000, src="Lantern.Trilogy.Part1.1080p.mkv"),
        film("l2", "Lantern Trilogy", "Lantern Trilogy Part 2 (2014)", 11_200_000_000, src="Lantern.Trilogy.Part2.1080p.mkv"),
        film("l3", "Lantern Trilogy", "Lantern Trilogy Part 3 (2016)", 12_100_000_000, src="Lantern.Trilogy.Part3.1080p.mkv"),
        film("e1", "Ember Saga", "Ember Saga: Ash (2009)", 4_400_000_000), film("e2", "Ember Saga", "Ember Saga: Flame (2011)", 4_800_000_000),
        film("c1", "Coastline Collection", "Coastline (2005)", 6_000_000_000, blocked="Coastline (2005).mkv already exists there"),
        film("c2", "Coastline Collection", "Coastline Returns (2008)", 5_900_000_000), film("c3", "Coastline Collection", "Coastline Rising (2011)", 6_100_000_000),
        film("c4", "Coastline Collection", "Coastline Forever (2014)", 5_900_000_000)]
UNDO = {"when": "12 Dec 2026 10:15", "count": 11}
IDS = ["l1", "l2", "l3", "e1", "e2", "c2", "c3", "c4"]   # every film that is not blocked

def org(b, w, undo=UNDO, plan=PLAN, **state):   # open the page on the Organise plan
    p = open_page(b, w, **state); body = json.dumps({"items": plan, "undo": undo})
    p.route("**/api/split", lambda r: r.fulfill(status=200, content_type="application/json", body=body) if r.request.method == "GET" else r.continue_())
    p.on("dialog", lambda d: (_ for _ in ()).throw(AssertionError("a native dialog opened: " + d.message)))   # the native confirm() is gone
    goto(p, "Organise"); p.wait_for_selector("#content .opt, #content .empty:has-text('Nothing to organise')"); return p
def box(page, sel): return page.locator(sel).bounding_box()
def ticked(p): return p.eval_on_selector_all(".org .opt input:checked", "els=>els.map(e=>e.ariaLabel)")
def move_btn(p): return p.locator(".org .obar .btn.primary")
def clear(p): p.click(".org .obar button[aria-label='Clear selection']")

def t_mcux3_9_ac1(b):   # title, no TV tab or switch, the collection groups with per-film rows and sizes
    for w in (1280, 390):
        p = org(b, w); assert p.inner_text("#title") == "Organise movies", p.inner_text("#title")
        main = p.inner_text(".phead") + p.inner_text("#content"); assert "TV" not in main, "TV mentioned on the page: " + main
        assert p.locator(".phead [role=tab], #content [role=tab], .phead .switch, #content .switch, #content .seg, #content .tabs").count() == 0, "no tab or switch on the page"
        assert p.locator(".org .ogrp").count() == 3, "one card per collection"
        heads = p.eval_on_selector_all(".org .ogrp h3", "els=>els.map(e=>e.textContent.trim())"); assert heads == ["Lantern Trilogy", "Ember Saga", "Coastline Collection"], heads
        assert p.locator(".org .ogrp:has(h3:text-is('Lantern Trilogy')) .opt").count() == 3 and p.locator(".org .opt").count() == 9
        txt = p.inner_text(".org"); assert "3 films" in txt and "33.1 GB" in txt and "9.2 GB" in txt, txt   # group totals
        row = p.locator(".org .opt:has(input[aria-label='Lantern Trilogy Part 1 (2012)'])").inner_text()
        assert "Lantern Trilogy Part 1 (2012)" in row and "Lantern.Trilogy.Part1.1080p.mkv" in row and "9.8 GB" in row, row
        assert not p.errors and no_h_scroll(p)

def t_mcux3_9_ac2(b):   # ticks per film and per collection, the button count, the modal and the exact ids; blocked films stay disabled with the reason
    p = org(b, 1280); assert ticked(p) == [], "nothing is ticked for you on open (owner rule)"
    assert move_btn(p).is_disabled() and move_btn(p).inner_text() == "Move 0 films into their own folders", "the bar at 0 selected: primary button disabled"
    assert p.locator(".org .obar button[aria-label='Clear selection']").is_disabled()
    p.check(".org input[aria-label='Ember Saga: Ash (2009)']"); assert move_btn(p).inner_text() == "Move 1 film into its own folder" and not move_btn(p).is_disabled()
    move_btn(p).click(); p.wait_for_selector("#modal.show"); assert p.inner_text("#modal h2") == "Move 1 film?" and p.inner_text("#modal .btn.primary") == "Move 1 film" and "1 films" not in p.inner_text("#modal .box")
    p.click("#modal button:text-is('Cancel')"); p.wait_for_selector("#modal:not(.show)", state="attached")
    p.check(".org input[aria-label='Tick all of Lantern Trilogy']"); assert move_btn(p).inner_text() == "Move 4 films into their own folders"
    assert p.is_checked(".org input[aria-label='Lantern Trilogy Part 2 (2014)']")
    p.uncheck(".org input[aria-label='Lantern Trilogy Part 2 (2014)']"); assert move_btn(p).inner_text() == "Move 3 films into their own folders"
    assert p.evaluate("document.querySelector(\".org input[aria-label='Tick all of Lantern Trilogy']\").indeterminate") is True, "a half-ticked collection shows the dash"
    p.check(".org input[aria-label='Lantern Trilogy Part 2 (2014)']"); p.uncheck(".org input[aria-label='Tick all of Lantern Trilogy']")
    assert ticked(p) == ["Ember Saga: Ash (2009)"], ticked(p)
    blocked = p.locator(".org .opt:has(input[aria-label='Coastline (2005)'])"); assert blocked.locator("input").is_disabled() and "Coastline (2005).mkv already exists there" in blocked.inner_text()
    p.check(".org input[aria-label='Tick all of Coastline Collection']"); assert not p.is_checked(".org input[aria-label='Coastline (2005)']") and move_btn(p).inner_text() == "Move 4 films into their own folders"   # the collection tick skips the blocked film
    p.click(".org .obar button:text-is('Select all 8')"); assert len(ticked(p)) == 8 and sorted(ticked(p)) == sorted(f["film"] for f in PLAN if f["id"] in IDS) and not p.is_checked(".org input[aria-label='Coastline (2005)']")   # every movable film, never the blocked one
    clear(p); p.check(".org input[aria-label='Tick all of Ember Saga']"); p.check(".org input[aria-label='Coastline Rising (2011)']")
    n = len(posted("/api/split")); move_btn(p).click(); p.wait_for_selector("#modal.show"); box = p.inner_text("#modal .box"); assert p.inner_text("#modal h2") == "Move 3 films?" and p.inner_text("#modal .btn.primary") == "Move 3 films" and "undo" in box.lower(), box
    p.click("#modal button:text-is('Cancel')"); p.wait_for_selector("#modal:not(.show)", state="attached"); assert len(posted("/api/split")) == n, "Cancel posts nothing"
    move_btn(p).click(); p.click("#modal .btn.primary"); p.wait_for_function("document.querySelectorAll('.org .opt').length>0"); p.wait_for_timeout(300)
    sent = posted("/api/split"); assert len(sent) == n + 1 and sorted(sent[-1]["ids"]) == ["c3", "e1", "e2"] and list(sent[-1]) == ["ids"], sent[-1]
    assert not p.errors, p.errors

def t_mcux3_9_ac3(b):   # Undo the last move posts /api/split-undo; read-only disables both buttons
    p = org(b, 1280); u = p.get_by_role("button", name="Undo the last move"); assert u.is_visible() and u.is_enabled()
    t = p.inner_text(".org"); assert "12 Dec 2026 10:15" in t and "11 files" in t, t
    u.click(); p.wait_for_timeout(400)
    assert posted("/api/split-undo") == [{}], posted("/api/split-undo")
    assert p.locator(".org .opt").count() == 9, "the plan is shown again after the undo"
    p = org(b, 1280, undo=None); assert p.get_by_role("button", name="Undo the last move").count() == 0, "no undo record, no button"
    p = org(b, 390, readOnly=True); assert "preview" in p.inner_text("#title")
    assert p.get_by_role("button", name="Undo the last move").is_disabled() and move_btn(p).is_disabled()
    p.check(".org input[aria-label='Ember Saga: Ash (2009)']"); assert move_btn(p).is_disabled(), "preview: Move stays disabled even with films ticked"
    n = len(S["calls"]); move_btn(p).click(force=True); p.wait_for_timeout(200); assert len(S["calls"]) == n and not p.locator("#modal.show").count()
    assert not p.errors

def t_mcux3_9_ac4(b):   # phone: no small hit areas, no short controls, no sideways scroll, nothing hidden under the bar, light and dark; empty plan
    for name in ("light", "dark"):
        for w in (390, 1280):
            p = org(b, w); theme(p, name); p.wait_for_timeout(100)
            assert not small_hits(p), (name, w, small_hits(p))
            if w == 390: assert not short_controls(p), (name, short_controls(p))   # the 44 px rule is for phones; the desktop Update Plex button is 36 px as everywhere
            assert no_h_scroll(p), (name, w)
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)"); p.wait_for_timeout(150)
            last, bar = box(p, ".org .ogrp >> nth=-1"), box(p, ".org .obar"); assert last["y"] + last["height"] <= bar["y"] + 1, (name, w, "last card under the bar", last, bar)
            assert bar["y"] + bar["height"] <= p.evaluate("innerHeight") + 1 and (w == 390 or bar["x"] >= p.evaluate("document.getElementById('nav').getBoundingClientRect().right") - 1), (name, w, bar)
            if w == 390: assert p.locator(".org .obar .btn.primary").bounding_box()["height"] >= 43.5
    p = org(b, 390, plan=[], undo=None); assert "Every film already has its own folder" in p.inner_text("#content") and p.locator(".org .obar").count() == 0 and no_h_scroll(p)
