"""Page tests: library pages (TV shows, Movies, Junk): cards, drawer, bar, phone layout across pages, no key on any page. Moved from the 1.1.1 tests/test_ui.py (MCUX3-1); run them with python tests/test_ui.py."""
from uifake import *

def t_ac7(b):
    p = open_page(b, 390); views = [("shows", lambda: None), ("requests", lambda: goto(p, "Requests"))]
    for name, go in views:
        go(); p.wait_for_timeout(150); assert no_h_scroll(p), name + " scrolls sideways"; assert not short_controls(p), (name, short_controls(p))
    goto(p, "Settings")
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); p.wait_for_timeout(150)
        assert no_h_scroll(p), tab + " scrolls sideways"; assert not short_controls(p), (tab, short_controls(p))
    ov = p.evaluate("(()=>{const t=document.querySelector('.tabs');return [getComputedStyle(t).overflowX,t.scrollWidth>t.clientWidth]})()"); assert ov == ["auto", True], ov
    assert not small_hits(p), small_hits(p)   # settings toggles
    p = open_page(b, 390); assert not small_hits(p), ("cards", small_hits(p)); p.click(".poster .open >> nth=0"); p.wait_for_selector("#drawer.show"); assert not small_hits(p), ("drawer", small_hits(p)); p.click("#drawer button:text-is('Close')")
    p = open_page(b, 390, split=True); goto(p, "Organise"); p.wait_for_selector("#content .panel .opt"); assert not small_hits(p), ("organise", small_hits(p))
    q = open_page(b, 1280); goto(q, "Settings"); q.click(TABBAR + ":text-is('Connections')"); assert no_h_scroll(q)
    assert q.evaluate("(()=>{const r=document.querySelector('.panel').getBoundingClientRect();return r.width<=760.5})()")
def t_ac8(b):
    p = open_page(b, 1280); goto(p, "Settings"); p.click(TABBAR + ":text-is('Connections')")
    for l in ("Seerr API key", "Plex token"): assert p.input_value("input[aria-label='%s']" % l) == "" and p.get_attribute("input[aria-label='%s']" % l, "type") == "password"
    assert "saved (type to replace)" in p.get_attribute("input[aria-label='Seerr API key']", "placeholder")
    def leaks(): return p.evaluate("(k)=>document.body.innerText.includes(k)||document.documentElement.outerHTML.includes(k)||[...document.querySelectorAll('input,textarea,select')].some(e=>(e.value||'').includes(k)||(e.placeholder||'').includes(k))", FAKE_KEY)
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); assert not leaks(), "a key-shaped value from /api/all is rendered on " + tab
    goto(p, "Requests"); p.wait_for_selector(".rrow"); assert not leaks(), "key rendered on Requests"
    # the library pages still work: pick, clean dialog, back
    goto(p, "TV shows"); p.wait_for_selector(".poster"); assert p.locator(".poster").count() == 2 and not p.locator("#bar").is_visible() and p.evaluate("picked.size") == 0   # MCUX3-3: nothing is ticked on open
    p.click("#strip button:text-is('Select all safe (2)')"); assert "3 files" in p.inner_text("#bar"); p.click("#bar button[aria-label='Clear selection']"); assert not p.locator("#bar").is_visible()
    p.click("#strip button:text-is('Select all safe (2)')"); p.click("#bar button.primary"); p.wait_for_selector("#modal.show")
    assert "Move 3 files to Junk?" in p.inner_text("#modal"); p.click("#modal button:text-is('Cancel')")
    p.click(".poster .open >> nth=0"); p.wait_for_selector("#drawer.show"); p.click("#drawer button:text-is('Close')")
    goto(p, "Junk"); assert "Junk is empty" in p.inner_text("#content")
    goto(p, "Movies"); assert "This library is clean" in p.inner_text("#content")
    goto(p, "Organise"); p.wait_for_selector("#content .panel, #content .empty")
    assert not p.errors, p.errors
