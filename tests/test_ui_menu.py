"""Page tests: left menu and page header (Update Plex, Requests badge, rail, phone off-canvas menu, search bar). t_ac1 and t_ac2 moved from the 1.1.1
tests/test_ui.py (MCUX3-1); t_r3_menu replaced and t_mcux3_2_* added by MCUX3-2. Run them with python tests/test_ui.py."""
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

# The real kNAS palettes (from the approved wireframes v2, same values as kn/tokens.css), laid over the fake's flat tokens so contrast is measured on what ships.
LIGHT = "--canvas:rgb(244 244 245);--surface:rgb(255 255 255);--sunken:rgb(236 236 238);--line:rgb(228 228 231);--ink:rgb(24 24 27);--muted:rgb(100 100 109);--subtle:rgb(139 139 148);--accent:rgb(15 118 110);--accent-hover:rgb(17 94 89);--accent-soft:rgb(232 244 242);--on-accent:rgb(255 255 255);--positive:rgb(15 122 82);--negative:rgb(184 64 76);--warning:rgb(138 93 16)"
DARK = "--canvas:rgb(17 17 19);--surface:rgb(26 26 29);--sunken:rgb(36 36 41);--line:rgb(46 46 51);--ink:rgb(237 237 240);--muted:rgb(152 152 161);--subtle:rgb(118 118 128);--accent:rgb(72 184 168);--accent-hover:rgb(104 202 188);--accent-soft:rgb(24 46 44);--on-accent:rgb(12 20 19);--positive:rgb(63 191 140);--negative:rgb(229 115 127);--warning:rgb(217 164 65)"
def theme(page, name):
    page.add_style_tag(content=":root{%s}html[data-theme=dark]{%s}" % (LIGHT, DARK)); page.evaluate("n=>document.documentElement.setAttribute('data-theme',n)", name)
CONTRAST = """()=>{
 const rgba=c=>{const m=c.match(/[\\d.]+/g).map(Number); if(c.startsWith('color(')) return [m[0]*255,m[1]*255,m[2]*255,m.length>3?m[3]:1]; return [m[0],m[1],m[2],m.length>3?m[3]:1]};
 const lin=v=>{v/=255; return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)}, lum=c=>.2126*lin(c[0])+.7152*lin(c[1])+.0722*lin(c[2]);
 const bg=e=>{let layers=[]; for(let n=e;n;n=n.parentElement){const c=rgba(getComputedStyle(n).backgroundColor); if(c[3]>0)layers.push(c); if(c[3]>=.99)break}
   let out=rgba(getComputedStyle(document.body).backgroundColor); if(out[3]<.99)out=[255,255,255,1];
   layers.reverse().forEach(c=>{out=[0,1,2].map(i=>c[i]*c[3]+out[i]*(1-c[3])).concat([1])}); return out};
 const res=[]; document.querySelectorAll('#nav *').forEach(e=>{
   const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()); if(!own||!e.getClientRects().length||getComputedStyle(e).visibility==='hidden')return;
   const f=rgba(getComputedStyle(e).color), b=bg(e), L1=lum(f),L2=lum(b); res.push([e.textContent.trim().slice(0,24), +((Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05)).toFixed(2)])});
 return res}"""
def contrast_fails(page):
    res = page.evaluate(CONTRAST); assert len(res) >= 8, ("too few menu texts measured", res)
    return [r for r in res if r[1] < 4.5]
FILM = {"path": "media/movies/Film (2020)/RARBG.txt", "group": "Film", "year": "", "folder": "", "name": "RARBG.txt", "size": 10, "cat": "junk"}
JUNKED = {"path": "media/tv/Show A/S01/old.nfo", "group": "Show A", "year": "", "folder": "S01", "name": "S01/old.nfo", "size": 10, "cat": "junk"}
FIX = dict(movies=[FILM], junk=[JUNKED])
def nav_counts(page): return page.eval_on_selector_all("#nav .nav", "els=>Object.fromEntries(els.map(e=>[e.querySelector('span').textContent,(e.querySelector('small')||{}).textContent||null]))")
def box(page, sel): return page.locator(sel).bounding_box()
def menu_w(page): return page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--menu-w').trim()")

def t_r3_menu(b):   # replaces the 1.1.1 horizontal menu strip: on a phone the menu is an off-canvas panel behind #menubtn, no strip, no fade
    p = open_page(b, 390); assert not p.evaluate("document.getElementById('nav').classList.contains('more')"), "the strip fade is gone"
    bx = box(p, "#nav"); assert bx["x"] + bx["width"] <= 1, bx; assert p.locator("#menubtn").is_visible()
    p = open_page(b, 390, hash="#settings"); p.wait_for_timeout(300); p.click("#menubtn"); on = p.locator("#nav .nav.on"); assert on.inner_text().startswith("Settings") and on.is_visible()
    q = open_page(b, 1280); assert not q.locator("#menubtn").is_visible() and box(q, "#nav")["x"] == 0

def t_mcux3_2_ac1(b):   # the menu items, counts, Requests badge, disk meter and version at the foot
    p = open_page(b, 1280, **FIX); assert nav_labels(p) == LABELS, nav_labels(p)
    assert nav_counts(p) == {"TV shows": "3", "Movies": "1", "Junk": "1", "Organise": None, "Languages": None, "Downloads": None, "Remove": None, "Requests": "2", "Settings": None}, nav_counts(p)
    assert p.locator("#nav .nav svg").count() == 9 and p.locator("#nav .nav svg:not(:has(*))").count() == 0, "every item has a drawn icon"
    assert p.locator("#nav small.badge").inner_text() == "2" and p.locator("#nav .nav:has-text('Requests') small.badge").count() == 1
    assert p.locator("#nav small:not(.badge)").count() == 3, "counts only on TV shows, Movies, Junk"
    foot = p.locator("#nav .mfoot"); assert foot.is_visible() and foot.locator(".meter i").count() == 1
    assert p.evaluate("document.querySelector('#nav .meter i').style.width") == "50%", "10^12 of 2x10^12 bytes"
    assert "50 % used" in foot.inner_text() and "1.0 TB free" in foot.inner_text(), foot.inner_text()
    assert "Media Cleaner" in foot.inner_text() and "Version 1.1.0" in foot.inner_text(), foot.inner_text()
    p = open_page(b, 1280, failedCount=0); assert p.locator("#nav small.badge").count() == 0, "no badge at zero"
    for state in ({"version": None}, {"version": {}}, {"version": {"number": ""}}):
        p = open_page(b, 1280, **state); t = p.inner_text("#nav .mfoot"); assert "Version unknown" in t and "undefined" not in t and "null" not in t, (state, t)
        assert "undefined" not in p.inner_text("#nav") and not p.errors, p.errors
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Movies')"); assert p.locator("#nav .nav.on").inner_text().startswith("Movies") and p.get_attribute("#nav .nav.on", "aria-current") == "page"

def t_mcux3_2_ac2(b):   # the 72 px rail: remembered, labelled for assistive tech, --menu-w follows
    p = open_page(b, 1280); assert abs(box(p, "#nav")["width"] - 248) <= 1 and menu_w(p) == "248px", (box(p, "#nav"), menu_w(p))
    btn = p.get_by_role("button", name="Collapse menu"); assert btn.is_visible() and btn.get_attribute("title") == "Collapse menu"; btn.click();   # MCUX121: no aria-pressed any more, the name says what a click does
    p.wait_for_timeout(250)
    assert abs(box(p, "#nav")["width"] - 72) <= 1 and menu_w(p) == "72px", (box(p, "#nav"), menu_w(p))
    assert p.evaluate("localStorage.getItem('mc-menu')") == "rail" and p.get_by_role("button", name="Expand menu").get_attribute("title") == "Expand menu"   # MCUX121: the name follows the state
    assert p.evaluate("[...document.querySelectorAll('#nav .nav')].every(e=>e.querySelector('span').getClientRects().length===0)"), "labels hidden in the rail"
    got = p.eval_on_selector_all("#nav .nav", "els=>els.map(e=>[e.getAttribute('aria-label')||'',e.title])"); assert len(got) == 9 and all(a and t for a, t in got), got
    assert [a.split(",")[0] for a, t in got] == LABELS and [t for a, t in got] == LABELS, got
    assert p.locator("#nav small.badge").is_visible() and p.locator("#nav small:not(.badge)").first.is_visible() is False, "counts fold away, the badge stays"
    m = box(p, "main"); assert m["x"] <= 73 and m["width"] >= 1280 - 73 - 1, m   # the page grows into the room
    p.reload(); p.wait_for_selector(".poster"); assert abs(box(p, "#nav")["width"] - 72) <= 1 and menu_w(p) == "72px", "the rail survives a reload"
    p.get_by_role("button", name="Expand menu").click(); p.wait_for_timeout(250); assert abs(box(p, "#nav")["width"] - 248) <= 1 and menu_w(p) == "248px"   # MCUX121: in the rail it is Expand menu
    assert p.evaluate("localStorage.getItem('mc-menu')") != "rail"; p.reload(); p.wait_for_selector(".poster"); assert abs(box(p, "#nav")["width"] - 248) <= 1
    p.get_by_role("button", name="Collapse menu").click(); p.keyboard.press("Tab"); p.click("#nav .nav:has-text('Junk')"); assert abs(box(p, "#nav")["width"] - 72) <= 1, "choosing a page keeps the rail"
    q = open_page(b, 390); assert not q.get_by_role("button", name="Collapse menu").is_visible() and menu_w(q) == "0px", (menu_w(q))
    assert not p.errors, p.errors

def t_mcux3_2_ac3(b):   # phone: off-canvas panel behind #menubtn, scrim, 44 px items, Esc / scrim / choice close it and focus returns
    p = open_page(b, 390, **FIX); assert no_h_scroll(p); bx = box(p, "#nav"); assert bx["x"] + bx["width"] <= 1, ("menu is off screen", bx)
    mb = p.locator("#menubtn"); assert mb.is_visible(); m = mb.bounding_box(); assert m["width"] >= 43.5 and m["height"] >= 43.5 and m["x"] < 60 and m["y"] < 200, m
    assert not p.locator("#navscrim").is_visible()
    def opened():
        mb.click(); p.wait_for_selector("#nav", state="visible"); p.wait_for_timeout(300); assert p.locator("#navscrim").is_visible() and mb.get_attribute("aria-expanded") == "true"
        bb = box(p, "#nav"); assert bb["x"] >= -1 and bb["x"] + bb["width"] < 390, bb
        hs = p.eval_on_selector_all("#nav .nav", "els=>els.map(e=>e.getBoundingClientRect().height)"); assert len(hs) == 9 and min(hs) >= 43.5, hs
        assert p.evaluate("document.getElementById('nav').contains(document.activeElement)"), "focus moves into the panel"; assert no_h_scroll(p)
    def closed(why):
        p.wait_for_timeout(300); bb = box(p, "#nav"); assert bb["x"] + bb["width"] <= 1 and not p.locator("#navscrim").is_visible(), (why, bb)
        assert p.evaluate("document.activeElement.id") == "menubtn", (why, p.evaluate("document.activeElement.outerHTML.slice(0,80)")); assert mb.get_attribute("aria-expanded") == "false"
    opened(); p.keyboard.press("Escape"); closed("esc")
    opened(); p.mouse.click(370, 400); closed("scrim")
    opened(); p.click("#menuclose"); closed("close button")
    opened(); p.click("#nav .nav:has-text('Settings')"); p.wait_for_selector(".tabs"); closed("choice")
    assert p.evaluate("document.querySelector('#nav .nav.on span').textContent") == "Settings"
    opened(); p.click("#nav .nav:has-text('Movies')"); p.wait_for_selector(".poster"); closed("choice 2"); assert p.inner_text("#title") == "Movies"
    opened(); act = lambda: p.evaluate("document.activeElement.id||document.activeElement.dataset.k||document.activeElement.tagName")
    p.focus("#nav .nav:has-text('Settings')"); p.keyboard.press("Tab"); assert act() == "menuclose", ("Tab from the last item wraps to the first", act())
    p.keyboard.press("Shift+Tab"); assert act() == "settings", ("Shift+Tab from the first item wraps to the last", act())
    for i in range(12): p.keyboard.press("Tab")
    assert p.evaluate("document.getElementById('nav').contains(document.activeElement)"), "Tab never leaves the panel"
    for i in range(12): p.keyboard.press("Shift+Tab")
    assert p.evaluate("document.getElementById('nav').contains(document.activeElement)"), "Shift+Tab never leaves the panel"
    assert p.evaluate("document.querySelector('main').inert===true && document.querySelector('main').getAttribute('aria-hidden')==='true'"), "the page behind the panel is inert"
    assert p.evaluate("getComputedStyle(document.body).overflow")=="hidden", "no scrolling behind the scrim"; p.keyboard.press("Escape"); closed("esc again")
    assert p.evaluate("document.querySelector('main').inert===false && !document.querySelector('main').hasAttribute('aria-hidden') && getComputedStyle(document.body).overflow!=='hidden'"), "page live again"
    q = open_page(b, 1280); assert not q.locator("#menubtn").is_visible() and not q.locator("#navscrim").is_visible()
    r = open_page(b, 390); r.click("#menubtn"); r.wait_for_timeout(300); r.set_viewport_size({"width": 1280, "height": 900}); r.wait_for_timeout(300)
    assert not r.locator("#navscrim").is_visible() and abs(box(r, "#nav")["width"] - 248) <= 1 and menu_w(r) == "248px", "growing the window closes the panel"
    assert not p.errors and not r.errors, (p.errors, r.errors)

def t_mcux3_2_ac4(b):   # the search bar: above the title, full width of main on TV shows, Movies, Junk; absent elsewhere; typing filters
    for w in (1280, 390):
        p = open_page(b, w, **FIX)
        for name in ("TV shows", "Movies", "Junk"):
            goto(p, name); p.wait_for_timeout(150); s = p.locator(".search"); assert s.is_visible(), (w, name); sb, tb = s.bounding_box(), box(p, "#title")
            assert sb["y"] + sb["height"] <= tb["y"] + 1, (w, name, "the search is above the title", sb, tb)
            mi = p.evaluate("(()=>{const m=document.querySelector('main'),c=getComputedStyle(m),r=m.getBoundingClientRect();return [r.left+parseFloat(c.paddingLeft),r.right-parseFloat(c.paddingRight)]})()")
            assert abs(sb["x"] + sb["width"] - mi[1]) <= 1, (w, name, "reaches the right edge of main", sb, mi)
            if w == 1280: assert abs(sb["x"] - mi[0]) <= 1, (name, "full width of main", sb, mi)
            else: assert sb["x"] >= mi[0] - 1 and sb["x"] <= mi[0] + 60 and sb["height"] >= 43.5, (name, "beside the menu button, 44 px", sb, mi)
        for name in ("Organise", "Requests", "Settings"):
            goto(p, name); p.wait_for_timeout(150); assert not p.locator(".search").is_visible() and not p.locator("#q").is_visible(), (w, name)
    p = open_page(b, 1280, **FIX); assert p.locator(".poster").count() == 2
    p.fill("#q", "show b"); assert p.locator(".poster").count() == 1 and "Show B" in p.inner_text("#content"); p.fill("#q", "zzz"); assert "No matches" in p.inner_text("#content"); p.fill("#q", ""); assert p.locator(".poster").count() == 2
    p = open_page(b, 390, **FIX); p.fill("#q", "show a"); assert p.locator(".poster").count() == 1 and no_h_scroll(p)

def t_mcux3_2_ac5(b):   # Update Plex stays in the title row, right of the title, only on the four pages you open (t_ac1 keeps the full check)
    for w in (1280, 390):
        p = open_page(b, w, **FIX)
        for name, want in (("TV shows", 1), ("Movies", 1), ("Junk", 1), ("Organise", 1), ("Requests", 0), ("Settings", 0)):
            goto(p, name); p.wait_for_timeout(150); btn = p.locator("#hact button:text-is('Update Plex')"); assert btn.count() == want, (w, name)
            if want:
                assert p.evaluate("document.getElementById('hact').closest('.trow').contains(document.getElementById('title'))"), "same row as the title"
                tb, hb = box(p, "#title"), btn.bounding_box(); assert hb["x"] >= tb["x"] + tb["width"] - 1 and abs(hb["y"] + hb["height"] / 2 - (tb["y"] + tb["height"] / 2)) < 30, (w, name, tb, hb)
        assert no_h_scroll(p)

def t_mcux3_2_ac6(b):   # WCAG AA 4.5:1 for every menu text, light and dark, expanded, rail and phone panel, plus the hover and selected states
    for name in ("light", "dark"):
        p = open_page(b, 1280, **FIX); theme(p, name); p.wait_for_timeout(100)
        bad = contrast_fails(p); assert not bad, (name, "expanded", bad)
        p.hover("#nav .nav:has-text('Junk')"); bad = contrast_fails(p); assert not bad, (name, "hover", bad); p.mouse.move(700, 500)
        p.get_by_role("button", name="Collapse menu").click(); p.wait_for_timeout(250); res = p.evaluate(CONTRAST); assert not [r for r in res if r[1] < 4.5], (name, "rail", res)
        q = open_page(b, 390, **FIX); theme(q, name); q.click("#menubtn"); q.wait_for_timeout(300); bad = contrast_fails(q); assert not bad, (name, "phone", bad)
        assert not p.errors and not q.errors

def t_mcux3_2_ac7(b):   # robustness: storage blocked, reduced motion, the bar height is one variable
    ctx = b.new_context(viewport={"width": 1280, "height": 900}); ctx.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
    S.clear(); S.update(fresh()); p = ctx.new_page(); errs = []; p.on("pageerror", lambda e: errs.append(str(e))); p.goto(BASE); p.wait_for_selector(".poster")
    assert abs(box(p, "#nav")["width"] - 248) <= 1; p.get_by_role("button", name="Collapse menu").click(); assert abs(box(p, "#nav")["width"] - 72) <= 1 and menu_w(p) == "72px", "the rail works without storage"
    p.get_by_role("button", name="Expand menu").click(); assert abs(box(p, "#nav")["width"] - 248) <= 1 and not errs, errs   # MCUX121: Expand menu in the rail
    ctx.close()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce"); S.clear(); S.update(fresh()); p = ctx.new_page(); p.goto(BASE); p.wait_for_selector(".poster")
    d = p.evaluate("[getComputedStyle(document.getElementById('nav')).transitionDuration,getComputedStyle(document.getElementById('navscrim')).transitionDuration]"); assert d == ["0s", "0s"], d
    p.click("#menubtn"); assert abs(box(p, "#nav")["x"]) <= 1, "opens at once"; ctx.close()
    p = open_page(b, 390); p.evaluate("document.documentElement.style.setProperty('--kbar-h','80px')"); p.click("#menubtn"); p.wait_for_timeout(300)
    assert abs(box(p, "#nav")["y"] - 80) <= 1 and abs(box(p, "#navscrim")["y"] - 80) <= 1, (box(p, "#nav"), box(p, "#navscrim"))
