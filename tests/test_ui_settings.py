"""Page tests: Settings page (six tabs, one save bar, connections, About). Moved from the 1.1.1 tests/test_ui.py (MCUX3-1); run them with python tests/test_ui.py."""
from uifake import *

def t_ac4(b):
    p = open_page(b, 1280); goto(p, "Settings"); p.wait_for_selector(".tabs")
    assert p.eval_on_selector_all(TABBAR, "els=>els.map(e=>e.textContent)") == TABS
    own = {"Cleaning": ("Junk file types", "Prefer a better source"), "Duplicates": ("Prefer a better source", "Junk file types"), "Connections": ("Test Seerr", "Prefer a better source"),
           "Seerr retry": ("Retry failed requests once a day", "Test Seerr"), "Logs": ("Refresh", "Retry failed requests once a day"), "About": ("Version", "Refresh")}
    for tab, (yes, no) in own.items():
        p.click(TABBAR + ":text-is('%s')" % tab); assert p.get_attribute(TABBAR + ":text-is('%s')" % tab, "aria-selected") == "true"
        t = p.inner_text("#content"); assert yes in t and no not in t, (tab, yes, no)
    p.click(TABBAR + ":text-is('Connections')"); c = p.inner_text("#content")
    for s in ("Test Seerr", "Test Plex", "Forget Seerr key", "Forget Plex token", "Where do I find these?"): assert s in c, s
    p.click("button:text-is('Test Seerr')"); assert "signed in as admin" in toast(p)
    p.click(TABBAR + ":text-is('Duplicates')"); p.select_option("select[aria-label=Size]", "larger"); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    assert p.get_attribute(TABBAR + ":text-is('Duplicates')", "aria-selected") == "true", "the tab survives a save"
    assert posted("/api/settings")[-1]["dupSize"] == "larger"
def t_ac5(b):
    for w in (1280, 390):
        p = open_page(b, w); goto(p, "Settings")
        for tab in TABS:
            p.click(TABBAR + ":text-is('%s')" % tab); bar = p.locator("#bar"); assert bar.is_visible(), tab
            bb = bar.bounding_box(); assert bb["y"] + bb["height"] <= p.evaluate("innerHeight") + 1 and bb["y"] > 0, (tab, bb)
            assert p.locator("button", has_text=re.compile(r"^Save$|^Saving")).count() == 1, "exactly one Save button on " + tab
        p.click(TABBAR + ":text-is('Cleaning')"); assert "All saved" in p.inner_text("#bar") and "Unsaved" not in p.inner_text("#bar")
        p.click("label.opt:has-text('Extras') input"); assert "Unsaved changes" in p.inner_text("#bar")
        p.click(TABBAR + ":text-is('Connections')"); assert "Unsaved changes" in p.inner_text("#bar"), "unsaved state follows you across tabs"
        p.fill("input[aria-label='Seerr API key']", FAKE_KEY); n = len(S["calls"]); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
        sent = [c for c in S["calls"][n:] if c[0] in ("/api/settings", "/api/secrets")]; assert [c[0] for c in sent] == ["/api/settings", "/api/secrets"], sent
        assert sent[0][1]["low"]["extra"] is True and sent[1][1]["seerrKey"] == FAKE_KEY
        assert p.get_attribute(TABBAR + ":text-is('Connections')", "aria-selected") == "true"
        assert p.input_value("input[aria-label='Seerr API key']") == "", "the typed key is cleared after saving"
        n = len(S["calls"]); p.click(TABBAR + ":text-is('Cleaning')"); p.click("label.opt:has-text('Extras') input"); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
        assert [c[0] for c in S["calls"][n:] if c[0] in ("/api/settings", "/api/secrets")] == ["/api/settings"], "empty connection boxes: settings only"
def t_ac6(b):
    p = open_page(b, 1280); settings(p, "About"); t = p.inner_text("#content")
    assert "Version 1.1.0" in t and "3f9c2a1" in t and "2026-12-20 09:14" in t, t
    assert p.get_attribute("#content a:has-text('GitHub')", "href") == "https://github.com/killiantelleria/media-cleaner"
    p = open_page(b, 1280, version={"number": "1.1.0", "build": "", "deployed": ""}); settings(p, "About"); t = p.inner_text("#content")
    assert "Version 1.1.0" in t and "Build" not in t and "undefined" not in t, t
    p = open_page(b, 1280, version=None); settings(p, "About"); assert "undefined" not in p.inner_text("#content") and not p.errors, "an older server without version still works"
def t_fix_messages(b):
    p = open_page(b, 1280, secretsError="Seerr address must look like http://192.168.1.20:5055"); settings(p, "Connections"); p.fill("input[aria-label='Seerr API key']", "x"); p.click("#bar button:text-is('Save')")
    assert "Settings saved, connections not" in toast(p) and "must look like" in p.inner_text("#toast"); assert "Unsaved changes" in p.inner_text("#bar"), "stays unsaved when connections failed"
    p.click(TABBAR + ":text-is('Cleaning')"); assert "Unsaved changes" in p.inner_text("#bar")
def t_fix_preview(b):
    p = open_page(b, 1280, readOnly=True); assert p.locator("#hact button:text-is('Update Plex')").is_disabled(); settings(p, "Cleaning")
    assert p.locator("#bar button:text-is('Save')").is_disabled() and "preview" in p.inner_text("#bar").lower(), p.inner_text("#bar")
    goto(p, "Requests"); p.wait_for_selector(".rrow"); assert p.locator(".rrow button").first.is_disabled()
def t_fix_save_pending(b):   # after a good save the bar says All saved at once, even while /api/all is still slow
    p = open_page(b, 1280); settings(p, "Cleaning"); p.click("label.opt:has-text('Extras') input"); S["allDelay"] = 2.5; p.click("#bar button:text-is('Save')")
    p.wait_for_selector("#bar:has-text('All saved')", timeout=1500); assert p.locator("#bar button:text-is('Save')").is_enabled() and "Saving" not in p.inner_text("#bar"), p.inner_text("#bar")

# MCUX3-10: Settings in the new page shell (wireframe 8): cards, tab underline in the accent colour, the save bar on every tab.
from test_ui_menu import CONTRAST, theme
ACCENT = "()=>{const e=document.createElement('i'); e.style.color='var(--accent)'; document.body.append(e); const c=getComputedStyle(e).color; e.remove(); return c}"
def t_mcux3_10_ac2_settings(b):   # AC-2, page 1280
    p = open_page(b, 1280); goto(p, "Settings"); p.wait_for_selector(".tabs"); accent = p.evaluate(ACCENT)
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel")
        ul = p.eval_on_selector_all(TABBAR, "els=>els.map(e=>[e.textContent,getComputedStyle(e).borderBottomColor,getComputedStyle(e).borderBottomWidth,e.getBoundingClientRect().height,e.getAttribute('aria-selected')])")
        for name, col, wid, hgt, sel in ul:
            if name == tab: assert sel == "true" and col == accent and wid == "2px", (tab, name, col, accent, wid)
            else: assert sel == "false" and col != accent, (tab, name, col)
            assert hgt >= 43.5, (tab, name, hgt)
        n = p.evaluate("[document.querySelectorAll('#content .panel>.card').length, document.querySelectorAll('#content .panel>h3,#content .panel>.opt').length]"); assert n[0] >= 1 and n[1] == 0, (tab, n)
        bar = p.locator("#bar"); bb = bar.bounding_box(); assert bar.is_visible() and 0 < bb["y"] and bb["y"] + bb["height"] <= p.evaluate("innerHeight") + 1, (tab, bb)
        assert p.evaluate("getComputedStyle(document.getElementById('bar')).borderTopLeftRadius") != "0px", "the save bar is a rounded card"
        assert p.locator("#bar button:text-is('Save')").count() == 1
    p.click(TABBAR + ":text-is('Cleaning')"); assert p.locator(".panel>.card:has(h3:has-text('Low risk')) label.opt").count() == 7
def t_mcux3_10_ac3_settings(b):   # AC-3, page 390: every tab, no sideways scroll, big controls, the tab row scrolls inside itself, bar inside the viewport
    p = open_page(b, 390); goto(p, "Settings"); p.wait_for_selector(".tabs")
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); p.wait_for_timeout(120)
        assert no_h_scroll(p), (tab, "sideways scroll"); assert short_controls(p) == [], (tab, short_controls(p)); assert small_hits(p) == [], (tab, small_hits(p))
        tb = p.eval_on_selector(".tabs", "e=>({sw:e.scrollWidth,cw:e.clientWidth,r:e.getBoundingClientRect().right,ox:getComputedStyle(e).overflowX})")
        assert tb["sw"] > tb["cw"] and tb["ox"] in ("auto", "scroll") and tb["r"] <= 390.5, (tab, tb)
        bb = p.locator("#bar").bounding_box(); assert bb["x"] >= 0 and bb["x"] + bb["width"] <= 390.5 and 0 < bb["y"] and bb["y"] + bb["height"] <= p.evaluate("innerHeight") + 1, (tab, bb)
def t_mcux3_10_ac4_settings(b):   # AC-4: AA contrast in light and dark on every tab (and the unsaved state), no key-shaped value
    for w in (1280, 390):
        p = open_page(b, w); goto(p, "Settings"); p.wait_for_selector(".tabs")
        for tab in TABS:
            p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); p.wait_for_timeout(100)
            if tab == "Cleaning": p.click("label.opt:has-text('Extras') input")   # the amber "Unsaved changes" text must pass too
            for name in ("light", "dark"):
                theme(p, name); res = p.evaluate(CONTRAST.replace("#nav *", "#content *:not(:disabled),#bar *:not(:disabled),#title,#sub")); assert len(res) >= 3, (tab, res)
                bad = [r for r in res if r[1] < 4.5]; assert not bad, (w, tab, name, bad)
            assert FAKE_KEY not in p.evaluate(LEAK), (tab, "a key-shaped value is on the page")
def t_mcux3_10_clear_on_save(b):   # a typed key leaves the box the moment the save succeeds, not when the slow /api/all comes back
    p = open_page(b, 1280); settings(p, "Connections"); box = "input[aria-label='Seerr API key']"; p.fill(box, FAKE_KEY); S["allDelay"] = 2.5
    t0 = time.time(); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')", timeout=2000)
    assert p.input_value(box) == "" and time.time() - t0 < 2.4, "box emptied before the delayed reload (%.1f s)" % (time.time() - t0)
    assert FAKE_KEY not in p.evaluate(LEAK)
def t_mcux3_10_keep_on_failed_save(b):   # a failed connection save keeps what was typed so the owner can fix it
    p = open_page(b, 1280, secretsError="Seerr address must look like http://192.168.1.20:5055"); settings(p, "Connections"); box = "input[aria-label='Seerr API key']"; p.fill(box, FAKE_KEY)
    p.click("#bar button:text-is('Save')"); assert "Settings saved, connections not" in toast(p)
    assert p.input_value(box) == FAKE_KEY and "Unsaved changes" in p.inner_text("#bar"), (p.input_value(box), p.inner_text("#bar"))
def t_mcux3_10_new_password(b):   # browsers ignore autocomplete=off: password fields say new-password so they do not offer to fill or save
    p = open_page(b, 1280); settings(p, "Connections")
    assert p.eval_on_selector_all("input[type=password]", "els=>els.map(e=>e.autocomplete)") == ["new-password"] * 2
