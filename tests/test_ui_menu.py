"""Page tests: left menu and page header (Update Plex, Requests badge, phone menu). Moved from the 1.1.1 tests/test_ui.py (MCUX3-1); run them with python tests/test_ui.py."""
from uifake import *

def t_ac1(b):
    for w in (1280, 390):
        p = open_page(b, w)
        assert nav_labels(p) == LABELS, nav_labels(p)
        assert not p.locator("#nav :text('Update Plex')").count(), "Update Plex must not be a menu item"
        btn = p.locator("#hact button:text-is('Update Plex')"); assert btn.count() == 1 and btn.is_visible()
        tb, hb = p.locator("#title").bounding_box(), btn.bounding_box(); assert abs((hb["y"] + hb["height"] / 2) - (tb["y"] + tb["height"] / 2)) < 30, "button is not next to the title"
        btn.click(); assert "Plex is rescanning" in toast(p); assert posted("/api/plex-scan") == [{}]
        PX = "#hact button:text-is('Update Plex')"
        for name, want in (("TV shows", 1), ("Movies", 1), ("Junk", 1), ("Organise", 1), ("Requests", 0), ("Settings", 0)):   # only on the four pages you open, not on Requests or Settings
            goto(p, name); p.wait_for_timeout(200); assert p.locator(PX).count() == want, (name, want)
        for tab in TABS: p.click(TABBAR + ":text-is('%s')" % tab); assert p.locator(PX).count() == 0, "no Update Plex on Settings > " + tab
        p3 = open_page(b, w, readOnly=True)
        for name in ("TV shows", "Movies", "Junk", "Organise"): goto(p3, name); p3.wait_for_timeout(200); assert p3.locator(PX).is_disabled(), "disabled in preview on " + name
        p2 = open_page(b, w, plex=False); assert p2.locator("#hact button:text-is('Update Plex')").count() == 0, "no Plex, no button"
def t_ac2(b):
    p = open_page(b, 1280); badge = p.locator("#nav .nav:has-text('Requests') small.badge"); assert badge.inner_text() == "2"
    p = open_page(b, 1280, failedCount=0); assert "Requests" in nav_labels(p) and p.locator("#nav small.badge").count() == 0, "no badge at zero"
    p = open_page(b, 1280, failedCount=None); assert p.locator("#nav small.badge").count() == 0, "no badge when unknown (null)"
    p = open_page(b, 1280, seerr=False); assert nav_labels(p) == [l for l in LABELS if l != "Requests"], nav_labels(p)
def t_r3_menu(b):
    p = open_page(b, 390); fade = p.evaluate("(()=>{const a=document.getElementById('nav');return [a.classList.contains('more'),getComputedStyle(a,'::after').content,a.scrollWidth>a.clientWidth]})()"); assert fade[0] and fade[1] != "none" and fade[2], fade
    p = open_page(b, 390, hash="#settings"); p.wait_for_timeout(300)
    vis = p.evaluate("(()=>{const a=document.getElementById('nav').getBoundingClientRect(),n=document.querySelector('#nav .nav.on').getBoundingClientRect();return [n.left>=a.left-1,n.right<=a.right+1,document.querySelector('#nav .nav.on span').textContent]})()"); assert vis == [True, True, "Settings"], vis
    p.evaluate("document.getElementById('nav').scrollLeft=9999"); p.wait_for_timeout(100); assert not p.evaluate("document.getElementById('nav').classList.contains('more')"), "no fade once scrolled to the end"
    q = open_page(b, 1280); assert not q.evaluate("document.getElementById('nav').classList.contains('more')")
