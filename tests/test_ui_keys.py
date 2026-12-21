"""Page tests of MCUX3-4 (R1): shift-click range, the roving tab stop and the keyboard of the poster grid, the one-time hint.
Seam: Playwright keyboard and mouse events on the fixture grid. Run them with python tests/test_ui.py."""
from uifake import *

def tvf(g, rel, size, cat): return {"path": "media/tv/%s/%s" % (g, rel), "group": g, "year": "", "folder": rel.split("/")[0], "name": rel, "size": size, "cat": cat}
def safe_titles(n, extra=()):   # n titles T01..Tn with two safe files each, plus the files in extra
    return [tvf("T%02d" % i, "S01/%s" % nm, s, c) for i in range(1, n + 1) for nm, s, c in (("a.txt", 4 * 10**6, "junk"), ("b.png", 3 * 10**6, "image"))] + list(extra)
def risky(g): return tvf(g, "S01/%s.avi" % g, 10**9, "other")   # a title with only a risky file: a Review card
SAFE = {"junk", "image", "sample", "folder"}
def safe_paths(lst, titles=None): return sorted(f["path"] for f in lst if f["cat"] in SAFE and (titles is None or f["group"] in titles))
def titles(*nums): return ["T%02d" % n for n in nums]

def settle(p):   # the poster art arrives in rounds and redraws the grid each time: wait until it is quiet
    p.wait_for_function("busy===0&&queue.length===0"); p.wait_for_timeout(400)
def page(b, width, lst, **kw): p = open_page(b, width, tv=lst, **kw); p.evaluate("fSort='name'; render()"); settle(p); return p
def cards(p): return p.locator(".grid > .poster")
def ctl(p, i): return cards(p).nth(i).locator(".pick input, .reviewpill").first   # the card's focus target: the tick, or the Review pill
def ticked(p): return p.eval_on_selector_all(".grid > .poster", "els=>els.filter(e=>e.querySelector('.pick input:checked')).map(e=>e.querySelector('.ptitle').textContent)")
def picked(p): return sorted(p.evaluate("[...picked]"))
def focused(p): return p.evaluate("(document.activeElement.ariaLabel||document.activeElement.textContent||'').trim()")
def on_card(p, t): return focused(p).endswith(" of " + t)   # "Select the safe files of T02"
def in_grid(p): return p.evaluate("!!document.activeElement.closest('#content')")
def cols(p): return p.eval_on_selector(".grid", "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
def shift_click(p, i, where=".pick input"): cards(p).nth(i).locator(where).click(modifiers=["Shift"])
def clear(p): p.click("#bar button[aria-label='Clear selection']")
def tip(p): return p.locator("#mc-hint")
def tip_text(p): return " ".join(tip(p).inner_text().split())
HINT = "Shift click another card to select a range · Esc clears"

def t_mcux3_4_ac1(b):   # tick card 2, shift-click card 6: 2 to 6 ticked (the Review card between stays without a tick); untick 4, shift-click 2: 2 to 4 unticked, 5 and 6 stay
    p = page(b, 1280, safe_titles(6, [risky("T02x")]))   # T01 T02 T02x(review) T03 T04 T05 T06: card 3 is the Review card
    names = p.eval_on_selector_all(".grid > .poster .ptitle", "els=>els.map(e=>e.textContent)"); assert names[2] == "T02x" and cards(p).nth(2).locator(".reviewpill").count() == 1, names
    ctl(p, 1).click(); shift_click(p, 5); assert ticked(p) == titles(2, 3, 4, 5), ticked(p)   # cards 2, 4, 5, 6
    assert cards(p).nth(2).locator("input").count() == 0 and "sel" not in cards(p).nth(2).get_attribute("class")
    assert picked(p) == safe_paths(safe_titles(6), titles(2, 3, 4, 5)), picked(p)   # the Review card's risky file was not added
    ctl(p, 3).click(); assert ticked(p) == titles(2, 4, 5), ticked(p)   # untick card 4 (T03)
    shift_click(p, 1); assert ticked(p) == titles(4, 5), ticked(p)   # cards 2 to 4 unticked; 5 and 6 (T04, T05) stay ticked
    assert picked(p) == safe_paths(safe_titles(6), titles(4, 5)) and not p.errors, p.errors

def t_mcux3_4_ac1_body_and_anchor(b):   # a shift-click on the poster itself ranges too (the drawer stays shut); no anchor = a plain tick; Clear forgets the anchor
    p = page(b, 1280, safe_titles(6))
    shift_click(p, 2, ".open"); assert ticked(p) == titles(3) and not p.locator("#drawer.show").count(), ticked(p)   # no anchor yet: a plain tick of that card
    shift_click(p, 4, ".open"); assert ticked(p) == titles(3, 4, 5), ticked(p)
    clear(p); assert ticked(p) == [] and picked(p) == []
    shift_click(p, 0); assert ticked(p) == titles(1), ticked(p)   # the anchor was cleared: card 1 alone, no range from card 3
    shift_click(p, 3); assert ticked(p) == titles(1, 2, 3, 4), ticked(p)   # now the anchor is card 1
    p.click("#strip button"); clear(p); shift_click(p, 5); assert ticked(p) == titles(6), ticked(p)   # Select all safe and Clear also reset it
    assert not p.errors, p.errors

def t_mcux3_4_ac2(b):   # one tab stop over the card ticks; arrows move by one card and one row (columns read from the layout)
    for width, want in ((1280, None), (390, 2)):
        p = page(b, width, safe_titles(12), plex=False); n = cols(p); assert n == want or (want is None and n >= 3), (width, n)
        p.focus("#q")
        for _ in range(14):   # the search box, then the controls ahead of the grid (category chips, Select all safe), then the first tick
            p.keyboard.press("Tab")
            if in_grid(p): break
        assert in_grid(p) and on_card(p, "T01"), (width, focused(p))
        assert p.evaluate("[...document.querySelectorAll('#content button, #content input')].filter(e=>e.tabIndex>=0).length") == 1   # one tab stop
        p.keyboard.press("Tab"); assert not in_grid(p), focused(p)   # a second Tab leaves the grid
        p.keyboard.press("Shift+Tab"); assert on_card(p, "T01")
        p.keyboard.press("ArrowRight"); assert on_card(p, "T02"); p.keyboard.press("ArrowRight"); p.keyboard.press("ArrowLeft"); assert on_card(p, "T02")
        p.keyboard.press("ArrowDown"); assert on_card(p, "T%02d" % (2 + n)), (width, n, focused(p)); p.keyboard.press("ArrowUp"); assert on_card(p, "T02")
        p.keyboard.press("ArrowUp"); assert on_card(p, "T02")   # first row: stays
        p.keyboard.press("ArrowLeft"); p.keyboard.press("ArrowLeft"); assert on_card(p, "T01")   # no wrapping before the first card
        assert ticked(p) == [] and picked(p) == []   # moving focus never selects
        p.keyboard.press("ArrowRight"); p.keyboard.press("Tab"); p.keyboard.press("Shift+Tab"); assert on_card(p, "T02")   # the tab stop follows the focus
        for _ in range(10): p.keyboard.press("ArrowRight")
        assert on_card(p, "T12"); p.keyboard.press("ArrowRight"); assert on_card(p, "T12")   # last card: stays
        assert not p.errors, p.errors
    q = page(b, 390, safe_titles(10)); ctl(q, 7).focus(); q.keyboard.press("ArrowDown"); assert on_card(q, "T10"), focused(q)   # two columns: T08 down is T10

def t_mcux3_4_ac2_review_and_redraw(b):   # arrows reach a Review card (its pill); the focus survives the grid being redrawn (poster art arriving)
    p = page(b, 1280, safe_titles(3, [risky("T01x")]))   # T01 T01x(review) T02 T03
    ctl(p, 0).focus(); p.keyboard.press("ArrowRight"); assert focused(p) == "Review T01x" and p.evaluate("document.activeElement.className") == "reviewpill", focused(p)
    p.keyboard.press("ArrowRight"); assert on_card(p, "T02")
    p.evaluate("redrawNow()"); assert on_card(p, "T02"), focused(p)   # the grid was rebuilt: the focus is back on the same title
    p.keyboard.press("ArrowRight"); assert on_card(p, "T03")
    p.evaluate("document.activeElement.blur()"); p.wait_for_timeout(50); p.evaluate("redrawNow()"); assert not in_grid(p)   # focus that was elsewhere is not pulled into the grid

def t_mcux3_4_ac3(b):   # Space toggles; Shift+Arrow extends; Shift+Space applies the anchor state to anchor..focus
    p = page(b, 1280, safe_titles(8)); ctl(p, 1).focus()
    p.keyboard.press("Space"); assert ticked(p) == titles(2) and picked(p) == safe_paths(safe_titles(8), titles(2)), ticked(p)   # exactly one toggle per press
    p.keyboard.press("Space"); assert ticked(p) == [] and picked(p) == []
    ctl(p, 0).focus(); p.keyboard.press("Space"); assert ticked(p) == titles(1)
    p.keyboard.press("Shift+ArrowRight"); p.keyboard.press("Shift+ArrowRight")
    assert ticked(p) == titles(1, 2, 3) and on_card(p, "T03"), (ticked(p), focused(p))   # the next two are ticked
    p.keyboard.press("Space"); assert ticked(p) == titles(1, 2)   # Space on the focused card unticks it: the anchor is now off
    p.keyboard.press("Shift+ArrowLeft"); assert ticked(p) == titles(1) and on_card(p, "T02"), ticked(p)   # extends with the anchor state (off)
    clear(p); ctl(p, 0).focus(); p.keyboard.press("Space")   # a fresh anchor on card 1 (on)
    for _ in range(3): p.keyboard.press("ArrowRight")
    assert on_card(p, "T04") and ticked(p) == titles(1)   # plain arrows only move
    p.keyboard.press("Shift+Space"); assert ticked(p) == titles(1, 2, 3, 4), ticked(p)   # the whole span
    assert picked(p) == safe_paths(safe_titles(8), titles(1, 2, 3, 4))
    ctl(p, 5).focus(); p.keyboard.press("Shift+Space"); assert ticked(p) == titles(1, 2, 3, 4, 5, 6), ticked(p)   # anchor..focus again: the anchor is still card 1
    assert not p.errors, p.errors

def t_mcux3_4_ac3_rows_and_review(b):   # Shift+ArrowDown ticks every card it passes; a Review card gets no tick and Space on its pill does nothing
    p = page(b, 390, safe_titles(8, [risky("T02x")]))   # two columns: T01 T02 / T02x T03 / T04 T05 / T06 T07 / T08
    ctl(p, 0).focus(); p.keyboard.press("Space"); p.keyboard.press("Shift+ArrowDown")   # T01 to the Review card T02x: T02 is passed, T02x gets no tick
    assert focused(p) == "Review T02x" and ticked(p) == titles(1, 2), (focused(p), ticked(p))
    p.keyboard.press("Space"); assert not p.locator("#drawer.show").count() and ticked(p) == titles(1, 2)   # Space on the pill: nothing
    p.keyboard.press("Shift+ArrowDown"); assert on_card(p, "T04") and ticked(p) == titles(1, 2, 3, 4), (focused(p), ticked(p))
    p.keyboard.press("Space"); assert ticked(p) == titles(1, 2, 3)   # T04 off, anchor off
    p.keyboard.press("Shift+ArrowUp"); assert focused(p) == "Review T02x" and ticked(p) == titles(1, 2), (focused(p), ticked(p))   # off over T03; the Review card gets nothing
    assert not p.errors, p.errors

def t_mcux3_4_ac4(b):   # Ctrl+A in the grid = Select all safe; in a field the browser selects text
    lst = safe_titles(7, [risky("T02x"), tvf("T01", "S01/Cut.mkv", 3 * 10**7, "extra")]); p = page(b, 1280, lst)
    ctl(p, 0).focus(); p.keyboard.press("Control+a"); want = safe_paths(lst); got = picked(p)
    assert got == want and "Cut.mkv" not in str(got) and len(got) == 14, got
    assert p.locator("#bar button:text-is('All 7 selected')").count() == 1
    clear(p); p.click("#strip button"); assert picked(p) == got   # the same ids as Select all safe
    clear(p); p.evaluate("document.activeElement.blur()"); p.keyboard.press("Control+a"); assert picked(p) == got   # focus on the page body
    clear(p)
    p.fill("#q", "T0"); p.focus("#q"); p.keyboard.press("Control+a"); assert picked(p) == []   # the search box keeps its own select-text
    assert p.evaluate("(()=>{const q=document.getElementById('q');return q.selectionStart===0&&q.selectionEnd===q.value.length&&q.value.length>0})()")
    p.fill("#q", ""); ctl(p, 3).click(); p.keyboard.press("Control+a"); assert picked(p) == got   # one title ticked, then Ctrl+A adds the rest
    p.keyboard.press("Escape"); assert picked(p) == []
    p.keyboard.press("Control+a"); assert picked(p) == got and not p.errors, p.errors

def t_mcux3_4_ac5(b):   # Enter opens the drawer; Esc closes it first (selection kept), the next Esc clears; a modal closes alone
    p = page(b, 1280, safe_titles(5)); ctl(p, 1).focus(); p.keyboard.press("Space"); want = picked(p); assert want
    p.keyboard.press("Enter"); p.wait_for_selector("#drawer.show"); assert "T02" in p.inner_text("#drawer .hero h2") and picked(p) == want
    p.keyboard.press("Escape"); p.wait_for_timeout(100); assert not p.locator("#drawer.show").count() and picked(p) == want, picked(p)   # the drawer first
    assert on_card(p, "T02"), focused(p)   # the focus is back on the card that opened it
    p.keyboard.press("Escape"); assert picked(p) == [] and not p.locator("#bar").is_visible() and ticked(p) == []   # then the selection
    p.keyboard.press("Escape"); assert picked(p) == []   # nothing to clear: no error
    p.keyboard.press("Space"); p.keyboard.press("Enter"); p.wait_for_selector("#drawer.show")   # a modal over the drawer
    p.click("#drawer .foot button.primary"); p.wait_for_selector("#modal.show")
    p.keyboard.press("Escape"); assert not p.locator("#modal.show").count() and p.locator("#drawer.show").count() == 1 and picked(p) == want, picked(p)   # only the modal
    p.keyboard.press("Escape"); p.wait_for_timeout(100); assert not p.locator("#drawer.show").count() and picked(p) == want
    p.keyboard.press("Escape"); assert picked(p) == []
    ctl(p, 0).focus(); p.keyboard.press("Space"); p.click("#bar button.primary"); p.wait_for_selector("#modal.show")   # a modal from the bar: Esc closes only the modal
    p.keyboard.press("Escape"); assert not p.locator("#modal.show").count() and len(picked(p)) == 2, picked(p)
    assert not p.errors, p.errors

def overlap(a, b): return a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"]
def t_mcux3_4_ac6(b):   # the hint: after the first tick, once per browser, never over the bar's buttons at 390
    p = page(b, 1280, safe_titles(5)); assert tip(p).count() == 0
    ctl(p, 0).click(); p.wait_for_selector("#mc-hint"); p.wait_for_timeout(150); assert tip_text(p) == HINT, tip_text(p)
    assert tip(p).locator("kbd").count() == 2 and p.evaluate("localStorage.getItem('mc-hint')")
    r = tip(p).bounding_box(); bar = p.locator("#bar").bounding_box(); assert r["y"] + r["height"] <= bar["y"] + 1 and r["x"] >= 248, (r, bar)   # above the bar, beside the menu
    clear(p); p.wait_for_timeout(200); assert tip(p).count() == 0   # gone with the selection
    ctl(p, 1).click(); p.wait_for_timeout(300); assert tip(p).count() == 0   # once: not shown again in this browser
    p.reload(); p.wait_for_selector(".poster"); settle(p); ctl(p, 0).click(); p.wait_for_timeout(300); assert tip(p).count() == 0   # nor after a reload
    q = page(b, 390, safe_titles(6)); ctl(q, 0).click(); q.wait_for_selector("#mc-hint"); ctl(q, 1).click(); q.wait_for_timeout(300)
    assert q.locator("#mc-hint").count() == 1
    h = tip(q).bounding_box(); assert h["x"] >= 0 and h["x"] + h["width"] <= 390 and no_h_scroll(q), h
    btns = q.locator("#bar button").evaluate_all("els=>els.filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return {n:e.textContent.trim()||e.ariaLabel,x:r.x,y:r.y,width:r.width,height:r.height}})"); assert len(btns) >= 4, btns
    for x in btns: assert not overlap(h, x), (x, h)   # never covers a button of the bar
    assert not small_hits(q) and not short_controls(q), (small_hits(q), short_controls(q))
    assert not q.errors, q.errors

def jf(g, rel): return {**tvf(g, rel, 2 * 10**6, "junked"), "lib": "tv"}
def t_mcux3_4_junk(b):   # on Junk a range and Ctrl+A select every file of each title
    junk = [jf("J%d" % i, "S01/%s.nfo" % k) for i in range(1, 5) for k in ("a", "b")]
    p = open_page(b, 1280, junk=junk); goto(p, "Junk"); p.wait_for_selector(".poster"); settle(p)
    ctl(p, 0).click(); shift_click(p, 2); assert len(picked(p)) == 6 and ticked(p) == ["J1", "J2", "J3"], (ticked(p), picked(p))
    p.keyboard.press("Control+a"); assert len(picked(p)) == 8

def ids(n, *nums): return safe_paths(safe_titles(n), titles(*nums))
def t_mcux3_4_art_window(b):   # poster art has arrived for a title but the grid is not rebuilt yet (150 ms debounce): the card still shows the folder name and every key and shift-click must work
    p = page(b, 1280, safe_titles(6))
    p.evaluate("arts.set('tv|T02',{poster:null,title:'Moon Art'})")   # no redrawNow: the card still says T02
    assert cards(p).nth(1).locator(".ptitle").inner_text() == "T02"
    ctl(p, 1).focus(); p.keyboard.press("Space"); assert picked(p) == ids(6, 2), picked(p)
    shift_click(p, 4); assert picked(p) == ids(6, 2, 3, 4, 5), picked(p)   # a range, not a plain tick
    ctl(p, 1).focus(); p.keyboard.press("ArrowRight"); assert on_card(p, "T03"), focused(p)
    ctl(p, 1).focus(); p.keyboard.press("Enter"); p.wait_for_selector("#drawer.show"); assert "Moon Art" in p.inner_text("#drawer .hero h2")
    assert not p.errors, p.errors

def t_mcux3_4_same_titles(b):   # two different titles that show the same text (art titles): each card keeps its own files
    p = page(b, 1280, safe_titles(6))
    p.evaluate("arts.set('tv|T03',{poster:null,title:'Same Name'}); arts.set('tv|T04',{poster:null,title:'Same Name'})")   # before the redraw
    ctl(p, 3).focus(); p.keyboard.press("Space"); assert picked(p) == ids(6, 4), picked(p)
    shift_click(p, 5); assert picked(p) == ids(6, 4, 5, 6), picked(p)
    p.evaluate("redrawNow()"); assert [c.inner_text() for c in cards(p).locator(".ptitle").all()][2:4] == ["Same Name", "Same Name"]   # after the redraw
    shift_click(p, 2); assert picked(p) == ids(6, 3, 4, 5, 6), picked(p)
    ctl(p, 2).focus(); p.keyboard.press("ArrowRight"); p.keyboard.press("Space"); assert picked(p) == ids(6, 3, 5, 6), picked(p)   # T04 unticked, T03 untouched
    assert not p.errors, p.errors

def t_mcux3_4_anchor_reset(b):   # the anchor ends with the selection: a page change and a full reload of the data
    p = page(b, 1280, safe_titles(8)); ctl(p, 2).click(); assert ticked(p) == titles(3)
    goto(p, "Movies"); goto(p, "TV shows"); p.wait_for_selector(".poster"); settle(p)
    assert ticked(p) == []; shift_click(p, 7); assert ticked(p) == titles(8), ticked(p)   # a plain tick, not a range from T03
    ctl(p, 2).click(); clear(p); ctl(p, 2).click(); p.evaluate("load()"); settle(p); assert ticked(p) == []   # a full (not silent) load empties the selection
    shift_click(p, 7); assert ticked(p) == titles(8), ticked(p)
    assert not p.errors, p.errors
