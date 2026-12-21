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

def org(b, w, undo=UNDO, plan=PLAN, **state):   # open the page on the Organise plan; p.plan is the plan the fake answers with, p.reqs the requests seen
    p = open_page(b, w, **state); p.plan = {"items": [dict(f) for f in plan], "undo": undo}; p.reqs = []
    p.on("request", lambda r: p.reqs.append((r.method, r.url.split("/")[-1])))
    p.route("**/api/split", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(p.plan)) if r.request.method == "GET" else r.continue_())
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

# ---- fix round (independent review of 86a5ccd): errors, in-flight lock, partial results, silent refresh, plan check, keyboard focus, plurals, hostile names, Esc ----
UNSURE = "Could not confirm the result. Reload Organise to see the current state."
def forgive(p):   # the browser logs every refused or non-2xx request as a console error; the runner fails the run on any, so drop the ones these tests provoke on purpose
    p.wait_for_timeout(150); CONSOLE_ERRORS[:] = [m for m in CONSOLE_ERRORS if "Failed to load resource" not in m]
def gets(p, name): return sum(1 for m, n in p.reqs if m == "GET" and n == name)
def toast_text(p): p.wait_for_selector("#toast.show"); return p.inner_text("#toast")
def toast_stays(p):   # a stay=true toast has no timer: fast-forward the page clock past the 6 s of an ordinary toast
    p.clock.fast_forward(7500); p.wait_for_timeout(100); return p.locator("#toast.show").count() == 1
def answer(p, path, status=200, body=None, ctype="application/json", abort=False):   # answer the POST to /api/<path> (the GETs fall back to the plan route)
    def h(r):
        if r.request.method != "POST": return r.fallback()
        if abort: return r.abort()
        r.fulfill(status=status, content_type=ctype, body=body if isinstance(body, str) else json.dumps(body))
    p.route("**/api/" + path, h)
def moves_ok(p):   # a server that really moves: the plan loses the ticked films and the answer counts them
    def h(r):
        if r.request.method != "POST": return r.fallback()
        ids = json.loads(r.request.post_data)["ids"]; p.plan["items"] = [i for i in p.plan["items"] if i["id"] not in ids]; p.plan["undo"] = {"when": "now", "count": len(ids)}
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"done": len(ids), "errors": []}))
    p.route("**/api/split", h)
def pick3(p):   # Ember Saga (2) + Coastline Rising: three films ticked
    p.check(".org input[aria-label='Tick all of Ember Saga']"); p.check(".org input[aria-label='Coastline Rising (2011)']")
def confirm(p): move_btn(p).click(); p.wait_for_selector("#modal.show"); p.click("#modal .btn.primary")
def bar_clear_of_toast(p): tb, bb = box(p, "#toast"), box(p, ".org .obar"); return tb["y"] + tb["height"] <= bb["y"] + 1

def t_mcux3_9_fix_errors(b):   # a failed POST (network, non-JSON, 403) says so, stays up, and gives the controls back; the Undo button is usable again
    for how in ("abort", "text", "403"):
        p = org(b, 1280); p.clock.install(); g = gets(p, "split"); pick3(p)
        if how == "abort": answer(p, "split", abort=True)
        elif how == "text": answer(p, "split", body="<html>oops</html>", ctype="text/html")
        else: answer(p, "split", status=403, body={"error": "forbidden"})
        confirm(p); assert toast_text(p) == UNSURE, (how, toast_text(p))
        assert toast_stays(p), how + ": the error toast stays"
        assert bar_clear_of_toast(p), (how, "toast over the bar")
        assert move_btn(p).is_enabled() and len(ticked(p)) == 3 and p.locator(".org .opt input:enabled").count() == 8, (how, "controls back, selection kept")
        assert gets(p, "split") == g, "no refresh after an unconfirmed result"; forgive(p)
    p = org(b, 390); p.clock.install(); pick3(p); answer(p, "split", abort=True); confirm(p); toast_text(p); assert toast_stays(p) and bar_clear_of_toast(p) and no_h_scroll(p), "phone: the toast rides above the bar"
    forgive(p)
    for how in ("abort", "text", "403"):
        p = org(b, 1280); p.clock.install(); u = p.get_by_role("button", name="Undo the last move")
        if how == "abort": answer(p, "split-undo", abort=True)
        elif how == "text": answer(p, "split-undo", body="nope", ctype="text/plain")
        else: answer(p, "split-undo", status=403, body={"error": "forbidden"})
        u.click(); assert toast_text(p) == UNSURE, (how, toast_text(p)); assert toast_stays(p)
        assert u.is_enabled(), "Undo is usable again"
        forgive(p)

def t_mcux3_9_fix_inflight(b):   # while a Move or Undo runs: ticks, Select all, Clear, Move, Undo are locked, the bar says what is happening, nothing posts twice
    HOLD = "()=>{const f0=window.fetch.bind(window); window.__held=[]; window.fetch=(u,i)=>(i&&i.method==='POST'&&/api\\/split/.test(String(u)))?new Promise(res=>window.__held.push(()=>res(f0(u,i)))):f0(u,i)}"
    p = org(b, 1280); p.evaluate(HOLD); pick3(p); n = len(posted("/api/split")); confirm(p); p.wait_for_function("window.__held.length===1")
    assert "Moving 3 films..." in p.inner_text(".org .obar"), p.inner_text(".org .obar")
    assert move_btn(p).is_disabled() and p.get_by_role("button", name="Undo the last move").is_disabled()
    assert p.get_attribute(".org .obar button[aria-label='Clear selection']", "aria-disabled") == "true" and p.get_attribute(".org .obar button:has-text('Select all 8')", "aria-disabled") == "true"
    assert p.locator(".org .opt input:enabled").count() == 0 and p.locator(".org .ogrp header input:enabled").count() == 0, "every tick is locked"
    p.click(".org .opt:has(input[aria-label='Lantern Trilogy Part 1 (2012)'])", force=True); p.click(".org .obar button:has-text('Select all 8')", force=True); p.click(".org .obar button[aria-label='Clear selection']", force=True)
    move_btn(p).click(force=True); p.get_by_role("button", name="Undo the last move").click(force=True)
    assert len(ticked(p)) == 3 and not p.locator("#modal.show").count() and p.evaluate("window.__held.length") == 1, "nothing changed while the move runs"
    p.evaluate("window.__held.forEach(f=>f())"); p.wait_for_function("!document.querySelector('.org .obar').innerText.includes('Moving')"); p.wait_for_timeout(300)
    assert len(posted("/api/split")) == n + 1 and posted("/api/split-undo") == [], posted("/api/split")
    p = org(b, 1280); p.evaluate(HOLD); p.get_by_role("button", name="Undo the last move").click(); p.wait_for_function("window.__held.length===1")
    assert "Putting back..." in p.inner_text(".org") and move_btn(p).is_disabled() and p.get_by_role("button", name="Undo the last move").is_disabled()
    p.get_by_role("button", name="Undo the last move").click(force=True); assert p.evaluate("window.__held.length") == 1
    p.evaluate("window.__held.forEach(f=>f())"); p.wait_for_timeout(400); assert len(posted("/api/split-undo")) == 1

def t_mcux3_9_fix_partial(b):   # some moved, some not: the numbers and the first error, and the toast stays
    p = org(b, 1280); p.clock.install(); pick3(p); answer(p, "split", body={"done": 2, "errors": ["Coastline Rising (2011).mkv: already exists", "second problem"]}); confirm(p)
    assert toast_text(p) == "2 moved, 1 not moved: Coastline Rising (2011).mkv: already exists", toast_text(p); assert toast_stays(p)
    p = org(b, 1280); p.clock.install(); answer(p, "split-undo", body={"done": 8, "errors": ["Alpha.mkv: Alpha is already there"]}); p.get_by_role("button", name="Undo the last move").click()
    assert toast_text(p) == "8 put back, 3 not put back: Alpha.mkv: Alpha is already there", toast_text(p); assert toast_stays(p)
    p = org(b, 1280); p.clock.install(); pick3(p); answer(p, "split", body={"done": 3, "errors": []}); confirm(p)
    assert toast_text(p) == "3 films moved"; assert not toast_stays(p), "a clean result is an ordinary toast"

def t_mcux3_9_fix_refresh(b):   # after a move: toast first, one silent refresh (api/all once, the plan once), no "Scanning" wipe, no extra GET; a failed refresh says so
    p = org(b, 1280); moves_ok(p); pick3(p)
    p.evaluate("()=>{window.__scan=false; new MutationObserver(()=>{if(document.getElementById('content').innerText.includes('Scanning'))window.__scan=true}).observe(document.getElementById('content'),{subtree:true,childList:true,characterData:true})}")
    g, a = gets(p, "split"), gets(p, "all"); confirm(p); p.wait_for_function("document.querySelectorAll('.org .opt').length===6"); p.wait_for_timeout(300)
    assert toast_text(p) == "3 films moved" and gets(p, "split") == g + 1 and gets(p, "all") == a + 1, (gets(p, "split") - g, gets(p, "all") - a)
    assert p.evaluate("window.__scan") is False, "no Scanning wipe"; assert ticked(p) == []
    assert p.get_by_role("button", name="Undo the last move").is_enabled() and move_btn(p).is_disabled() and not p.errors
    p = org(b, 1280); p.clock.install(); moves_ok(p); pick3(p); p.route("**/api/all", lambda r: r.abort()); confirm(p)
    t = toast_text(p); assert t.startswith("3 films moved") and "could not refresh" in t.lower() and "Reload Organise" in t, t; assert toast_stays(p)
    assert p.locator(".org .opt input:enabled").count() == 0, "the stale plan stays locked"; forgive(p)

def plan_reply(status, body): return lambda r: r.fulfill(status=status, content_type="application/json", body=json.dumps(body))
def t_mcux3_9_fix_plan_check(b):   # a plan reply that is not a plan (error body, 500) is an error message, not a broken page
    for status, body in ((200, {"error": "nope"}), (500, {"items": []}), (200, [1, 2])):
        p = open_page(b, 1280); p.route("**/api/split", plan_reply(status, body))
        goto(p, "Organise"); p.wait_for_selector("#content .empty:has-text('The plan did not load')"); assert p.locator(".org").count() == 0 and not p.errors, (status, p.errors); forgive(p)

def t_mcux3_9_fix_focus(b):   # Select all and Clear keep keyboard focus when they become inactive (aria-disabled, not disabled)
    p = org(b, 1280); p.click(".org .obar button:has-text('Select all 8')")
    sel_all = p.locator(".org .obar button[aria-disabled=true]:has-text('All 8 selected')"); assert sel_all.count() == 1
    p.evaluate("document.querySelector(\".org .obar button[aria-label='Clear selection']\").focus()"); p.keyboard.press("Enter")
    assert ticked(p) == [] and p.evaluate("document.activeElement.ariaLabel") == "Clear selection", "focus stays on Clear after it empties the selection"
    assert p.get_attribute(".org .obar button[aria-label='Clear selection']", "aria-disabled") == "true"
    p.keyboard.press("Enter"); assert ticked(p) == [] and p.evaluate("document.activeElement.ariaLabel") == "Clear selection", "an inactive Clear ignores the key"
    p.evaluate("[...document.querySelectorAll('.org .obar button')].find(b=>b.textContent.startsWith('Select all')).focus()"); p.keyboard.press("Enter")
    assert len(ticked(p)) == 8 and p.evaluate("document.activeElement.textContent") == "All 8 selected", "focus stays on Select all"
    p.keyboard.press("Space"); assert len(ticked(p)) == 8

def t_mcux3_9_fix_plural(b):   # one film, one file, one folder
    one = [film("o1", "Solo Box", "Solo (2001)", 3_000_000_000)]
    p = org(b, 1280, plan=one, undo={"when": "1 Dec", "count": 1}); t = p.inner_text(".org")
    assert "1 film in 1 folder" in t and "1 film · 3.0 GB" in t and "1 file moved" in t and "1 of 1 film" not in t and "Select all 1" in t, t
    p.check(".org input[aria-label='Solo (2001)']"); assert "1 of 1 film" in p.inner_text(".org .obar") and move_btn(p).inner_text() == "Move 1 film into its own folder"
    p.clock.install(); moves_ok(p); confirm(p); assert toast_text(p) == "1 film moved"
    p = org(b, 1280, undo={"when": "1 Dec", "count": 1}); p.clock.install(); answer(p, "split-undo", body={"done": 1, "errors": []}); p.get_by_role("button", name="Undo the last move").click(); assert toast_text(p) == "1 file put back"

def t_mcux3_9_fix_hostile_and_esc(b):   # names are text, never markup; Esc closes the confirmation and posts nothing
    evil = film("x1", "<b id=pwn>Coll</b>", "<img src=x onerror=window.__pwn=1>", 1_000_000_000, src="<i>f</i>.mkv")
    p = org(b, 1280, plan=[evil, film("x2", "<b id=pwn>Coll</b>", "Fine (2002)", 1_000_000_000)]); p.wait_for_timeout(300)
    assert p.locator(".org img, .org #pwn, .org i").count() == 0 and p.evaluate("window.__pwn") is None
    assert "<img src=x onerror=window.__pwn=1>" in p.inner_text(".org") and "<b id=pwn>Coll</b>" in p.inner_text(".org")
    n = len(posted("/api/split")); p.check(".org input[aria-label='Fine (2002)']"); move_btn(p).click(); p.wait_for_selector("#modal.show"); p.keyboard.press("Escape")
    p.wait_for_selector("#modal:not(.show)", state="attached"); p.wait_for_timeout(200); assert len(posted("/api/split")) == n and ticked(p) == ["Fine (2002)"]

# ---- polish round (round-2 review of 2403bc3): dismissable persistent toasts, re-click while on Organise, nits ----
def t_mcux3_9_polish_toast(b):   # a stay toast has a 44 px Dismiss and goes away when you change page; an ordinary toast has neither
    for w in (1280, 390):
        p = org(b, w); p.clock.install(); pick3(p); answer(p, "split", abort=True); confirm(p); toast_text(p)
        d = p.locator("#toast button[aria-label='Dismiss']"); assert d.count() == 1, w; bb = d.bounding_box(); assert bb["width"] >= 43.5 and bb["height"] >= 43.5, (w, bb)
        assert not [s for s in short_controls(p) if "Dismiss" in s[0] or s[0] == "BUTTON:"], short_controls(p)
        assert p.inner_text("#toast") == UNSURE, "the X adds no text"
        d.click(); p.wait_for_selector("#toast:not(.show)", state="attached")
        confirm(p); toast_text(p); goto(p, "Requests"); p.wait_for_timeout(150); assert p.locator("#toast.show").count() == 0, (w, "a persistent toast does not follow you to another page")
        p.evaluate("toast('hello')"); assert p.locator("#toast button[aria-label='Dismiss']").count() == 0 and p.inner_text("#toast") == "hello"
        goto(p, "Settings"); p.wait_for_timeout(150); assert p.locator("#toast.show").count() == 1, "an ordinary toast keeps its own 6 s"
        forgive(p)

def t_mcux3_9_polish_reclick(b):   # click Organise in the menu while on it: the old page is locked at once, and Undo cannot throw
    p = org(b, 1280); ce = len(CLIENT_ERRORS)
    p.evaluate("()=>{const f0=window.fetch.bind(window); window.__held=[]; window.fetch=(u,i)=>(!(i&&i.method)&&/api\\/split$/.test(String(u)))?new Promise(res=>window.__held.push(()=>res(f0(u,i)))):f0(u,i)}")
    pick3(p); p.click("#nav .nav:has-text('Organise')"); p.wait_for_function("window.__held.length===1")
    assert p.get_by_role("button", name="Undo the last move").is_disabled() and move_btn(p).is_disabled() and p.locator(".org .opt input:enabled").count() == 0, "locked while the plan is on its way"
    assert p.get_attribute(".org .obar button[aria-label='Clear selection']", "aria-disabled") == "true"
    p.evaluate("putBack()")   # what a click would run: it must do nothing, not throw on the missing plan
    p.evaluate("window.__held.forEach(f=>f())"); p.wait_for_function("document.querySelectorAll('.org .opt input:enabled').length===8"); p.wait_for_timeout(200)
    assert not p.errors and len(CLIENT_ERRORS) == ce and ticked(p) == [] and posted("/api/split-undo") == [], (p.errors, posted("/api/split-undo"))

def t_mcux3_9_polish_nits(b):   # no Select all when no film can move; a blocked id in the selection is never sent
    p = org(b, 1280, plan=[film("c1", "Coastline Collection", "Coastline (2005)", 6_000_000_000, blocked="Coastline (2005).mkv already exists there")], undo=None)
    t = p.inner_text(".org .obar"); assert "Select all" not in t and "All 0" not in t and "No film can be moved yet" in t, t   # D12 (FIXB): the bar says no film can move, not "0 of 0"
    p = org(b, 1280); n = len(posted("/api/split")); p.evaluate("splitSel.add('c1'); orgSync()"); move_btn(p).click(force=True); p.wait_for_timeout(200)
    assert not p.locator("#modal.show").count() and len(posted("/api/split")) == n, "a blocked film is never in the move"
