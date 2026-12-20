"""Page tests of the FIXB fix lane (release 1.2.0): D2 the clean-now dialog says what the run erases, D3 two films of one title in one card,
D6 the words of Settings and of the suggested copy, D12 the honest Organise empty state. Run them with python tests/test_ui.py."""
import json
from uifake import *
from test_ui_drawer import open_movies, open_title, card
from test_ui_organise import org, film

def preview(**kw): return {"moves": 23, "overLimit": 0, "limit": 2000, "purgeDays": 14, "deletes": 0, "deleteSize": 0, **kw}
def clean_page(b, pv, run=None, width=1280, **state):   # Settings > Cleaning with /api/clean-preview and /api/run answered here
    p = open_page(b, width, **state); p.pv = pv; p.runs = []
    p.route("**/api/clean-preview", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(p.pv)))
    p.route("**/api/run", lambda r: (p.runs.append(json.loads(r.request.post_data or "{}")), r.fulfill(status=200, content_type="application/json", body=json.dumps(run or {"done": 23, "deleted": 0, "errors": []})))[1])
    settings(p, "Cleaning"); return p
def open_clean(p):
    p.click("button:text-is('Run low-risk clean now')"); p.wait_for_selector("#modal.show"); return p.inner_text("#modal .box")

def t_mcux3_fix_d2_dialog_plain(b):   # nothing eligible for deletion: the dialog is the old one, no typed word, the run goes ahead on one click
    p = clean_page(b, preview(deletes=0))
    t = open_clean(p); assert "They are moved to Junk and can be restored. The saved settings are used." in t and "for good" not in t and p.locator("#modal input").count() == 0, t
    assert p.inner_text("#modal h2") == "Clean all low-risk files now?" and p.locator("#modal .btn.primary").is_enabled() and not p.runs
    p.click("#modal .btn.primary"); p.wait_for_function("document.querySelector('#toast.show')&&/moved to Junk/.test(document.querySelector('#toast').innerText)")
    assert toast(p) == "23 files moved to Junk" and p.runs == [{"expectDeletes": 0}], (toast(p), p.runs)   # the run is told how many deletions the dialog showed
    p = clean_page(b, preview(moves=0, overLimit=5000, deletes=0)); t = open_clean(p)
    assert "will stop" in t and "over the limit of 2000" in t and "nothing is moved" in t and "are moved to Junk" not in t and p.locator("#modal input").count() == 0, t   # over the limit: the dialog does not promise a move
    p = clean_page(b, preview(purgeDays=0, deletes=0)); assert "for good" not in open_clean(p)   # purge off: the same dialog
    assert not p.errors, p.errors

def t_mcux3_fix_d2_dialog_deletes(b):   # purge on and files due: the dialog names the numbers, asks for DELETE, and the toast reports both
    p = clean_page(b, preview(deletes=1, deleteSize=3 * 10**6), run={"done": 23, "deleted": 1, "errors": []})
    t = open_clean(p)
    assert "23 files will be moved to Junk and can be restored" in t and "1 file will be deleted for good" in t and "more than 14 days" in t and "3 MB" in t and "cannot be undone" in t, t
    ok = p.locator("#modal .btn.danger"); assert ok.is_visible() and ok.is_disabled() and p.locator("#modal input").count() == 1 and not p.runs, "the run waits for the typed word"
    p.fill("#modal input", "delete"); assert ok.is_disabled(), "the word is DELETE, in capitals"
    p.fill("#modal input", "DELETE"); assert ok.is_enabled(); ok.click()
    p.wait_for_function("/deleted from Junk/.test(document.querySelector('#toast').innerText)"); assert toast(p) == "23 moved to Junk, 1 deleted from Junk" and p.runs == [{"expectDeletes": 1}], (toast(p), p.runs)
    p = clean_page(b, preview(moves=0, deletes=4, deleteSize=10**9), run={"done": 0, "deleted": 4, "errors": []}); t = open_clean(p)
    assert "Nothing will be moved to Junk" in t and "4 files will be deleted for good" in t and "1.0 GB" in t, t
    p = clean_page(b, preview(moves=0, overLimit=5000, deletes=2)); t = open_clean(p); assert "over the limit of 2000" in t and "2 files will be deleted for good" in t, t
    p = clean_page(b, preview(deletes=2)); p.click("label.opt:has-text('Extras') input"); t = open_clean(p); assert "not the changes you have not saved yet" in t and "deleted for good" in t, t
    assert not p.errors, p.errors

def t_mcux3_fix_d2_dialog_edges(b):   # a preview that fails says so and runs nothing; the run's own errors still show; preview mode keeps its dialog
    p = open_page(b, 1280); p.route("**/api/clean-preview", lambda r: r.fulfill(status=500, body="no")); p.route("**/api/run", lambda r: (_ for _ in ()).throw(AssertionError("run")))
    settings(p, "Cleaning"); p.click("button:text-is('Run low-risk clean now')"); p.wait_for_function("/could not check/i.test(document.querySelector('#toast').innerText)")
    assert p.locator("#modal.show").count() == 0, "no dialog that guesses"
    p = clean_page(b, preview(deletes=1), run={"done": 0, "deleted": 0, "errors": ["stopped: 9 files is over the limit"]}); open_clean(p); p.fill("#modal input", "DELETE"); p.click("#modal .btn.danger")
    p.wait_for_function("/stopped/.test(document.querySelector('#toast').innerText)"); assert "stopped: 9 files" in toast(p)
    p = clean_page(b, preview(deletes=1), readOnly=True); t = open_clean(p); assert "for good" not in t and p.locator("#modal input").count() == 0, "preview mode: nothing can run, so no warning is made up"

def t_mcux3_fix_d2_schedule_text(b):   # the scheduled-run text says the same: Junk files past the limit are erased, only when that is on
    def text(**kw):
        p = open_page(b, 1280, settings={**fresh()["settings"], "schedule": {"on": True, "every": "weekly", "day": 6, "time": "05:00"}, **kw}); settings(p, "Cleaning")
        return p.inner_text("label.opt:has-text('Clean low-risk files automatically')")
    on, off = text(purgeDays=14), text(purgeDays=0)
    assert "moved to Junk" in on and "deleted for good" in on and "14 days" in on and "restore" in on, on
    assert "deleted for good" not in off and "moved to Junk" in off, off

def t_mcux3_fix_d6_words(b):   # the words match the buttons: Move ... to Junk and Keep
    p = open_page(b, 1280); settings(p, "Duplicates"); t = p.inner_text("#content")
    assert "press Clean" not in t and "nothing moves to Junk until you press Move" in t, t
    settings(p, "Cleaning"); t = p.inner_text("#content"); assert "Keep (ignore)" not in t and 'Use "Keep" on files' in t, t
    for tab in TABS:
        settings(p, tab); t = p.inner_text("#content"); assert "Keep (ignore)" not in t and "press Clean" not in t, tab
    movies = [{"path": "media/movies/Film X (2020)/" + n, "group": "Film X", "year": "2020", "folder": "Film X (2020)", "name": n, "size": 10**9, "cat": "dup", "dupkey": "same film", "best": best}
              for n, best in (("Film.X.2020.1080p.BluRay.x264.mkv", True), ("Film.X.2020.720p.WEB-DL.x265.mkv", False))]
    p = open_movies(b, movies); open_title(p, "Film X"); t = p.inner_text("#drawer .copy:has(.dpill)")
    want = "Suggested copy to keep: 720p or 1080p first, then the better source, then HEVC, then the smaller file."; assert want in t and "keeps the copy that" not in t, t
    for prefs, tail in (({"dupGood": [], "dupSource": False, "dupHevc": False, "dupSize": "larger"}, "Suggested copy to keep: the highest resolution first, then the larger file."),
                        ({"dupGood": [2160], "dupSource": True, "dupHevc": False, "dupSize": "smaller"}, "Suggested copy to keep: 4K first, then the better source, then the smaller file.")):
        p.evaluate("o=>Object.assign(prefs,o)", prefs); p.evaluate("renderDrawer()"); assert tail in p.inner_text("#drawer"), (tail, p.inner_text("#drawer .copy:has(.dpill)"))
    assert not p.errors, p.errors

def halloween(*rows):   # (year, name, cat, size) -> Movies files of one title in folders of different years
    return [{"path": "media/movies/Halloween (%s)/%s" % (y, n), "group": "Halloween", "year": y, "folder": "Halloween (%s)" % y, "name": n, "size": s, "cat": c} for y, n, c, s in rows]
H2 = halloween(("1978", "Halloween.1978.nfo", "junk", 10**4), ("1978", "Halloween.1978.txt", "junk", 10**4), ("1978", "sample.mkv", "sample", 2 * 10**7),
               ("2018", "Halloween.2018.nfo", "junk", 10**4), ("2018", "ad.png", "image", 2 * 10**6))

def t_mcux3_fix_d3_two_films(b):   # one card, two films: the header never claims a single year and the summary counts the films
    for w in (1280, 390):
        p = open_movies(b, H2, width=w); assert card(p, "Halloween").count() == 1; open_title(p, "Halloween")
        sub = p.inner_text("#drawer .dhead .sub"); assert sub.startswith("1978 and 2018 · 5 files"), sub
        s = p.inner_text("#drawer .dsum"); assert "2 films" in s, s
        assert "1978 · " not in sub and not p.errors
    three = H2 + halloween(("2021", "Halloween.2021.nfo", "junk", 10**4)); p = open_movies(b, three); open_title(p, "Halloween")
    assert p.inner_text("#drawer .dhead .sub").startswith("1978, 2018 and 2021 · 6 files") and "3 films" in p.inner_text("#drawer .dsum")
    many = H2 + halloween(("1981", "a.nfo", "junk", 10**4), ("2021", "b.nfo", "junk", 10**4), ("2022", "c.nfo", "junk", 10**4)); p = open_movies(b, many); open_title(p, "Halloween")
    assert p.inner_text("#drawer .dhead .sub").startswith("5 films · 8 files") and "5 films" in p.inner_text("#drawer .dsum"), p.inner_text("#drawer .dhead .sub")
    one = [f for f in H2 if f["year"] == "1978"]; p = open_movies(b, one); open_title(p, "Halloween")   # one film: as before
    assert p.inner_text("#drawer .dhead .sub").startswith("1978 · 3 files") and "film" not in p.inner_text("#drawer .dsum").lower(), p.inner_text("#drawer .dsum")
    mixed = one + halloween(("", "Halloween.mkv.nfo", "junk", 10**4)); p = open_movies(b, mixed); open_title(p, "Halloween")
    assert p.inner_text("#drawer .dhead .sub").startswith("1978 · 4 files"), "a file with no year does not make a second film"

def t_mcux3_fix_d3_ticks_per_file(b):   # the per-file logic is unchanged: ticking one film's files and moving them posts only those paths
    p = open_movies(b, H2); open_title(p, "Halloween"); p.click("#drawer .frow:has-text('Halloween.2018.nfo') input"); p.click("#drawer .foot .btn.primary")
    p.wait_for_selector("#modal.show"); assert "Move 1 files to Junk?" in p.inner_text("#modal") or "Move 1 file" in p.inner_text("#modal"), p.inner_text("#modal")
    p.click("#modal .btn.primary"); p.wait_for_timeout(300); assert posted("/api/quarantine")[-1]["paths"] == ["media/movies/Halloween (2018)/Halloween.2018.nfo"], posted("/api/quarantine")

def t_mcux3_fix_d12_empty_state(b):   # the empty state tells the truth: no items = "already has its own folder"; blocked films are named as such
    p = org(b, 1280, plan=[], undo=None); t = p.inner_text("#content"); assert "Every film already has its own folder" in t and "cannot be moved" not in t, t
    blocked = [film("g1", "Bond Collection", "Goldfinger (1964)", 4_000_000_000, blocked="Goldfinger (1964).mkv already exists there")]
    p = org(b, 1280, plan=blocked, undo=None); t = p.inner_text("#content")
    assert "1 film cannot be moved yet (see the reason on each)" in t and "Every film already has its own folder" not in t and "Nothing to organise" not in t, t
    assert p.locator(".org .opt input").is_disabled() and "already exists there" in t and "0 of 0" not in t and "No film can be moved yet" in t and not p.locator(".org .obar .btn.primary").is_visible(), t
    two = blocked + [film("g2", "Bond Collection", "Dr No (1962)", 4_000_000_000, blocked="Dr No (1962).mkv already exists there")]
    p = org(b, 390, plan=two, undo=None); assert "2 films cannot be moved yet (see the reason on each)" in p.inner_text("#content") and no_h_scroll(p)
    mixed = two[:1] + [film("g3", "Bond Collection", "Thunderball (1965)", 4_000_000_000)]; p = org(b, 1280, plan=mixed, undo=None); t = p.inner_text("#content")
    assert "1 film cannot be moved yet (see the reason on each)" in t and "1 of 1 films selected" not in t and "0 of 1 film" in t and p.locator(".org .obar .btn.primary").is_visible(), t
    left = [{"folder": "Bond Collection", "film": "Goldfinger 1964"}]   # the server also names a film the last move left alone in a shared folder: it is not "nothing to organise"
    p = org(b, 1280, plan=[], undo=None); p.plan["left"] = left; goto(p, "Settings"); goto(p, "Organise"); p.wait_for_selector(".org .empty:has-text('Goldfinger')"); t = p.inner_text("#content")
    assert "1 film is still in a shared folder" in t and "Goldfinger 1964 is the only film left in Bond Collection" in t and "Every film already has its own folder" not in t and "Nothing to organise" not in t, t
    assert not p.errors, p.errors

def t_mcux3_fix_d2_stale_run(b):   # the server refused the run (more is due than the dialog showed): the note stays on screen until dismissed
    note = "More files are now due for deletion than the dialog showed. Open Clean now again."
    p = clean_page(b, preview(deletes=0), run={"done": 0, "deleted": 0, "stale": True, "errors": [note]}); open_clean(p); p.click("#modal .btn.primary")
    p.wait_for_function("/Open Clean now again/.test(document.querySelector('#toast').innerText)"); assert note in toast(p) and p.get_attribute("#toast", "data-stay") == "1" and p.locator("#toast button[aria-label=Dismiss]").count() == 1, toast(p)
    p.wait_for_timeout(6500); assert p.locator("#toast.show").count() == 1, "a persistent toast does not time out"
    assert "moved to Junk" not in toast(p) and not p.errors, toast(p)
