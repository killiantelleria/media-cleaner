"""Page tests of MCUX3-8 (R3): Junk as a poster grid with days-left badges, the "3 days or less" band and the drawer's "Moved to Junk on <date>".
Seam: Playwright page against the fake server on a junk fixture (items carry "junked": "YYYY-MM-DD" as /api/all does since MCUX3-8).
The HTTP side (the junked date in /api/all) is tested in tests/test_app.py. Run them with python tests/test_ui.py."""
import copy, datetime as dt
import uifake
from uifake import *

import time
def day(n): return (dt.date.today() - dt.timedelta(days=n)).isoformat()   # the day n days ago (the drawer shows the server's date string)
def jfile(g, rel, days, lib="tv", size=2 * 10**6, off=3600):   # a junk item: cat junked; "junkedTs" = the stamp, `days` days ago plus `off` seconds (an hour past the day boundary, so the floored days left are whole); None = no stamp
    ts = 0 if days is None else int(time.time() - days * 86400 + off)
    return {"path": "media/%s/%s/%s" % (lib, g, rel), "group": g, "year": "", "folder": "S01", "name": rel, "size": size, "cat": "junked", "lib": lib,
            "junked": "" if not ts else dt.date.fromtimestamp(ts).isoformat(), "junkedTs": ts}
def title(g, days, lib="tv", n=2): return [jfile(g, "S01/f%d.nfo" % i, days, lib) for i in range(n)]
def stg(n):
    s = copy.deepcopy(fresh()["settings"]); s["purgeDays"] = n; return s
def junk_page(b, junk, days=14, width=1280, **kw):
    p = open_page(b, width, junk=junk, settings=stg(days), **kw); goto(p, "Junk"); p.wait_for_selector(".poster"); return p
def titles(p): return p.eval_on_selector_all("#content .poster .ptitle", "els=>els.map(e=>e.textContent)")
def badges(p): return p.eval_on_selector_all("#content .poster", "els=>els.map(e=>(e.querySelector('.timer')||{}).textContent||'')")
def paths_of(lst, *gs): return sorted(f["path"] for f in lst if f["group"] in gs)
def ids_picked(p): return p.evaluate("[...picked].sort()")
def band(p): return " ".join(p.inner_text("#strip").split())

SOON = title("Old Show", 12) + title("Mid Show", 11) + title("New Show", 2)   # purge 14 -> 2 d, 3 d, 12 d

def t_mcux3_8_ac2(b):   # badges "2 d", "3 d", "12 d" in that order; no badge and the 1.1.1 sub when Delete-after is 0
    p = junk_page(b, [*SOON[4:], *SOON[:2], *SOON[2:4]])   # the server order is not the page order
    assert titles(p) == ["Old Show", "Mid Show", "New Show"] and badges(p) == ["2 d", "3 d", "12 d"], (titles(p), badges(p))
    sub = p.inner_text("#sub"); assert "6 files waiting" in sub and "Restore them or delete them for good" in sub and "after 14 days" in sub, sub
    assert p.evaluate("viewGroups().map(g=>g[0].split('\\n')[0])") == titles(p), "the drawer, the keys and Select all walk the same order as the cards"
    assert not p.errors, p.errors
    q = junk_page(b, SOON, days=0)   # Delete-after off: no badge, sorted oldest first, the sub as in 1.1.1
    assert q.locator(".timer").count() == 0 and titles(q) == ["Old Show", "Mid Show", "New Show"], (titles(q), badges(q))
    assert q.inner_text("#sub") == "6 files waiting, 12 MB. Restore them or delete them for good.", q.inner_text("#sub")
    assert q.locator("#strip *").count() == 0, "no band without Delete-after"

def t_mcux3_8_unknown_and_card(b):   # no stamp: no badge, last, then by name; the card says TV / Movie and the size; the badge is the title's soonest file
    junk = title("Zed Show", None) + title("Abe Show", None) + [jfile("Film One", "Film One.mkv", 5, "movies", 900 * 10**6), jfile("Film One", "Film One.nfo", 1, "movies")] + title("Late Show", 1)
    p = junk_page(b, junk)
    assert titles(p) == ["Film One", "Late Show", "Abe Show", "Zed Show"], titles(p)   # Film One has a file from 5 days ago (9 d left), Late Show 1 day ago (13 d)
    assert badges(p) == ["9 d", "13 d", "", ""], badges(p)
    meta = p.eval_on_selector_all("#content .poster .pmeta", "els=>els.map(e=>e.innerText.replace(/\\s+/g,' ').trim())")
    assert meta == ["Movie · 902 MB", "TV · 4 MB", "TV · 4 MB", "TV · 4 MB"], meta
    assert p.eval_on_selector_all("#content .poster .rmark, #content .poster .pdot", "els=>els.filter(e=>e.offsetParent).length") == 0 and p.locator("#content .poster .timer").count() == 2, "no shield or green dot on Junk"

def t_mcux3_8_ac3(b):   # the band: count of titles with 3 days or less, "Select them" picks every file of those titles, absent when none
    junk = title("Old Show", 12, n=3) + title("Mid Show", 11) + title("New Show", 2)
    p = junk_page(b, junk); assert band(p).startswith("2 titles are deleted for good in 3 days or less"), band(p)
    assert p.locator("#strip button:text-is('Select them')").count() == 1 and ids_picked(p) == []
    p.click("#strip button:text-is('Select them')")
    assert ids_picked(p) == sorted("junk:" + x for x in paths_of(junk, "Old Show", "Mid Show")), ids_picked(p)
    assert p.locator("#strip button:text-is('Select them')").count() == 0 and "selected" in band(p).lower(), band(p)
    assert p.inner_text("#bar b") == "2 selected" and p.locator("#bar button.primary").inner_text().strip() == "Restore 5 files"
    p.click("#bar button[aria-label='Clear selection']"); assert p.locator("#strip button:text-is('Select them')").count() == 1   # the band follows the selection
    one = junk_page(b, title("Old Show", 12) + title("New Show", 2)); assert band(one).startswith("1 title is deleted for good in 3 days or less"), band(one)
    none = junk_page(b, title("New Show", 2) + title("Other", 5)); assert none.locator("#strip *").count() == 0, band(none)
    off = junk_page(b, title("Old Show", 12), days=0); assert off.locator("#strip *").count() == 0
    late = junk_page(b, title("Overdue", 30)); assert band(late).startswith("1 title is deleted for good") and badges(late) == ["0 d"], (band(late), badges(late))

def t_mcux3_8_ac4(b):   # Restore F files posts /api/restore with the picked paths; Delete all keeps the DELETE modal and posts the listed paths; empty Junk
    p = junk_page(b, SOON); tick = lambda g: p.locator(".poster:has(.ptitle:text-is('%s')) .pick input" % g).click()
    tick("Old Show"); tick("New Show"); assert p.locator("#bar button.primary").inner_text().strip() == "Restore 4 files"
    p.click("#bar button.primary")
    for _ in range(40):
        if posted("/api/restore"): break
        p.wait_for_timeout(100)
    assert [sorted(x["paths"]) for x in posted("/api/restore")] == [paths_of(SOON, "Old Show", "New Show")], posted("/api/restore")
    q = junk_page(b, SOON); q.click(".poster:has(.ptitle:text-is('Mid Show')) .pick input"); q.click("#bar button.danger")
    q.wait_for_selector("#modal.show"); assert "6 files for good?" in q.inner_text("#modal") and "cannot be undone" in q.inner_text("#modal")
    q.fill("#modal input", "DELETE"); q.click("#modal button.danger")
    for _ in range(40):
        if posted("/api/delete"): break
        q.wait_for_timeout(100)
    assert [sorted(x["paths"]) for x in posted("/api/delete")] == [sorted(f["path"] for f in SOON)], posted("/api/delete")
    e = open_page(b, 1280, junk=[]); goto(e, "Junk"); e.wait_for_selector(".empty"); assert "Junk is empty" in e.inner_text("#content") and e.locator("#strip *").count() == 0

def t_mcux3_8_drawer_date(b):   # the drawer says "Moved to Junk on <date>" per file; a file with no stamp says "Waiting in Junk"
    junk = title("Old Show", 12) + [jfile("Old Show", "S01/nostamp.nfo", None)]
    p = junk_page(b, junk); p.click(".poster:has(.ptitle:text-is('Old Show')) .open"); p.wait_for_selector("#drawer.show, #drawer.open, #drawer .frow")
    t = p.inner_text("#drawer"); assert t.count("Moved to Junk on " + day(12)) == 2 and t.count("Waiting in Junk") == 1, t
    assert p.evaluate("files.filter(f=>f.id.startsWith('junk:')).every(f=>f.junked)"), "every junk file still counts as junked"

def box(p, sel): return p.eval_on_selector_all(sel, "els=>els.map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]})")
def lum(rgb):
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    r, g, b = [f(c / 255) for c in rgb]; return .2126 * r + .7152 * g + .0722 * b
def ratio(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x + .05) / (y + .05)
def over(fg, bg, a): return [fg[i] * a + bg[i] * (1 - a) for i in range(3)]
def timer_colors(p):   # [text colour, own background rgba] of every badge on the page
    return p.eval_on_selector_all(".timer", "els=>els.map(e=>{const s=getComputedStyle(e);return [s.color,s.backgroundColor]})")
def rgba(s): v = [float(x) for x in s[s.index("(") + 1:-1].replace("/", ",").replace(" ", ",").split(",") if x]; return v[:3], (v[3] if len(v) > 3 else 1.0)

def t_mcux3_8_ac5(b):   # 390 px: two columns, badges legible on their own background (worst case: over white art), no small targets, no sideways scroll
    junk = title("Old Show", 12) + title("Mid Show", 11) + title("New Show", 2) + title("Fourth", 8)
    p = junk_page(b, junk, width=390)
    xs = sorted({r[0] for r in box(p, "#content .poster")}); assert len(xs) == 2, xs
    assert no_h_scroll(p) and p.errors == [], p.errors
    assert not short_controls(p) and not small_hits(p), (short_controls(p), small_hits(p))
    assert "2 titles" in band(p) and p.locator("#strip button:text-is('Select them')").bounding_box()["height"] >= 43.5
    for fg, bg in timer_colors(p):
        (c, _), (k, a) = rgba(fg), rgba(bg); worst = over(k, [255, 255, 255], a)   # the badge's own background on a white poster
        assert ratio(c, worst) >= 4.5, (fg, bg, ratio(c, worst))
    p.click(".poster:first-child .pick"); p.click("#strip button:text-is('Select them')")   # bar and band together: still no small target and no sideways scroll
    assert no_h_scroll(p) and not short_controls(p) and not small_hits(p), (short_controls(p), small_hits(p))
    p.click(".poster:first-child .open"); p.wait_for_selector("#drawer .frow"); assert no_h_scroll(p)

def t_mcux3_8_never_more_than_allowed(b):   # days left are floored from the stamp: 1 day 23 hours left reads "1 d", never "2 d"; due now reads "0 d"
    junk = [jfile("Almost", "S01/a.nfo", 12, off=-3600), jfile("Exact", "S01/a.nfo", 12, off=3600), jfile("Due", "S01/a.nfo", 14, off=-60), jfile("Fresh", "S01/a.nfo", 0, off=0), jfile("Edge", "S01/a.nfo", 13, off=-3600)]
    p = junk_page(b, junk); assert titles(p) == ["Due", "Edge", "Almost", "Exact", "Fresh"] and badges(p) == ["0 d", "0 d", "1 d", "2 d", "13 d"], (titles(p), badges(p))
    tip = p.eval_on_selector_all("#content .poster .timer", "els=>els.map(e=>[e.dataset.days,e.title])")
    assert tip[0] == ["0", "Due now: it is deleted for good at the next daily check"], tip   # overdue
    assert tip[1] == ["0", "Less than a day left before it is deleted for good"], tip   # 23 hours left: "0 d", but not due yet
    assert tip[2] == ["1", "At least 1 day left before it is deleted for good"] and tip[4] == ["13", "At least 13 days left before it is deleted for good"], tip
    assert band(p).startswith("4 titles are deleted for good in 3 days or less"), band(p)   # Due, Edge, Almost and Exact are at 3 days or less; Fresh is not

def t_mcux3_8_time_zones(b):   # the days left do not depend on the browser's time zone (the old date maths did, around midnight)
    junk = title("Old Show", 12) + title("Mid Show", 11) + title("New Show", 2)
    for tz in ("Pacific/Kiritimati", "Pacific/Pago_Pago", "UTC"):
        p = junk_page(b, junk, tz=tz); assert titles(p) == ["Old Show", "Mid Show", "New Show"] and badges(p) == ["2 d", "3 d", "12 d"], (tz, titles(p), badges(p))

def t_mcux3_8_future_stamp(b):   # a stamp in the future (a clock that is off) is unknown: no badge, last place, not in the band
    junk = title("Zed", 5) + [jfile("Ahead", "S01/a.nfo", -2)] + title("Mid", 11)
    p = junk_page(b, junk); assert titles(p) == ["Mid", "Zed", "Ahead"] and badges(p) == ["3 d", "9 d", ""], (titles(p), badges(p))
    assert band(p).startswith("1 title is deleted for good in 3 days or less")

def t_mcux3_8_search_keeps_the_title_age(b):   # a search that matches only a title's NEWER file does not change its badge, order or the band; Select them takes all its files
    split = [jfile("Split", "S01/old.nfo", 12), jfile("Split", "S01/new.txt", 1)]; other = [jfile("Other", "S01/new.txt", 5), jfile("Other", "S01/b.nfo", 5)]
    p = junk_page(b, other + split); assert titles(p) == ["Split", "Other"] and badges(p) == ["2 d", "9 d"], (titles(p), badges(p))
    p.fill("#q", "new.txt"); p.wait_for_function("document.querySelectorAll('#content .poster').length===2")
    assert titles(p) == ["Split", "Other"] and badges(p) == ["2 d", "9 d"], (titles(p), badges(p))   # not "13 d" for Split, and not sorted after Other
    assert band(p).startswith("1 title is deleted for good in 3 days or less"), band(p)
    p.click("#strip button:text-is('Select them')"); assert ids_picked(p) == sorted("junk:" + x for x in paths_of(split, "Split")), ids_picked(p)   # the hidden old.nfo too

def later(p, seconds): p.clock.set_system_time(dt.datetime.fromtimestamp(p.evaluate("Date.now()") / 1000 + seconds, dt.timezone.utc))   # the page clock jumps ahead, no timer fires
def fresh_page(b, junk=None):   # purge 14: "Soon" 11 days ago (3 d left, in the band), "Later" 10 days ago (4 d left); the page clock is the test's, installed before Junk opens
    p = open_page(b, 1280, junk=junk or [*title("Soon", 11), *title("Later", 10)], settings=stg(14)); p.clock.install(); goto(p, "Junk"); p.wait_for_selector(".poster"); return p
def t_mcux3_8_stays_fresh_timer(b):   # an open Junk page is not stale: a day later (no navigation) the 60 s timer redraws badges, tooltips, the soon class and the band
    p = fresh_page(b); assert badges(p) == ["3 d", "4 d"] and band(p).startswith("1 title is "), (badges(p), band(p))
    p.clock.fast_forward(86400 * 1000 + 120000)
    p.wait_for_function("()=>[...document.querySelectorAll('#content .poster .timer')].map(e=>e.textContent.trim()).join()==='2 d,3 d'")
    assert p.eval_on_selector_all("#content .poster .timer", "els=>els.map(e=>[e.dataset.days,e.classList.contains('soon'),e.title])") == [["2", True, "At least 2 days left before it is deleted for good"], ["3", True, "At least 3 days left before it is deleted for good"]]
    assert "at least 2 days left" in p.get_attribute("#content .poster:first-child .open", "aria-label") and p.get_attribute("#content .poster:first-child .open", "aria-label").count("left") == 1, "the label is rebuilt, not appended to"
    assert band(p).startswith("2 titles are deleted for good in 3 days or less"), band(p)
    assert titles(p) == ["Soon", "Later"] and not p.errors, p.errors

def t_mcux3_8_stays_fresh_visible(b):   # coming back to the tab (visibilitychange) refreshes at once, without waiting for the timer
    p = fresh_page(b); p.wait_for_timeout(600); later(p, 86400 + 120)   # time passed while the tab slept: no timer has fired
    assert badges(p) == ["3 d", "4 d"]; p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_function("()=>[...document.querySelectorAll('#content .poster .timer')].map(e=>e.textContent.trim()).join()==='2 d,3 d'"); assert band(p).startswith("2 titles")
    p.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true})"); later(p, 86400); p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_timeout(200); assert badges(p) == ["2 d", "3 d"], "a hidden tab does not redraw"

def t_mcux3_8_timer_lifecycle(b):   # one timer while on Junk, none on other pages, no second one when Junk draws again or is entered again
    p = fresh_page(b); p.evaluate("window.__si=[]; window.__ci=[]; const si=window.setInterval, ci=window.clearInterval; window.setInterval=(f,t,...a)=>{const i=si(f,t,...a); if(t===60000)__si.push(i); return i}; window.clearInterval=(i)=>{__ci.push(i); return ci(i)}")
    first = p.evaluate("jTimer"); assert first
    p.fill("#q", "S"); p.fill("#q", ""); p.wait_for_selector(".poster"); assert p.evaluate("__si") == [] and p.evaluate("jTimer") == first, "drawing Junk again starts no second timer"
    goto(p, "Movies"); p.wait_for_selector(".empty, .poster"); assert p.evaluate("jTimer") == 0 and first in p.evaluate("__ci"), "leaving Junk clears its timer"
    p.clock.fast_forward(5 * 60 * 1000); assert not p.errors, p.errors
    goto(p, "Junk"); p.wait_for_selector(".poster"); assert p.evaluate("jTimer") != 0 and len(p.evaluate("__si")) == 1 and badges(p) == ["3 d", "4 d"]
