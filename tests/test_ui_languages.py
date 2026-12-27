"""Page tests: the Languages page (which sound track plays by default, per file). Run them with python tests/test_ui.py."""
from uifake import *
from test_ui_audio import job

def lrow(i, title, detail, tracks, status, has=("eng",), fix=False, want="eng", choice=None):
    return {"id": i, "lib": "tv", "title": title, "detail": detail, "file": title + ".mkv", "has": list(has), "want": want, "choice": choice, "status": status, "fix": fix,
            "tracks": [{"name": t.rstrip("*"), "default": t.endswith("*")} for t in tracks]}
ROWS = [lrow("a1", "Vikings", "S02E01", ["English*", "Hindi"], "correct"),
        lrow("a2", "Money Heist", "S01E03", ["Spanish*", "Portuguese"], "correct", has=("spa",), want="spa"),
        lrow("a3", "Some Movie (2025)", "", ["French*", "English"], "should be English", fix=True),
        lrow("a4", "Silent Cargo", "S01E01", ["Spanish*"], "no English track", has=("spa",)),
        lrow("a5", "Zulu", "S01E01", ["Spanish*", "English"], "should be English", has=("eng", "spa"), fix=True)]
VIEW = lambda name: "#content [role=tab]:has-text('%s')" % name
def open_lang(b, width=1280, **state):
    p = open_page(b, width, **{"langRows": ROWS, **state}); goto(p, "Languages"); p.wait_for_selector("#content .lrow, #content .empty"); return p
def names(p): return p.eval_on_selector_all("#content .lrow b", "els=>els.map(e=>e.textContent)")
def tick(p, name): p.click("#content .lrow:has-text('%s')" % name)
def bar_button(p, name): return p.locator("#bar button:text-is('%s')" % name)

def t_audio_lang_list(b):
    p = open_lang(b)
    assert p.inner_text("#title") == "Languages" and p.evaluate("location.hash") == "#languages" and p.locator(".search").is_visible()
    assert "Needs fixing (2)" in p.inner_text(VIEW("Needs fixing")) and names(p) == ["Some Movie (2025)", "Zulu S01E01"], names(p)
    t = p.inner_text("#content .lrow:has-text('Some Movie')"); assert "French* · English" in t and "should be English" in t, t
    p.click(VIEW("All with 2+ languages")); p.wait_for_selector("#content .lrow:has-text('Vikings')"); assert len(names(p)) == 5
    assert "no English track" in p.inner_text("#content .lrow:has-text('Silent Cargo')") and "correct" in p.inner_text("#content .lrow:has-text('Vikings')")
    p.fill("#q", "heist"); p.wait_for_function("document.querySelectorAll('#content .lrow').length===1"); assert names(p) == ["Money Heist S01E03"]
    p.fill("#q", "nothing like it"); p.wait_for_selector("#content .empty:has-text('No matches')")
    assert not p.locator("#hact button:text-is('Update Plex')").count() and not [c for c in S["calls"]] and not p.errors, (S["calls"], p.errors)
    p.reload(); p.wait_for_selector("#content .lrow"); assert p.inner_text("#title") == "Languages"

def t_audio_lang_make_default(b):
    p = open_lang(b); assert not p.locator("#bar").is_visible()
    tick(p, "Some Movie"); tick(p, "Zulu"); assert "2 ticked" in p.inner_text("#bar") and "Make default" in p.inner_text("#bar")
    bar_button(p, "English").click(); p.wait_for_selector("#modal.show:has-text('Make English the default on 2 files?')"); p.click("#modal button:text-is('Cancel')")
    assert not posted("/api/audio-default") and "2 ticked" in p.inner_text("#bar")
    S["audioNext"] = [job("running", "run", done=1, total=2), job("done", "run", done=2, total=2, changed=2)]
    looks = len([g for g in S["gets"] if g == "/api/languages"]); S["langRows"] = ROWS[:2]
    bar_button(p, "English").click(); p.click("#modal button:text-is('Make default')"); p.wait_for_selector("#content:has-text('1 of 2 files')")
    assert posted("/api/audio-default") == [{"ids": ["a3", "a5"], "to": "eng"}] and p.locator("#content progress").is_visible() and not p.locator("#bar").is_visible()
    assert p.locator("#hact button:text-is('Run now')").is_disabled(), "one job at a time"
    tick(p, "Some Movie") if p.locator("#content .lrow:has-text('Some Movie')").count() else None
    p.wait_for_selector("#content:has-text('2 changed')", timeout=8000); p.wait_for_selector("#content .empty:has-text('Nothing needs fixing')")
    assert len([g for g in S["gets"] if g == "/api/languages"]) > looks and not p.locator("#content progress").is_visible() and not p.errors, p.errors

def t_audio_lang_only_tracks_it_has(b):
    p = open_lang(b); p.click(VIEW("All with 2+ languages")); p.wait_for_selector("#content .lrow:has-text('Silent Cargo')")
    tick(p, "Silent Cargo"); assert bar_button(p, "English").is_disabled() and not bar_button(p, "Spanish").is_disabled() and not bar_button(p, "Suggested").is_disabled()
    tick(p, "Some Movie"); assert not bar_button(p, "English").is_disabled()
    bar_button(p, "Spanish").click(); p.wait_for_selector("#modal.show:has-text('Make Spanish the default on 1 file?')"); assert "1 without a Spanish track stays as it is" in p.inner_text("#modal")
    p.click("#modal button:text-is('Cancel')"); bar_button(p, "Suggested").click(); p.click("#modal button:text-is('Make default')"); p.wait_for_function("document.querySelector('#bar').offsetParent===null||getComputedStyle(document.querySelector('#bar')).display==='none'")
    assert posted("/api/audio-default") == [{"ids": ["a4", "a3"], "to": "suggested"}]
    goto(p, "Junk"); goto(p, "Languages"); assert not p.locator("#bar").is_visible()

def t_audio_lang_run_and_stop(b):
    p = open_lang(b); run = p.locator("#hact button:text-is('Run now')")
    run.click(); p.wait_for_selector("#modal.show"); p.click("#modal button:text-is('Cancel')"); assert not posted("/api/audio-run")
    S["audioNext"] = [job("running", "run", done=1, total=9)]; S["afterStop"] = [job("stopped", "run", done=2, total=9, changed=2)]
    run.click(); p.click("#modal button:text-is('Run now')"); p.wait_for_selector("#content:has-text('1 of 9 files')")
    p.click("#content button:text-is('Stop')"); p.wait_for_selector("#content:has-text('Stopped: 2 changed, 2 of 9 files looked at')", timeout=8000)
    assert posted("/api/audio-run") == [{}] and posted("/api/audio-stop") == [{}] and not p.locator("#content button:text-is('Stop')").is_visible()
    goto(p, "Junk"); p.wait_for_timeout(2600); n = len([g for g in S["gets"] if g == "/api/audio"]); p.wait_for_timeout(2600)
    assert len([g for g in S["gets"] if g == "/api/audio"]) == n and not p.errors, "no polling from another page"

def t_audio_lang_blocked(b):
    p = open_lang(b, readOnly=True); tick(p, "Zulu")
    assert p.locator("#hact button:text-is('Run now')").is_disabled() and bar_button(p, "English").is_disabled() and bar_button(p, "Suggested").is_disabled()
    p = open_lang(b, arr=False, langRows=[], scanned=False); assert p.locator("#hact button:text-is('Run now')").is_disabled()
    p.click("#content button:text-is('Go to Connections')"); p.wait_for_selector("input[aria-label='Sonarr API key']")
    p = open_lang(b, langRows=[], scanned=False); t = p.inner_text("#content"); assert "Nothing has been scanned yet" in t and "Preview" in t, t
    S["audioDefaultError"] = "an audio track check is already running"; p = open_lang(b, audioDefaultError="an audio track check is already running"); tick(p, "Zulu")
    bar_button(p, "English").click(); p.click("#modal button:text-is('Make default')"); assert "already running" in toast(p) and "1 ticked" in p.inner_text("#bar")

def t_audio_lang_pages(b):
    p = open_lang(b, langLimit=2); p.click(VIEW("All with 2+ languages")); p.wait_for_selector("#content:has-text('1–2 of 5')")
    assert len(names(p)) == 2 and p.locator("#content button:text-is('Previous')").is_disabled(); tick(p, "Vikings")
    p.click("#content button:text-is('Next')"); p.wait_for_selector("#content:has-text('3–4 of 5')"); assert "1 ticked" in p.inner_text("#bar") and "not on this page" in p.inner_text("#bar")
    tick(p, "Some Movie"); p.click("#content button:text-is('Previous')"); p.wait_for_selector("#content:has-text('1–2 of 5')")
    assert p.is_checked("#content .lrow:has-text('Vikings') input") and "2 ticked" in p.inner_text("#bar")

def t_audio_lang_phone(b):
    p = open_lang(b, 390, langRows=ROWS + [lrow("z", "A Very Long Show Title " * 4, "S01E01", ["English*", "Spanish", "French", "German", "Portuguese"], "should be English", fix=True)], langLimit=4)
    tick(p, "Zulu"); assert no_h_scroll(p) and short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
