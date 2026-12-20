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
