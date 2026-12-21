"""MC-DOCS-1: the logo in the left menu header (open, 72 px rail, phone), on the tab and as a file the app serves. Run by tests/test_ui.py."""
import os
from uifake import *
from test_ui_menu import FIX, box

LOGO = "#nav .sidehead img"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def read(*p):
    with open(os.path.join(ROOT, *p), "rb") as f: return f.read()

def shown(p):
    img = p.locator(LOGO); assert img.count() == 1 and img.is_visible(), "the logo is in the menu header"
    assert img.get_attribute("alt") == "" and img.get_attribute("src") == "logo.svg", "decorative: the title names the app"
    assert p.evaluate("(()=>{const i=document.querySelector('#nav .sidehead img');return i.complete&&i.naturalWidth>0})()"), "the file loads"
    b = img.bounding_box(); assert 24 <= b["width"] <= 28 and 24 <= b["height"] <= 28, b
    return b

def beside(p):
    i, t = shown(p), p.locator("#nav .sidehead span").bounding_box()
    assert i["x"] + i["width"] <= t["x"] and t["x"] - (i["x"] + i["width"]) <= 12, ("left of the title", i, t)
    assert abs((i["y"] + i["height"] / 2) - (t["y"] + t["height"] / 2)) <= 3, ("one row", i, t)

def t_logo_menu_open_rail_phone(b):
    p = open_page(b, 1280, **FIX); beside(p)
    p.click("#nav .sidehead [data-k=collapse]"); p.wait_for_timeout(250)
    i, c, n = shown(p), p.locator("#nav .sidehead [data-k=collapse]").bounding_box(), box(p, "#nav")
    assert i["y"] + i["height"] <= c["y"] + 1, ("above the collapse button in the rail", i, c)
    assert abs((i["x"] + i["width"] / 2) - (n["x"] + n["width"] / 2)) <= 2, ("centred", i, n)
    q = open_page(b, 390); q.click("#menubtn"); q.wait_for_timeout(300); beside(q)
    assert not p.errors and not q.errors, (p.errors, q.errors)

def t_logo_tab_icon_and_files(b):
    p = open_page(b, 1280)
    assert p.locator("link[rel=icon]").get_attribute("href") == "favicon.svg"
    assert p.request.get(BASE + "favicon.svg").status == 200
    assert b'<link rel="icon" href="favicon.svg" type="image/svg+xml">' in read("app", "login.html")
    assert b'<img src="logo.svg" alt="" width="28" height="28">' in read("app", "login.html")
    assert read("app", "logo.svg") == read("docs", "logo.svg") and b'viewBox="0 0 64 64"' in read("app", "logo.svg")
    assert b'viewBox="0 0 16 16"' in read("app", "favicon.svg")
