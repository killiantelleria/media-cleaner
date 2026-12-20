"""Page tests of MCUX3-6 (R2): the Filters popover (Show, Select by what is wrong), the sort menu and viewGroups(). Run them with python tests/test_ui.py."""
import re
from uifake import *

def fl(lib, g, rel, size, cat, **kw):
    folder = rel.split("/")[0] if "/" in rel else ""
    return {"path": "media/%s/%s/%s" % (lib, g, rel), "group": g, "year": "", "folder": folder, "name": rel, "size": size, "cat": cat, **kw}
def tvf(g, rel, size, cat, **kw): return fl("tv", g, rel, size, cat, **kw)
MB = 10**6
# safe size / total size per title: Delta 9 / 9, Alpha 7 / 27, Beta 6 / 6, Echo 1 / 701, Foxtrot none / 200, Gamma none / 1220 (MB)
ALPHA = [tvf("Alpha", "S01/a.txt", 4 * MB, "junk"), tvf("Alpha", "S01/a.png", 3 * MB, "image"), tvf("Alpha", "S02/Deleted.mkv", 20 * MB, "extra")]
BETA = [tvf("Beta", "S0%d/b%d.nfo" % (i, i), 2 * MB, "junk") for i in (1, 2, 3)]
GAMMA = [tvf("Gamma", "S01/Gamma.avi", 1200 * MB, "other"), tvf("Gamma", "S01/Gamma.extra.mkv", 20 * MB, "extra")]
DELTA = [tvf("Delta", "S01/d.nfo", 9 * MB, "junk")]
ECHO = [tvf("Echo", "S01/Echo.S01E01.1080p.mkv", 400 * MB, "dup", best=True, dupkey="S01E01"), tvf("Echo", "S01/Echo.S01E01.720p.mkv", 300 * MB, "dup", best=False, dupkey="S01E01"), tvf("Echo", "S01/e.txt", MB, "junk")]
FOX = [tvf("Foxtrot", "S01/Fox.part1.mkv", 100 * MB, "parts"), tvf("Foxtrot", "S01/Fox.part2.mkv", 100 * MB, "parts")]
LIB = ALPHA + BETA + GAMMA + DELTA + ECHO + FOX
MOVIES = [fl("movies", "M1 Quiet", "M1.txt", 1 * MB, "junk"), fl("movies", "M2 Loud", "M2.txt", 9 * MB, "junk")]
SAFE_FIRST = ["Delta", "Alpha", "Beta", "Echo", "Foxtrot", "Gamma"]   # titles by safe-junk size, largest first, then the rest by name
LARGEST = ["Gamma", "Echo", "Foxtrot", "Alpha", "Delta", "Beta"]
NAME = ["Alpha", "Beta", "Delta", "Echo", "Foxtrot", "Gamma"]
def paths(lst, pred=lambda f: True): return sorted(f["path"] for f in lst if pred(f))
def picked(p): return sorted(p.evaluate("[...picked]"))
def order(p): return p.eval_on_selector_all("#content .poster .ptitle", "e=>e.map(x=>x.textContent)")
def fbtn(p): return p.locator("#filters button[aria-haspopup=dialog]")
def sbtn(p): return p.locator("#filters button[aria-haspopup=listbox]")
def dialog(p): return p.locator("#popover [role=dialog]")
def row(p, kind): return p.locator("#popover .prow:has(.k:text-is('%s'))" % kind)
def open_filters(p): fbtn(p).click(); dialog(p).wait_for(state="visible")
def sort_to(p, label): sbtn(p).click(); p.locator("#filters [role=option]:text-is('%s')" % label).click(); p.wait_for_function("document.querySelector('#filters [aria-haspopup=listbox]').textContent.includes(%r)" % label)
def focus_in(p, sel): return p.evaluate("s=>!!document.activeElement&&!!document.activeElement.closest(s)", sel)
def popover_open(p): return p.evaluate("[...document.getElementById('popover').children].some(c=>c.getClientRects().length>0)")
def bar_text(p): return p.inner_text("#bar .sum").replace("\n", " ")
def foot(p): return re.sub(r"\s+", " ", dialog(p).locator(".pfoot p").text_content()).strip()

def t_mcux3_6_ac1(b):   # Filters opens a dialog with the categories in view and their counts; risky kinds look and read risky; Esc, Done and a click outside close it
    p = open_page(b, 1280, tv=LIB)
    assert p.locator(".filter").count() == 0 and p.locator("#filters .filter").count() == 0, "the old category chips are gone"
    assert popover_open(p) is False and dialog(p).count() == 1 and fbtn(p).get_attribute("aria-haspopup") == "dialog"
    open_filters(p)
    d = dialog(p); assert d.get_attribute("aria-modal") == "true" and d.get_attribute("aria-label") == "Filters"
    assert focus_in(p, "#popover [role=dialog]"), "focus moves into the dialog"
    assert p.evaluate("document.activeElement.tagName") == "BUTTON" and p.evaluate("document.activeElement.textContent") == "All", "focus starts on the active Show choice (a deliberate choice over the literal first control, Reset: better dialog practice)"
    counts = {"Junk files": 6, "Loose images": 1, "Duplicates": 2, "Multi-part films": 2, "Extras": 2, "Other files": 1}
    labels = p.eval_on_selector_all("#popover .prow .k", "e=>e.map(x=>x.textContent)")
    assert labels == list(counts), labels   # in the CATS order, only the categories present in view (no Samples, no Empty folders)
    for kind, n in counts.items(): assert row(p, kind).locator(".ct").text_content() == str(n), (kind, row(p, kind).inner_text())
    for kind in ("Junk files", "Loose images"):
        assert "choose" not in (row(p, kind).get_attribute("class") or "") and "Safe junk" in row(p, kind).inner_text()
    for kind in ("Duplicates", "Multi-part films", "Extras", "Other files"):
        r = row(p, kind); assert "choose" in r.get_attribute("class") and "You choose, never selected for you" in r.inner_text(), (kind, r.inner_text())
        assert r.locator("input").evaluate("e=>getComputedStyle(e).borderTopStyle") == "dashed", "dashed warning box"
    assert row(p, "Junk files").locator("input").evaluate("e=>getComputedStyle(e).borderTopStyle") == "solid"
    assert [x.strip() for x in p.eval_on_selector_all("#popover .seg button", "e=>e.map(x=>x.textContent)")] == ["All", "Safe junk", "Needs your choice"]
    # Esc closes it, focus is back on the Filters button, and the selection is left alone (Esc does not clear it while a popover is open)
    p.keyboard.press("Escape"); p.click(".poster:has(.ptitle:text-is('Delta')) .pick input"); before = picked(p); assert before
    open_filters(p); p.keyboard.press("Escape")
    assert not popover_open(p) and p.evaluate("document.activeElement===document.querySelector('#filters [aria-haspopup=dialog]')"), "Esc closes and gives the focus back"
    assert picked(p) == before, "Esc closed the popover only"
    open_filters(p); dialog(p).locator(".pfoot button:text-is('Done')").click()
    assert not popover_open(p) and p.evaluate("document.activeElement===document.querySelector('#filters [aria-haspopup=dialog]')"), "Done closes"
    open_filters(p); p.mouse.click(120, 700)   # on the page, outside the popover
    assert not popover_open(p) and p.evaluate("document.activeElement===document.querySelector('#filters [aria-haspopup=dialog]')"), "a click outside closes"
    open_filters(p); dialog(p).locator("button[aria-label='Close filters']").click(); assert not popover_open(p)
    open_filters(p)   # Tab stays inside the dialog
    for _ in range(40): p.keyboard.press("Tab")
    assert focus_in(p, "#popover [role=dialog]")
    p.keyboard.press("Escape"); p.keyboard.press("Escape")   # the second Esc clears the selection again, as before
    assert picked(p) == [], picked(p)
    assert not p.errors, p.errors

def t_mcux3_6_ac2(b):   # a kind tick selects every file of that kind in view and nothing else; untick removes them; the footer matches the bar
    p = open_page(b, 1280, tv=LIB); open_filters(p)
    junk = [f for f in LIB if f["cat"] == "junk"]
    row(p, "Junk files").click()
    assert picked(p) == paths(junk), picked(p)
    n, size = len({f["group"] for f in junk}), "%d MB" % round(sum(f["size"] for f in junk) / MB)
    assert foot(p).startswith("%d selected" % n) and ("%d files · %s" % (len(junk), size)) in foot(p), foot(p)
    assert bar_text(p).startswith("%d selected" % n) and ("%d files · %s" % (len(junk), size)) in bar_text(p), (bar_text(p), foot(p))
    assert row(p, "Junk files").locator("input").is_checked() and not row(p, "Loose images").locator("input").is_checked()
    row(p, "Junk files").click(); assert picked(p) == [] and not row(p, "Junk files").locator("input").is_checked()
    assert foot(p).startswith("0 selected"), foot(p)
    row(p, "Duplicates").click()   # the copies that are not the suggested one
    assert picked(p) == paths(ECHO, lambda f: f["cat"] == "dup" and not f["best"]), picked(p)
    assert foot(p).startswith("1 selected") and "1 file · 300 MB" in foot(p), foot(p)
    row(p, "Multi-part films").click(); row(p, "Extras").click(); row(p, "Other files").click()   # risky kinds select on an explicit tick
    assert picked(p) == paths(LIB, lambda f: f["cat"] in ("extra", "parts", "other") or (f["cat"] == "dup" and not f["best"])), picked(p)
    for k in ("Multi-part films", "Extras", "Other files", "Duplicates"): row(p, k).click()
    assert picked(p) == [], picked(p)
    # a title ticked on its card makes the kind partly selected; the search narrows what "in view" means
    p.keyboard.press("Escape"); p.click(".poster:has(.ptitle:text-is('Alpha')) .pick input"); open_filters(p)
    assert row(p, "Junk files").locator("input").evaluate("e=>e.indeterminate"), "1 of 6 junk files is selected"
    p.keyboard.press("Escape"); p.keyboard.press("Escape"); p.fill("#q", "bet"); open_filters(p)
    assert row(p, "Junk files").locator(".ct").text_content() == "3" and row(p, "Extras").count() == 0
    row(p, "Junk files").click(); assert picked(p) == paths(BETA), picked(p)
    assert not p.errors, p.errors

def t_mcux3_6_ac3(b):   # Show narrows the grid and the strip; Select all follows the view; Reset goes back to All and the default sort, selection untouched
    p = open_page(b, 1280, tv=LIB); open_filters(p)
    p.click("#popover .seg button:text-is('Safe junk')")
    assert order(p) == ["Delta", "Alpha", "Beta", "Echo"], order(p)   # titles with at least one safe file
    assert p.inner_text("#strip b").strip() == "Safe junk in 4 of 4 titles: 7 files, 23 MB" and p.locator("#strip button:text-is('Select all safe (4)')").count() == 1, p.inner_text("#strip b")
    assert p.locator("#popover .seg button.on").text_content() == "Safe junk" and p.locator("#popover .seg button.on").get_attribute("aria-pressed") == "true"
    p.click("#popover .seg button:text-is('Needs your choice')")
    assert order(p) == ["Alpha", "Echo", "Foxtrot", "Gamma"], order(p)   # titles with at least one risky file
    assert p.inner_text("#strip b").strip() == "Safe junk in 2 of 4 titles: 3 files, 8 MB" and p.locator("#strip button:text-is('Select all safe (2)')").count() == 1, p.inner_text("#strip b")
    assert row(p, "Junk files").locator(".ct").text_content() == "2" and row(p, "Samples").count() == 0, "the counts follow the view"
    row(p, "Extras").click()
    assert picked(p) == paths(ALPHA + GAMMA, lambda f: f["cat"] == "extra"), picked(p)
    p.keyboard.press("Escape")
    assert p.locator("#bar .linkbtn").text_content() == "Select all 2", p.locator("#bar .linkbtn").text_content()   # M = the titles in view that are not Review cards
    p.click("#bar .linkbtn")
    assert set(paths(ALPHA + ECHO, lambda f: f["cat"] in ("junk", "image"))) <= set(picked(p)) and not set(paths(BETA + DELTA)) & set(picked(p)), "Select all 2 adds the safe files of the titles in view only"
    p.click("#bar button[aria-label='Clear selection']")
    p.click("#strip button.primary"); assert picked(p) == paths(ALPHA + ECHO, lambda f: f["cat"] in ("junk", "image")), picked(p)
    keep = picked(p); sort_to(p, "Name A to Z"); open_filters(p)
    dialog(p).locator("header button:text-is('Reset')").click()
    assert order(p) == SAFE_FIRST, order(p)   # back to All and to the default sort
    assert p.locator("#popover .seg button.on").text_content() == "All" and "Safe junk first" in sbtn(p).text_content()
    assert picked(p) == keep, "Reset leaves the selection alone"
    assert not p.errors, p.errors

def t_mcux3_6_ac4(b):   # the three sorts, the choice kept across TV shows and Movies in one visit, and viewGroups() (what the drawer walks) in the same order
    p = open_page(b, 1280, tv=LIB, movies=MOVIES)
    assert order(p) == SAFE_FIRST and "Safe junk first" in sbtn(p).text_content() and sbtn(p).get_attribute("aria-haspopup") == "listbox", order(p)
    assert p.evaluate("viewGroups().map(g=>g[0])") == SAFE_FIRST
    sort_to(p, "Largest first"); assert order(p) == LARGEST, order(p); assert p.evaluate("viewGroups().map(g=>g[0])") == LARGEST
    sort_to(p, "Name A to Z"); assert order(p) == NAME, order(p); assert p.evaluate("viewGroups().map(g=>g[0])") == NAME
    goto(p, "Movies"); p.wait_for_selector(".poster:has(.ptitle:text-is('M1 Quiet'))")
    assert order(p) == ["M1 Quiet", "M2 Loud"] and "Name A to Z" in sbtn(p).text_content(), (order(p), sbtn(p).text_content())   # M2 has the larger safe size: Safe junk first would list it first
    sort_to(p, "Safe junk first"); assert order(p) == ["M2 Loud", "M1 Quiet"], order(p)
    goto(p, "TV shows"); p.wait_for_selector(".poster:has(.ptitle:text-is('Delta'))")
    assert order(p) == SAFE_FIRST and "Safe junk first" in sbtn(p).text_content(), order(p)
    # the menu is a listbox: arrows move, Enter chooses, Esc closes with the selection left alone
    p.click("#content .poster:has(.ptitle:text-is('Beta')) .pick input"); before = picked(p)
    sbtn(p).click(); assert p.locator("#filters [role=listbox] [role=option]").count() == 3 and sbtn(p).get_attribute("aria-expanded") == "true"
    assert p.locator("#filters [role=option][aria-selected=true]").text_content() == "Safe junk first"
    p.keyboard.press("Escape"); assert p.locator("#filters [role=listbox]").is_hidden() and picked(p) == before and p.evaluate("document.activeElement===document.querySelector('#filters [aria-haspopup=listbox]')")
    sbtn(p).click(); p.keyboard.press("ArrowDown"); p.keyboard.press("ArrowDown"); p.keyboard.press("Enter")
    p.wait_for_function("document.querySelector('#filters [aria-haspopup=listbox]').textContent.includes('Name A to Z')")
    assert order(p) == NAME and p.evaluate("document.activeElement===document.querySelector('#filters [aria-haspopup=listbox]')"), order(p)
    sbtn(p).click(); p.mouse.click(120, 700); assert p.locator("#filters [role=listbox]").is_hidden(), "a click outside closes the menu"
    # Show does not carry over to the other page; the view is the same from the sort's point of view on Junk (name order, no Filters button)
    open_filters(p); p.click("#popover .seg button:text-is('Needs your choice')"); p.keyboard.press("Escape")
    goto(p, "Movies"); p.wait_for_selector(".poster"); assert len(order(p)) == 2, "Show starts at All on another page"
    assert not p.errors, p.errors

def t_mcux3_6_ac5(b):   # a phone: the popover is a bottom sheet, every control 44 px, no sideways scroll, no chips; the head controls fit too
    for theme in ("light", "dark"):
        p = open_page(b, 390, tv=LIB)
        p.evaluate("t=>document.documentElement.setAttribute('data-theme',t)", theme)
        assert p.locator(".filter").count() == 0 and no_h_scroll(p) and short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
        open_filters(p); d = dialog(p); box = d.bounding_box()
        assert box["x"] == 0 and round(box["width"]) == 390 and abs(box["y"] + box["height"] - 844) <= 1, box   # a sheet on the bottom edge, full width
        assert p.locator("#popover .scrim, #popover .popscrim").first.is_visible(), "the sheet dims the page"
        assert d.evaluate("e=>getComputedStyle(e).borderBottomLeftRadius")=="0px" and d.evaluate("e=>getComputedStyle(e).position") == "fixed"
        assert short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
        hs = p.eval_on_selector_all("#popover .prow, #popover .seg button, #popover .pfoot button, #popover header button", "e=>e.filter(x=>x.getClientRects().length).map(x=>Math.round(x.getBoundingClientRect().height))")
        assert hs and min(hs) >= 44, hs
        assert no_h_scroll(p) and d.evaluate("e=>e.scrollWidth<=e.clientWidth"), "no sideways scroll in the sheet"
        row(p, "Junk files").click(); assert len(picked(p)) == 6
        p.keyboard.press("Escape"); assert not popover_open(p)
        sbtn(p).click(); hs = p.eval_on_selector_all("#filters [role=option]", "e=>e.map(x=>Math.round(x.getBoundingClientRect().height))"); assert hs and min(hs) >= 44, hs
        assert no_h_scroll(p) and p.evaluate("(()=>{const r=document.querySelector('#filters [role=listbox]').getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})()"), "the sort menu stays on screen"
        assert not p.errors, p.errors

def t_mcux3_6_risk_follows_settings(b):   # a category the owner turns safe or risky in Settings changes its row style on the next paint
    p = open_page(b, 1280, tv=LIB); open_filters(p)
    assert "choose" in row(p, "Extras").get_attribute("class")
    p.keyboard.press("Escape"); p.evaluate("CATS.extra[1]=1; render()"); open_filters(p)
    assert "choose" not in row(p, "Extras").get_attribute("class") and "Safe junk" in row(p, "Extras").inner_text(), row(p, "Extras").inner_text()
    p.keyboard.press("Escape"); p.evaluate("CATS.junk[1]=0; render()"); open_filters(p)
    assert "choose" in row(p, "Junk files").get_attribute("class") and "You choose" in row(p, "Junk files").inner_text()
    assert not p.errors, p.errors

def t_mcux3_6_hidden_picks(b):   # a pick outside the search stays when a kind is ticked and unticked in the narrowed view
    p = open_page(b, 1280, tv=LIB); alpha_junk = paths(ALPHA, lambda f: f["cat"] == "junk")
    p.click(".poster:has(.ptitle:text-is('Alpha')) .pick input")
    p.fill("#q", "bet"); open_filters(p)
    row(p, "Junk files").click(); assert picked(p) == sorted(paths(BETA) + paths(ALPHA, lambda f: f["cat"] in ("junk", "image"))), picked(p)
    row(p, "Junk files").click()
    assert picked(p) == paths(ALPHA, lambda f: f["cat"] in ("junk", "image")) and set(alpha_junk) <= set(picked(p)), "Alpha's pick survives"
    assert not p.errors, p.errors

def t_mcux3_6_order_numeric_and_ties(b):   # Season 2 before Season 10; equal sizes fall back to the name in every sort
    tv = [tvf(n, "S01/x.nfo", 5 * MB, "junk") for n in ("Show 10", "Show 2", "Show 1")] + [tvf("Zulu", "S01/y.nfo", 5 * MB, "junk"), tvf("Alpha2", "S01/y.nfo", 5 * MB, "junk")]
    p = open_page(b, 1280, tv=tv)
    want = ["Alpha2", "Show 1", "Show 2", "Show 10", "Zulu"]
    assert order(p) == want, order(p)   # all five tie on safe size: by name, numerically
    sort_to(p, "Largest first"); assert order(p) == want, order(p)
    sort_to(p, "Name A to Z"); assert order(p) == want, order(p)

def t_mcux3_6_scroll_follows_button(b):   # the popover stays under the Filters button when the page scrolls
    tv = [tvf("T%02d" % i, "S01/x.nfo", MB, "junk") for i in range(1, 41)]
    p = open_page(b, 1280, tv=tv); open_filters(p)
    gap = lambda: p.evaluate("(()=>{const a=document.querySelector('#filters button[aria-haspopup=dialog]').getBoundingClientRect(),d=document.querySelector('#popover .pop').getBoundingClientRect();return Math.round(d.top-a.bottom)})()")
    assert gap() == 8, gap()
    p.evaluate("window.scrollTo(0, 60)"); p.wait_for_function("scrollY>0"); p.wait_for_timeout(150)
    assert popover_open(p) and gap() == 8, gap()

def t_mcux3_6_popover_keeps_siblings(b):   # filters.js adds its nodes to #popover and leaves what other files put there
    p = open_page(b, 1280, tv=LIB)
    p.evaluate("document.getElementById('popover').replaceChildren(); document.getElementById('popover').append(Object.assign(document.createElement('i'),{id:'other'})); for(const k in fx)delete fx[k]; render()"); open_filters(p); p.keyboard.press("Escape")
    assert p.locator("#popover #other").count() == 1
