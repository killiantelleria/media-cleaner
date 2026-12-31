"""Patch 1.2.1, MC-UX-3.1 (owner: "should collapse menu move to somewhere else it looks like an additional menu"): the collapse control is no longer a
page-looking row under Settings. It is a small icon-only button in the menu header, right of the "Media Cleaner" title, named Collapse menu while the menu is
open and Expand menu in the 72 px rail. Run with python tests/test_ui.py (the runner picks up the t_mcux121 prefix)."""
from uifake import *
from test_ui_menu import theme, contrast_fails, FIX, box, menu_w

BTN = "#nav .sidehead [data-k=collapse]"
def visible_buttons(page): return page.evaluate("[...document.querySelectorAll('#nav button')].filter(b=>b.getClientRects().length).map(b=>b.dataset.k)")
def active(page): return page.evaluate("document.activeElement.id||document.activeElement.dataset.k||document.activeElement.tagName")
def width(page): return box(page, "#nav")["width"]

def t_mcux121_placement(b):   # not a page row: it lives in the header, icon-only, 44 px hit area, tooltip, first in the Tab order
    p = open_page(b, 1280, **FIX); btn = p.locator(BTN)
    assert btn.count() == 1 and btn.is_visible(), "the collapse button is in the menu header"
    assert p.locator("#nav .ncol").count() == 0, "the full-width row is gone"
    assert p.locator("#nav .mitems [data-k=collapse]").count() == 0 and p.locator("#nav .mitems :text('Collapse menu')").count() == 0, "not inside the pages list"
    assert not p.evaluate("[...document.querySelectorAll('#nav .mitems *')].some(e=>(e.textContent||'').includes('Collapse menu')||(e.getAttribute('aria-label')||'').includes('Collapse menu')||(e.title||'').includes('Collapse menu'))"), "no page row carries the name"
    assert "Collapse menu" not in p.inner_text("#nav"), "no visible text anywhere in the menu says Collapse menu: the control is icon-only"
    assert btn.inner_text().strip() == "" and btn.locator("svg").count() == 1 and btn.locator("span").count() == 0, "icon only"
    assert btn.get_attribute("aria-label") == "Collapse menu" and btn.get_attribute("title") == "Collapse menu" and btn.get_attribute("aria-pressed") is None, "the name says what a click does; no aria-pressed next to a changing name"
    assert p.get_by_role("button", name="Collapse menu").count() == 1
    x, nb, first = btn.bounding_box(), box(p, "#nav"), box(p, "#nav .nav:first-child")
    assert x["width"] >= 43.5 and x["height"] >= 43.5, ("44 px hit area", x)
    assert x["y"] + x["height"] <= first["y"] and x["y"] <= nb["y"] + 20, ("above the first page, at the top of the menu", x, first)
    assert nb["x"] + nb["width"] - (x["x"] + x["width"]) <= 12, ("at the right end of the header", x, nb)
    vis = p.evaluate("(()=>{const s=getComputedStyle(document.querySelector('#nav .sidehead [data-k=collapse]'),'::before');return [s.width,s.height]})()"); assert vis == ["36px", "36px"], ("36 px visual", vis)
    t = p.locator("#nav .sidehead span"); assert t.is_visible() and t.inner_text() == "Media Cleaner", "the title sits in the same header row"
    tb = t.bounding_box(); assert tb["x"] + tb["width"] <= x["x"] + 1 and abs((tb["y"] + tb["height"] / 2) - (x["y"] + x["height"] / 2)) <= 3, ("title left, button right, one row", tb, x)
    assert not p.locator("#menuclose").is_visible(), "Close menu is a phone control"
    assert visible_buttons(p) == ["collapse", "tv", "movies", "junk", "organise", "languages", "downloads", "remove", "requests", "settings"], visible_buttons(p)   # Tab order: header button first, then the pages
    assert nav_labels(p) == LABELS and not p.errors, (nav_labels(p), p.errors)
    assert "50 % used" in p.inner_text("#nav .mfoot") and p.locator("#nav small.badge").inner_text() == "2", "rows, badge, disk meter and version are as before"

def t_mcux121_rail(b):   # toggling: Expand menu, 72 px rail, the button still at the top, centred, visible and reachable; persists; toggles back
    p = open_page(b, 1280, **FIX); p.locator(BTN).click(); p.wait_for_timeout(250)
    btn = p.get_by_role("button", name="Expand menu"); assert btn.count() == 1 and btn.is_visible() and p.get_by_role("button", name="Collapse menu").count() == 0
    assert btn.get_attribute("title") == "Expand menu" and btn.get_attribute("aria-pressed") is None and btn.inner_text().strip() == "" and p.evaluate("localStorage.getItem('mc-menu')") == "rail"
    assert abs(width(p) - 72) <= 1 and menu_w(p) == "72px", (width(p), menu_w(p))
    x, nb, first = btn.bounding_box(), box(p, "#nav"), box(p, "#nav .nav:first-child")
    assert x["width"] >= 43.5 and x["height"] >= 43.5 and x["y"] + x["height"] <= first["y"] and x["y"] <= nb["y"] + 52, ("top of the rail, under the logo", x, first)
    assert abs((x["x"] + x["width"] / 2) - (nb["x"] + nb["width"] / 2)) <= 2, ("centred in the rail", x, nb)
    assert not p.locator("#nav .sidehead span").is_visible(), "no title in the rail"
    assert p.evaluate("(()=>{const m=getComputedStyle(document.querySelector('#nav .sidehead [data-k=collapse] svg')).transform;return m!=='none'&&parseFloat(m.match(/matrix\\(([^,]+)/)[1])<0})()"), "icon mirrored in the rail"
    assert visible_buttons(p)[0] == "collapse", visible_buttons(p)
    btn.focus(); p.keyboard.press("Tab"); assert active(p) == "tv", ("reachable in the Tab order, then the pages", active(p)); p.keyboard.press("Shift+Tab"); assert active(p) == "collapse"
    assert p.evaluate("localStorage.getItem('mc-menu')") == "rail"
    p.reload(); p.wait_for_selector(".poster"); assert abs(width(p) - 72) <= 1 and menu_w(p) == "72px", "the rail survives a reload"
    btn = p.get_by_role("button", name="Expand menu"); assert btn.is_visible() and btn.get_attribute("aria-pressed") is None and btn.get_attribute("title") == "Expand menu"
    btn.click(); p.wait_for_timeout(250); btn = p.get_by_role("button", name="Collapse menu"); assert btn.is_visible() and btn.get_attribute("aria-pressed") is None and btn.get_attribute("title") == "Collapse menu"
    assert abs(width(p) - 248) <= 1 and p.evaluate("localStorage.getItem('mc-menu')") != "rail" and p.locator("#nav .sidehead span").is_visible()
    assert p.evaluate("getComputedStyle(document.querySelector('#nav .sidehead [data-k=collapse] svg')).transform") == "none", "icon not mirrored when open"
    p.reload(); p.wait_for_selector(".poster"); assert abs(width(p) - 248) <= 1 and not p.errors, p.errors

def t_mcux121_keyboard(b):   # Enter and Space toggle, focus stays on the button (also across a re-render of the menu)
    p = open_page(b, 1280, **FIX); p.focus(BTN); assert active(p) == "collapse"
    p.keyboard.press("Enter"); p.wait_for_timeout(250); assert abs(width(p) - 72) <= 1 and active(p) == "collapse" and p.locator(BTN).get_attribute("aria-label") == "Expand menu"
    p.keyboard.press("Space"); p.wait_for_timeout(250); assert abs(width(p) - 248) <= 1 and active(p) == "collapse" and p.locator(BTN).get_attribute("aria-label") == "Collapse menu"
    p.keyboard.press("Enter"); p.wait_for_timeout(250); p.evaluate("renderNav()"); assert active(p) == "collapse" and p.locator(BTN).get_attribute("aria-label") == "Expand menu" and p.locator(BTN).get_attribute("aria-pressed") is None and p.evaluate("localStorage.getItem('mc-menu')") == "rail", "a re-render keeps focus and the state"
    p.keyboard.press("Space"); p.wait_for_timeout(250); p.evaluate("renderNav()"); assert active(p) == "collapse" and abs(width(p) - 248) <= 1 and p.locator(BTN).get_attribute("title") == "Collapse menu"
    assert not p.errors, p.errors

def t_mcux121_phone(b):   # phone: the collapse button is hidden (the Close button stays), and the focus trap ignores it
    p = open_page(b, 390, **FIX); p.click("#menubtn"); p.wait_for_timeout(300)
    assert not p.locator(BTN).is_visible() and p.get_by_role("button", name="Collapse menu").count() == 0, "no collapse button on a phone"
    assert p.locator("#menuclose").is_visible() and p.locator("#nav .sidehead span").is_visible() and p.locator("#nav .sidehead span").inner_text() == "Media Cleaner"
    assert visible_buttons(p) == ["close", "tv", "movies", "junk", "organise", "languages", "downloads", "remove", "requests", "settings"], visible_buttons(p)
    p.focus("#nav .nav:has-text('Settings')"); p.keyboard.press("Tab"); assert active(p) == "menuclose", ("wraps to Close menu, not to the hidden collapse button", active(p))
    p.keyboard.press("Shift+Tab"); assert active(p) == "settings"
    for i in range(14): p.keyboard.press("Tab"); assert p.evaluate("document.getElementById('nav').contains(document.activeElement)") and active(p) != "collapse"
    for i in range(14): p.keyboard.press("Shift+Tab"); assert active(p) != "collapse"
    p.keyboard.press("Escape"); p.wait_for_timeout(300); assert active(p) == "menubtn"
    q = open_page(b, 390); assert q.evaluate("localStorage.getItem('mc-menu')") is None
    r = open_page(b, 1280); r.locator(BTN).click(); r.set_viewport_size({"width": 390, "height": 844}); r.wait_for_timeout(300); r.click("#menubtn"); r.wait_for_timeout(300)
    assert not r.locator(BTN).is_visible() and r.locator("#menuclose").is_visible() and menu_w(r) == "0px", "a saved rail never shows the collapse button on a phone"
    assert not p.errors and not r.errors, (p.errors, r.errors)

BTNCONTRAST = """sel=>{
 const rgba=c=>{const m=c.match(/[\\d.]+/g).map(Number); return [m[0],m[1],m[2],m.length>3?m[3]:1]};
 const lin=v=>{v/=255; return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)}, lum=c=>.2126*lin(c[0])+.7152*lin(c[1])+.0722*lin(c[2]);
 const e=document.querySelector(sel); let layers=[]; const pb=rgba(getComputedStyle(e,'::before').backgroundColor); if(pb[3]>0)layers.push(pb);
 for(let n=e;n;n=n.parentElement){const c=rgba(getComputedStyle(n).backgroundColor); if(c[3]>0)layers.push(c); if(c[3]>=.99)break}
 let out=[255,255,255,1]; layers.reverse().forEach(c=>{out=[0,1,2].map(i=>c[i]*c[3]+out[i]*(1-c[3])).concat([1])});
 const f=rgba(getComputedStyle(e).color), L1=lum(f), L2=lum(out); return +((Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05)).toFixed(2)}"""
def t_mcux121_contrast(b):   # the icon (resting and hovered) and the header title, light and dark, open and rail: at least 4.5:1
    for name in ("light", "dark"):
        p = open_page(b, 1280, **FIX); theme(p, name); p.wait_for_timeout(100)
        for state in ("open", "rail"):
            if state == "rail": p.locator(BTN).click(); p.wait_for_timeout(250)
            p.mouse.move(700, 500); r = p.evaluate(BTNCONTRAST, BTN); assert r >= 4.5, (name, state, "icon", r)
            p.hover(BTN); p.wait_for_timeout(150); r = p.evaluate(BTNCONTRAST, BTN); assert r >= 4.5, (name, state, "icon hovered", r)
            hv = p.evaluate("getComputedStyle(document.querySelector('#nav .sidehead [data-k=collapse]'),'::before').backgroundColor"); assert hv not in ("rgba(0, 0, 0, 0)", "transparent"), ("hover shows a sunken background", hv)
            p.mouse.move(700, 500)
        p.locator(BTN).click(); p.wait_for_timeout(250)
        assert p.locator("#nav .sidehead span").is_visible()
        bad = contrast_fails(p); assert not bad, (name, "menu texts incl. the header title", bad)
        assert not p.errors

def t_mcux121_phone_focus_without_current_page(b):   # no highlighted item (a page the menu does not list): opening the phone menu still puts focus inside #nav, on Close menu
    p = open_page(b, 390, **FIX); p.evaluate("tab='zzz'; renderNav()"); assert p.locator("#nav .nav.on").count() == 0
    p.click("#menubtn"); p.wait_for_timeout(300); assert p.evaluate("document.getElementById('nav').contains(document.activeElement)"), ("focus must land inside the open menu", active(p))
    assert active(p) == "menuclose", active(p)
    p.keyboard.press("Tab"); assert p.evaluate("document.getElementById('nav').contains(document.activeElement)") and active(p) == "tv", active(p)

def t_mcux121_narrowing_moves_focus(b):   # the window narrows to a phone while the collapse button has focus: focus moves to the menu button, not nowhere
    p = open_page(b, 1280, **FIX); p.focus(BTN); assert active(p) == "collapse"
    p.set_viewport_size({"width": 390, "height": 844}); p.wait_for_function("document.activeElement.id==='menubtn'")   # the resize event can come late in headless: wait for the result, not for a fixed time
    assert not p.errors, p.errors
