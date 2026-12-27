"""Page tests: Settings > Audio language (the settings), preview, run and history on the Languages page, and the Sonarr and Radarr
connections. Run them with python tests/test_ui.py."""
from uifake import *

TEXT = "Spanish originals in Spanish, everything else in English. Runs with the scheduled cleaning."
BOX = "label.opt:has-text('Set the default audio track automatically') input"
def job(status, mode, done=0, total=4, changed=0, failed=0, waiting=0, items=(), msg=""):
    return {"status": status, "mode": mode, "how": "run now", "msg": msg, "done": done, "total": total, "changed": changed, "failed": failed, "waiting": waiting,
            "finished": "" if status == "running" else "27 Dec 2026 05:01", "items": list(items)}
def row(title, detail, frm="Spanish", to="English", **kw):
    return {"lib": "tv", "title": title, "detail": detail, "file": title + ".mkv", "from": frm, "to": to, "when": "27 Dec 2026 05:00", **kw}
def content(p): return p.inner_text("#content")

def lang_page(b, width=1280, **state):
    p = open_page(b, width, **state); goto(p, "Languages"); p.wait_for_selector("#content .langs"); return p
def button(p, name): return p.locator("#hact button:text-is('%s')" % name)
def ready(p, name="Preview"): p.wait_for_selector("#hact button:text-is('%s'):not([disabled])" % name)
def rule(p): return p.inner_text("#content label.opt:has-text('Set the default audio track automatically') small")

def t_audio_switch(b):
    p = open_page(b, 1280); settings(p, "Audio language"); p.wait_for_selector(BOX)
    t = content(p); assert TEXT in t and "scheduled cleaning is off" in t and not p.is_checked(BOX), t
    for gone in ("Preview or run", "Recently changed"): assert gone not in t, t
    assert not p.locator("#content button:text-is('Preview'), #content button:text-is('Run now'), #content button:text-is('Stop')").count()
    p.check(BOX); assert "Unsaved changes" in p.inner_text("#bar"); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    assert posted("/api/settings")[-1]["audioDefault"] is True and not posted("/api/audio-run") and not posted("/api/audio-preview")
    for plan, words in (({"on": True, "every": "weekly", "day": 6, "time": "05:00"}, "every Sunday at 05:00"), ({"on": True, "every": "daily", "day": 0, "time": "03:30"}, "every day at 03:30")):
        p = open_page(b, 1280, next="Sun 03 Jan, 05:00", settings={**fresh()["settings"], "schedule": plan}); settings(p, "Audio language")
        assert "Runs with the scheduled cleaning, %s. Next run: Sun 03 Jan, 05:00." % words in content(p), content(p)
    p.click("#content button:text-is('Open the Languages page')"); p.wait_for_selector("#content .langs"); assert p.inner_text("#title") == "Languages"

def t_audio_language_settings(b):
    p = open_page(b, 1280); settings(p, "Audio language"); pref = "select[aria-label='Preferred language']"; add = "select[aria-label='Add a language to keep']"
    assert p.input_value(pref) == "eng" and p.locator("#content button[aria-label='Stop keeping Spanish']").count() == 1
    p.select_option(add, "fre"); assert rule(p).startswith("Spanish and French originals in their own language, everything else in English."), rule(p)
    p.click("#content button[aria-label='Stop keeping Spanish']"); assert rule(p).startswith("French originals in French, everything else in English."), rule(p)
    p.select_option(pref, "ger"); assert rule(p).startswith("French originals in French, everything else in German."), rule(p)
    p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    sent = posted("/api/settings")[-1]; assert sent["audioPreferred"] == "ger" and sent["audioKeep"] == ["fre"], sent
    p.wait_for_selector("#content button[aria-label='Stop keeping French']"); p.click("#content button[aria-label='Stop keeping French']"); assert rule(p).startswith("Everything in German."), rule(p)

def t_audio_labels_follow_settings(b):
    cfg = {**fresh()["settings"], "audioPreferred": "ger", "audioKeep": ["jpn", "ger"]}
    row_ = {"id": "a1", "lib": "tv", "title": "Akira", "detail": "", "file": "a.mkv", "has": ["ger", "jpn", "eng"], "want": "jpn", "choice": None, "status": "should be Japanese", "fix": True,
            "tracks": [{"name": "German", "default": True}, {"name": "Japanese", "default": False}]}
    p = lang_page(b, settings=cfg, langRows=[row_]); p.wait_for_selector("#content .lrow")
    assert "Japanese and German originals in their own language, everything else in German." in p.inner_text("#sub"), p.inner_text("#sub")
    p.click("#content .lrow"); assert p.eval_on_selector_all("#bar .row2 button", "els=>els.map(e=>e.textContent)") == ["Suggested", "German", "Japanese"]
    p.click("#bar button:text-is('Japanese')"); p.wait_for_selector("#modal.show:has-text('Make Japanese the default on 1 file?')"); p.click("#modal button:text-is('Make default')")
    p.wait_for_function("getComputedStyle(document.querySelector('#bar')).display==='none'"); assert posted("/api/audio-default") == [{"ids": ["a1"], "to": "jpn"}]
    ready(p, "Run now"); button(p, "Run now").click(); assert "everything else in German." in p.inner_text("#modal"), p.inner_text("#modal")

def t_audio_preview(b):
    p = lang_page(b); ready(p)
    S["audioNext"] = [job("running", "preview", done=1, total=4), job("done", "preview", done=4, changed=2, failed=1, items=[
        row("Home Show", "S01E01"), row("Casa", "S01E02", "English", "Spanish"), {"lib": "movies", "title": "Broken Film (2000)", "detail": "", "file": "b.mkv", "error": "cannot read the file"}])]
    button(p, "Preview").click(); p.wait_for_selector("#content:has-text('Checking 1 of 4 files')")
    assert button(p, "Run now").is_disabled() and button(p, "Preview").is_disabled() and p.locator("#content progress").is_visible()
    p.wait_for_selector("#content:has-text('2 would change')", timeout=8000); t = content(p)
    assert "Home Show, S01E01" in t and "Spanish → English" in t and "English → Spanish" in t and "cannot read the file" in t and "Nothing was touched" in t, t
    assert not p.locator("#content progress").is_visible() and posted("/api/audio-preview") == [{}] and not posted("/api/audio-run")

def t_audio_run(b):
    p = lang_page(b); ready(p, "Run now"); p.wait_for_selector("#content:has-text('Nothing changed yet')")
    button(p, "Run now").click(); p.wait_for_selector("#modal.show"); p.click("#modal button:text-is('Cancel')"); assert not posted("/api/audio-run")
    S["audioNext"] = [job("running", "run", done=2, total=4, changed=1), job("done", "run", done=4, changed=2, failed=1, waiting=3)]
    S["audio"]["history"] = [row("Home Show", "S01E01"), row("Film (2000)", "", "French", "English")]
    S["audio"]["failures"] = [row("Casa", "S01E02", error="the changed file did not check out")]
    button(p, "Run now").click(); p.click("#modal button:text-is('Run now')"); p.wait_for_selector("#content:has-text('2 of 4 files, 1 changed')")
    p.wait_for_selector("#content:has-text('2 changed')", timeout=8000); t = content(p)
    assert "1 could not be changed (see below)" in t and "3 files changed in the last 10 minutes" in t and "Home Show, S01E01" in t and "French → English" in t, t
    assert "Film (2000)" in t and "27 Dec 2026 05:00" in t and "the changed file did not check out" in t and "Nothing changed yet" not in t and posted("/api/audio-run") == [{}], t
    assert t.index("see below") < t.index("the changed file did not check out"), "what the status points to is below it"
    n = len([g for g in S["gets"] if g == "/api/audio"]); p.wait_for_timeout(2600); assert len([g for g in S["gets"] if g == "/api/audio"]) == n, "no more looks once it is done"

def t_audio_stops_with_the_page(b):   # a running job is not polled from another page
    p = open_page(b, 1280); S["audio"]["job"] = job("running", "run", done=1); goto(p, "Languages"); p.wait_for_selector("#content:has-text('1 of 4 files')")
    goto(p, "Junk"); p.wait_for_timeout(2600); n = len([g for g in S["gets"] if g == "/api/audio"]); p.wait_for_timeout(2600)
    assert len([g for g in S["gets"] if g == "/api/audio"]) == n and not p.errors

def t_audio_stop(b):
    p = lang_page(b); ready(p); stop = p.locator("#content button:text-is('Stop')"); assert not stop.is_visible(), "nothing to stop"
    S["audio"]["job"] = job("running", "run", done=1, total=9); goto(p, "Junk"); goto(p, "Languages"); p.wait_for_selector("#content button:text-is('Stop'):not([disabled])")
    S["afterStop"] = [{**job("running", "run", done=1, total=9), "stopping": True}, job("stopped", "run", done=2, total=9, changed=2)]
    stop.click(); p.wait_for_selector("#content:has-text('Stopping after the current file')"); assert stop.is_disabled() and posted("/api/audio-stop") == [{}]
    p.wait_for_selector("#content:has-text('Stopped: 2 changed, 2 of 9 files looked at')", timeout=8000); assert not stop.is_visible()

def t_audio_interrupted(b):   # a kill in the middle of an edit is reported in the list
    p = open_page(b, 1280); S["audio"]["history"] = [row("Casa", "S01E02", error="the cleaner was stopped while this file was being edited")]
    goto(p, "Languages"); p.wait_for_selector("#content:has-text('was being edited')")
    t = p.locator("#content .opt:has-text('Casa, S01E02')").inner_text(); assert "failed" in t and "→" not in t, t

def t_audio_refused_and_readonly(b):
    p = lang_page(b, audioError="mkvpropedit is not installed in this container"); ready(p)
    button(p, "Preview").click(); assert "mkvpropedit is not installed" in toast(p)
    p = lang_page(b, readOnly=True); ready(p); assert button(p, "Run now").is_disabled()

def t_audio_not_connected(b):
    p = open_page(b, 1280, arr=False); settings(p, "Audio language"); p.wait_for_selector("#content:has-text('Add Sonarr or Radarr')")
    p.click("#content button:text-is('Go to Connections')"); p.wait_for_selector("input[aria-label='Sonarr API key']")
    p = lang_page(b, arr=False); assert button(p, "Preview").is_disabled() and button(p, "Run now").is_disabled()

def t_audio_connections(b):
    p = open_page(b, 1280); settings(p, "Connections")
    p.click("button:text-is('Test Sonarr')"); assert "Sonarr works" in toast(p)
    p.click("button:text-is('Test Radarr')"); p.wait_for_selector("#toast:has-text('Radarr works')")
    p.fill("input[aria-label='Radarr API key']", FAKE_KEY); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    sent = posted("/api/secrets")[-1]; assert sent["radarrKey"] == FAKE_KEY and sent["radarrUrl"] == "http://192.168.1.20:7878" and sent["sonarrKey"] == "" and FAKE_KEY not in p.evaluate(LEAK), sent
    for name in ("Sonarr", "Radarr"): assert p.locator("button:text-is('Forget %s key')" % name).count() == 1

def t_audio_phone(b):   # long titles and reasons must not push either page sideways
    cfg = {**fresh()["settings"], "audioKeep": ["spa", "fre", "ger", "ita", "por", "jpn"]}
    p = open_page(b, 390, settings=cfg); S["audio"]["history"] = [row("A Very Long Show Title " * 4, "S01E01")]
    S["audio"]["failures"] = [row("Casa", "x" * 120, error="cannot read the file: " + "y" * 160)]
    goto(p, "Languages"); p.wait_for_selector("#content:has-text('cannot read')")
    assert no_h_scroll(p) and short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
    settings(p, "Audio language"); p.wait_for_selector(BOX)
    assert no_h_scroll(p) and short_controls(p) == [] and small_hits(p) == [], (short_controls(p), small_hits(p))
