"""Page tests of MCUX3-5 (R2): the title drawer: one-line reasons (spec 5), the duplicate keep radio, TV seasons, i of N with prev/next,
the footer and the phone layout. Run them with python tests/test_ui.py."""
from uifake import *

def mv(rel, size, cat, **kw):   # a Movies file of "Film X"
    return {"path": "media/movies/Film X (2020)/" + rel, "group": "Film X", "year": "2020", "folder": "Film X (2020)", "name": rel, "size": size, "cat": cat, **kw}
def tvx(rel, size, cat, group="Show S", **kw):
    return {"path": "media/tv/%s/%s" % (group, rel), "group": group, "year": "", "folder": rel.split("/")[0] if "/" in rel else "", "name": rel, "size": size, "cat": cat, **kw}
HOW = "720p or 1080p first, then the better source, then HEVC, then the smaller file"   # the Duplicates settings of the fake: dupGood [720, 1080], source, HEVC, smaller
Q1080, Q720 = "Film.X.2020.1080p.BluRay.x264.mkv", "Film.X.2020.720p.WEB-DL.x265.mkv"
SECTION5 = [   # (file, expected reason): one file of each case of spec 5
    (mv("thumbs.db", 4000, "junk"), "System leftover"), (mv("x.nfo", 10**6, "junk"), "Info file written by a downloader"),
    (mv("readme.txt", 10**6, "junk"), "Text file left by a downloader"), (mv("a.url", 300, "junk"), "Web link or shortcut left by a downloader"),
    (mv("b.torrent", 10**5, "junk"), "Torrent file left by a downloader"), (mv("c.exe", 10**6, "junk"), "Program file: Plex does not need it"),
    (mv("d.xyz", 10**6, "junk"), "File type you listed as junk (.xyz)"), (mv("ad.png", 2 * 10**6, "image"), "Picture that is not a poster, fanart or thumbnail"),
    (mv("sample.mkv", 2 * 10**7, "sample"), "Short preview video named sample"), (mv("Empty Dir", 0, "folder"), "Empty folder"),
    (mv("Deleted.mkv", 2 * 10**7, "extra"), "Video under 50 MB, such as a deleted scene. Never selected for you"),
    (mv("notes.docx", 10**5, "other"), "Not a video, subtitle or picture (.docx). Never selected for you"),
    (mv("Film.X.CD1.avi", 3 * 10**8, "parts"), "Part 1 of a film split into pieces"), (mv("Film.X.CD2.avi", 3 * 10**8, "parts"), "Part 2 of a film split into pieces"),
    (mv(Q1080, 19 * 10**8, "dup", dupkey="same film", best=True), "Suggested copy to keep: " + HOW + "."), (mv(Q720, 944 * 10**6, "dup", dupkey="same film", best=False), "Another copy of this film")]
SOME_TV = [tvx("S01/readme.txt", 10, "junk", "Show A")]

def card(p, title): return p.locator(".poster:has(.ptitle:text-is('%s'))" % title)
def picked(p): return sorted(p.evaluate("[...picked]"))
def open_movies(b, movies, width=1280, **kw):
    p = open_page(b, width, tv=kw.pop("tv", SOME_TV), movies=movies, **kw); goto(p, "Movies"); p.wait_for_selector(".poster"); return p
def open_title(p, title):
    card(p, title).locator(".open").click(); p.wait_for_selector("#drawer.show"); p.wait_for_timeout(280)   # the slide-in
def row_by_id(p, path): return p.locator("#drawer [data-id='%s']" % path)
def reasons(p): return dict(p.evaluate("[...document.querySelectorAll('#drawer .frow,#drawer .copy:not(.both)')].map(r=>[r.dataset.id,r.querySelector('.why').innerText])"))

def t_mcux3_5_ac1(b):   # each row's second line is the spec 5 string, to the letter
    p = open_movies(b, [f for f, _ in SECTION5]); open_title(p, "Film X"); got = reasons(p)
    want = {f["path"]: r for f, r in SECTION5}; assert set(got) == set(want), set(want) ^ set(got)
    bad = {k.split("/")[-1]: (got[k], want[k]) for k in want if got[k] != want[k]}; assert not bad, bad
    for f, r in SECTION5:   # the file rows show name then reason on two lines
        if f["cat"] != "dup": assert row_by_id(p, f["path"]).locator(".nm").inner_text().split("\n")[:2] == [f["name"], r], (f["name"], row_by_id(p, f["path"]).locator(".nm").inner_text())
    out = p.evaluate("""()=>{const m=(name,cat,o={})=>reasonFor({name,cat,size:1,lib:'tv',...o}); return [m('.DS_Store','junk'),m('Season 1/desktop.ini','junk'),m('a/b.db','junk'),m('x.ico','junk'),m('a.website','junk'),m('b.lnk','junk'),m('c.scr','junk'),m('d.bat','junk'),
      m('Film.mkv','parts'),m('Show S01E04.mkv','dup',{dupkey:'S01E04',best:false}),m('Film.mkv','junked',{junked:'2026-12-01'}),m('x.nfo','dup',{lib:'movies',best:false})]}""")
    assert out == ["System leftover", "System leftover", "System leftover", "System leftover", "Web link or shortcut left by a downloader", "Web link or shortcut left by a downloader",
                   "Program file: Plex does not need it", "Program file: Plex does not need it", "Part of a film split into pieces", "Another copy of S01E04", "Moved to Junk on 2026-12-01", "Another copy of this film"], out
    assert not p.errors, p.errors

def t_mcux3_5_ac2(b):   # the drawer starts from the card: ticked card = safe files ticked; unticking a file there makes the card mixed
    film = [mv("a.nfo", 10**6, "junk"), mv("b.txt", 10**6, "junk"), mv("c.png", 10**6, "image"), mv("Deleted.mkv", 2 * 10**7, "extra")]
    p = open_movies(b, film); c = card(p, "Film X"); cb = c.locator(".pick input")
    open_title(p, "Film X"); assert picked(p) == [] and not p.locator("#drawer input:checked").count(), picked(p)   # an unticked card: nothing ticked
    t = p.inner_text("#drawer .dsum"); assert "3 safe files, 3 MB" in t and "Ticked, because" not in t, t
    p.keyboard.press("Escape"); p.wait_for_timeout(200); cb.click(); open_title(p, "Film X")   # a ticked card
    t = p.inner_text("#drawer .dsum"); assert "3 safe files, 3 MB" in t and "Ticked, because this title is selected" in t, t
    assert p.locator("#drawer .frow input:checked").count() == 3 and p.locator("#drawer .frow:has-text('Deleted.mkv') input").is_checked() is False
    assert cb.is_checked()
    row_by_id(p, film[0]["path"]).locator("input").click()   # untick one file in the drawer
    assert picked(p) == sorted(f["path"] for f in film[1:3]), picked(p)
    assert cb.evaluate("e=>e.indeterminate") and "2 selected" in c.inner_text(), c.inner_text()   # the card behind turns to mixed
    row_by_id(p, film[3]["path"]).locator("input").click()   # a risky file the owner chose
    assert picked(p) == sorted(f["path"] for f in film[1:]) and p.inner_text("#drawer .foot p").startswith("3 selected here"), p.inner_text("#drawer .foot")
    assert "SAFE" in p.inner_text("#drawer section.sect:has-text('Junk files') h3") and "YOU CHOOSE" in p.inner_text("#drawer section.sect:has-text('Extras') h3")
    assert p.locator("#drawer section.sect:has-text('Extras') h3 input").count() == 0   # no section tick on a risky section
    p.locator("#drawer section.sect:has-text('Junk files') h3 input").click()   # the section tick: its safe files
    assert picked(p) == sorted([film[2]["path"], film[3]["path"], film[0]["path"], film[1]["path"]]), picked(p)
    p.locator("#drawer section.sect:has-text('Junk files') h3 input").click(); assert picked(p) == sorted([film[2]["path"], film[3]["path"]]), picked(p)
    assert not p.errors, p.errors

def pair():
    return [mv(Q1080, 19 * 10**8, "dup", dupkey="same film", best=True), mv(Q720, 944 * 10**6, "dup", dupkey="same film", best=False)]
def t_mcux3_5_ac3(b):   # the duplicate pair is one radio group; "Keep both (decide later)" is the default
    d = pair(); p = open_movies(b, d + [mv("x.nfo", 10**6, "junk")]); open_title(p, "Film X")
    r = p.locator("#drawer input[type=radio]"); assert r.count() == 3
    cards = p.locator("#drawer .copy:not(.both)"); assert cards.count() == 2
    assert cards.nth(0).locator(".q").inner_text() == "1080p BluRay x264" and cards.nth(1).locator(".q").inner_text() == "720p WEB-DL x265"
    assert "Suggested" in cards.nth(0).inner_text() and "Suggested" not in cards.nth(1).inner_text()
    assert p.locator("#drawer label:has-text('Keep both (decide later)') input").is_checked() and picked(p) == []
    best, other = row_by_id(p, d[0]["path"]), row_by_id(p, d[1]["path"])
    best.locator("input").check(); assert picked(p) == [d[1]["path"]], picked(p)   # keep the 1080p: only the 720p is selected
    assert best.locator(".verdict").inner_text() == "Keep this copy · 1.9 GB" and other.locator(".verdict").inner_text() == "Moves to Junk · 944 MB", (best.inner_text(), other.inner_text())
    assert best.locator("input").is_checked() and not p.locator("#drawer label:has-text('Keep both (decide later)') input").is_checked()
    assert p.evaluate("SEL.stateOf(new Map(viewGroups()).get('Film X'))") == "mixed"   # a risky file was chosen
    p.locator("#drawer label:has-text('Keep both (decide later)') input").check(); assert picked(p) == [], picked(p)
    other.locator("input").check(); assert picked(p) == [d[0]["path"]], picked(p)   # keep the 720p instead
    assert other.locator(".verdict").inner_text() == "Keep this copy · 944 MB" and best.locator(".verdict").inner_text() == "Moves to Junk · 1.9 GB"
    n = len(posted("/api/ignore")); p.click("#drawer button:text-is('Keep both, never show again')"); p.wait_for_timeout(300)
    got = posted("/api/ignore"); assert len(got) == n + 1 and got[-1] == {"lib": "movies", "paths": [d[0]["path"], d[1]["path"]]}, got
    assert not p.errors, p.errors

def titles24(): return [{"path": "media/movies/T%02d/a.nfo" % i, "group": "T%02d" % i, "year": "", "folder": "T%02d" % i, "name": "a.nfo", "size": 10**6, "cat": "junk"} for i in range(1, 25)]
def pos(p): return p.inner_text("#drawer .dpos").strip()
def t_mcux3_5_ac4(b):   # "i of N", prev/next over the view order, disabled at the ends, 44 px or more
    for w in (1280, 390):
        p = open_movies(b, titles24(), width=w); open_title(p, "T03")
        assert pos(p) == "3 of 24" and "T03" in p.inner_text("#drawer .hero h2")
        for sel in ("#drawer .dprev", "#drawer .dnext", "#drawer .close"):
            bb = p.locator(sel).bounding_box(); assert bb["width"] >= 43.5 and bb["height"] >= 43.5, (w, sel, bb)
        p.click("#drawer .dnext"); assert pos(p) == "4 of 24" and "T04" in p.inner_text("#drawer .hero h2") and p.locator("#drawer.show").count() == 1
        assert p.evaluate("document.activeElement.classList.contains('dnext')"), "focus stays on the button that was pressed"
        p.click("#drawer .dprev"); p.click("#drawer .dprev"); assert pos(p) == "2 of 24" and "T02" in p.inner_text("#drawer .hero h2")
        p.click("#drawer .dprev"); assert pos(p) == "1 of 24" and p.locator("#drawer .dprev").is_disabled() and not p.locator("#drawer .dnext").is_disabled()
        p.keyboard.press("Escape"); p.wait_for_timeout(250); open_title(p, "T24"); assert pos(p) == "24 of 24" and p.locator("#drawer .dnext").is_disabled() and not p.locator("#drawer .dprev").is_disabled()
        p.click("#drawer .dprev"); assert "T23" in p.inner_text("#drawer .hero h2")
        assert not p.errors, p.errors
    p = open_movies(b, titles24()); p.keyboard.press("Escape"); p.fill("#q", "t1"); p.wait_for_timeout(200)   # the order follows search: T10..T19
    view = p.evaluate("viewGroups().map(x=>x[0])"); assert view == ["T%d" % i for i in range(10, 20)], view
    open_title(p, "T12"); assert pos(p) == "3 of 10"
    seen = []
    for _ in range(7): p.click("#drawer .dnext"); seen.append(p.inner_text("#drawer .hero h2").split("\n")[0].strip())
    assert seen == ["T%d" % i for i in range(13, 20)] and p.locator("#drawer .dnext").is_disabled() and pos(p) == "10 of 10", seen

def tv_show():
    d = pair()
    return ([tvx("Season 1/a.nfo", 10**6, "junk"), tvx("Season 1/b.txt", 10**6, "junk"), tvx("Season 1/c.png", 10**6, "image"), tvx("Season 2/sample.mkv", 27 * 10**6, "sample"),
             tvx("Season 2/Show.S02E04.1080p.BluRay.x264.mkv", 19 * 10**8, "dup", dupkey="S02E04", best=True), tvx("Season 2/Show.S02E04.720p.WEB-DL.x265.mkv", 944 * 10**6, "dup", dupkey="S02E04", best=False),
             tvx("notes.nfo", 10**6, "junk")])
def seasons(p): return p.evaluate("[...document.querySelectorAll('#drawer .season')].map(s=>{const t=s.querySelector('.stog');return [s.querySelector('.stog b').innerText,s.querySelector('.stog small').innerText,t.getAttribute('aria-expanded')]})")
def t_mcux3_5_ac5(b):   # TV files group under seasons; the season tick and Tick all safe select safe files only
    tv = tv_show(); p = open_page(b, 1280, tv=tv); open_title(p, "Show S")
    got = seasons(p); assert [g[0] for g in got] == ["Season 1", "Season 2", "Other files"], got
    assert got[0][1] == "3 files · 3 MB · 3 safe" and got[1][1] == "3 files · 2.9 GB · 1 safe · 2 need your choice" and got[2][1] == "1 file · 1 MB · 1 safe", got
    assert "5 safe files in 2 seasons" in p.inner_text("#drawer .dsum"), p.inner_text("#drawer .dsum")
    p.click("#drawer button:text-is('Expand all')"); assert [g[2] for g in seasons(p)] == ["true"] * 3 and p.locator("#drawer .season .inner:visible").count() == 3
    p.click("#drawer button:text-is('Collapse all')"); assert [g[2] for g in seasons(p)] == ["false"] * 3 and p.locator("#drawer .season .inner:visible").count() == 0
    p.locator("#drawer .season >> nth=1").locator(".stog").click(); assert [g[2] for g in seasons(p)] == ["false", "true", "false"]
    s2 = p.locator("#drawer .season >> nth=1")
    s2.locator(".stick").click()   # the season tick: its safe files only
    assert picked(p) == [tv[3]["path"]], picked(p); assert not s2.locator(".stick").evaluate("e=>e.indeterminate")
    s2.locator(".stick").click(); assert picked(p) == []
    p.locator("#drawer .season >> nth=0").locator(".stick").click(); assert picked(p) == sorted(f["path"] for f in tv[:3]), picked(p)
    assert p.locator("#drawer .season >> nth=0").locator(".stick").is_checked()
    p.click("#drawer button:text-is('Tick all safe')"); safe = sorted(f["path"] for f in tv if f["cat"] in ("junk", "image", "sample")); assert picked(p) == safe, picked(p)
    assert p.evaluate("SEL.stateOf(new Map(viewGroups()).get('Show S'))") == "ticked"   # every safe file, no risky file
    assert s2.locator("input[type=radio]").count() == 3 and s2.locator(".copy:not(.both)").count() == 2 and "Episode 4" in s2.inner_text()
    assert p.locator("#drawer .season >> nth=1").locator("label:has-text('Keep both (decide later)') input").is_checked()
    assert not p.errors, p.errors

def t_mcux3_5_ac6(b):   # footer, the same calls as 1.1.1, the phone sheet, focus trapped and given back
    film = [mv("a.nfo", 10**6, "junk"), mv("b.txt", 10**6, "junk"), mv("Deleted.mkv", 2 * 10**7, "extra")]
    p = open_movies(b, film); card(p, "Film X").locator(".pick input").click(); open_title(p, "Film X")
    assert p.inner_text("#drawer .foot p").startswith("2 selected here") and p.locator("#drawer .foot button:text-is('Keep')").count() == 1
    mb = p.locator("#drawer .foot button.primary"); assert mb.inner_text().strip() == "Move 2 to Junk"
    mb.click(); p.wait_for_selector("#modal.show"); assert "Move 2 files to Junk?" in p.inner_text("#modal")
    p.click("#modal button:text-is('Move to Junk')"); p.wait_for_timeout(300)
    assert posted("/api/quarantine")[-1] == {"lib": "movies", "paths": [film[0]["path"], film[1]["path"]]}, posted("/api/quarantine")
    p = open_movies(b, film); card(p, "Film X").locator(".pick input").click(); open_title(p, "Film X")
    p.click("#drawer .foot button:text-is('Keep')"); p.wait_for_timeout(300)
    assert posted("/api/ignore")[-1] == {"lib": "movies", "paths": [film[0]["path"], film[1]["path"]]}, posted("/api/ignore")
    p = open_movies(b, film); open_title(p, "Film X"); assert p.locator("#drawer .foot button.primary").is_disabled() and p.inner_text("#drawer .foot p").startswith("0 selected here")
    # the phone: a full-width sheet, no sideways scroll, big targets
    m = film + [mv(Q1080, 19 * 10**8, "dup", dupkey="same film", best=True), mv(Q720, 944 * 10**6, "dup", dupkey="same film", best=False), mv("Film.X.CD1.avi", 3 * 10**8, "parts"), mv("Film.X.CD2.avi", 3 * 10**8, "parts")]
    p = open_movies(b, m, width=390); open_title(p, "Film X")
    bb = p.locator("#drawer").bounding_box(); assert abs(bb["x"]) < 1 and abs(bb["width"] - 390) < 1.5, bb
    assert no_h_scroll(p) and not p.evaluate("(()=>{const d=document.querySelector('#drawer');return d.scrollWidth>d.clientWidth+1||document.querySelector('#drawer .body').scrollWidth>document.querySelector('#drawer .body').clientWidth+1})()")
    assert not small_hits(p), small_hits(p); assert not short_controls(p), short_controls(p)
    # focus: Tab and Shift+Tab never leave the drawer; closing gives focus back to the card
    for key in ["Tab"] * 40 + ["Shift+Tab"] * 3:
        p.keyboard.press(key); assert p.evaluate("!!document.activeElement.closest('#drawer')"), (key, p.evaluate("document.activeElement.outerHTML.slice(0,80)"))
    p.keyboard.press("Escape"); p.wait_for_timeout(250)
    assert p.evaluate("!!document.activeElement.closest('.poster')&&document.activeElement.closest('.poster').dataset.group==='Film X'"), p.evaluate("document.activeElement.outerHTML.slice(0,100)")
    open_title(p, "Film X"); p.click("#drawer .close"); p.wait_for_timeout(250)
    assert p.evaluate("!!document.activeElement.closest('.poster')"), "the X gives focus back to the card"
    p = open_movies(b, film); open_title(p, "Film X"); p.locator("#drawer .frow input >> nth=0").focus(); p.keyboard.press("Space")   # a tick keeps the focus where it was
    assert picked(p) == [film[0]["path"]] and p.evaluate("document.activeElement.type==='checkbox'&&!!document.activeElement.closest('.frow')"), picked(p)
    assert not p.errors, p.errors

def t_mcux3_5_parts_and_junk(b):   # the 1.1.1 Join button and text stay; Junk files show in the drawer with Restore
    m = [mv("Film.X.CD1.avi", 3 * 10**8, "parts"), mv("Film.X.CD2.avi", 3 * 10**8, "parts")]
    p = open_movies(b, m); open_title(p, "Film X")
    assert p.locator("#drawer button:text-is('Join these 2 parts into one file')").count() == 1 and "Joins without re-encoding, checks the length, then moves the parts to Junk. Takes a few minutes for a big film." in p.inner_text("#drawer")
    p.route("**/api/jobs", lambda r: r.fulfill(json=[{"status": "done", "msg": "joined", "progress": 100}]))   # the fake has no job list
    p.click("#drawer button:text-is('Join these 2 parts into one file')"); p.wait_for_timeout(300); assert posted("/api/join")[-1] == {"lib": "movies", "paths": [f["path"] for f in m]}, posted("/api/join")
    j = [{"path": "media/movies/Old Film/old.nfo", "lib": "movies", "group": "Old Film", "year": "", "folder": "Old Film", "name": "old.nfo", "size": 10**6, "cat": "junked"}]
    p = open_page(b, 1280, junk=j); goto(p, "Junk"); p.wait_for_selector(".poster"); open_title(p, "Old Film")
    assert p.locator("#drawer .frow").count() == 1 and "old.nfo" in p.inner_text("#drawer .frow"), p.inner_text("#drawer")
    p.locator("#drawer .frow input").click(); assert p.inner_text("#drawer .foot p").startswith("1 selected here") and p.locator("#drawer .foot button.primary").inner_text().strip() == "Restore 1"
    p.click("#drawer .foot button.primary"); p.wait_for_timeout(300); assert posted("/api/restore")[-1] == {"paths": ["media/movies/Old Film/old.nfo"]}, posted("/api/restore")
    assert not p.errors, p.errors

# ---- fix round after the independent review of 3f3a256 ----
def mg(group, rel, size, cat, **kw):   # a Movies file of a title card "group" (several films may share one card)
    return {"path": "media/movies/%s/%s" % (group, rel), "group": group, "year": "", "folder": group, "name": rel, "size": size, "cat": cat, **kw}
def dune():   # two films of the same title (1984, 2021), each with a pair: the server gives every one dupkey "same film"
    return [mg("Dune", "Dune.1984.1080p.BluRay.x264.mkv", 19 * 10**8, "dup", dupkey="same film", best=True), mg("Dune", "Dune.1984.720p.WEB-DL.x265.mkv", 9 * 10**8, "dup", dupkey="same film", best=False),
            mg("Dune", "Dune.2021.2160p.BluRay.x265.mkv", 4 * 10**9, "dup", dupkey="same film", best=True), mg("Dune", "Dune.2021.720p.WEB-DL.x264.mkv", 12 * 10**8, "dup", dupkey="same film", best=False)]
def t_mcux3_5_f1_two_films_one_card(b):   # one radio group is exactly one film: choosing a copy never selects the other film's files
    d = dune(); p = open_movies(b, d); open_title(p, "Dune")
    g = p.locator("#drawer [role=radiogroup]"); assert g.count() == 2 and p.locator("#drawer .copy:not(.both)").count() == 4, g.count()
    labels = [g.nth(i).get_attribute("aria-label") for i in range(2)]; assert all(labels) and labels[0] != labels[1] and "1984" in labels[0] and "2021" in labels[1], labels
    assert "1984" in p.inner_text("#drawer section.sect:has-text('Duplicates')") and "2021" in p.inner_text("#drawer section.sect:has-text('Duplicates')")
    row_by_id(p, d[0]["path"]).locator("input").check(); assert picked(p) == [d[1]["path"]], picked(p)   # keep the 1984 1080p: only the 1984 720p moves
    row_by_id(p, d[3]["path"]).locator("input").check(); assert picked(p) == sorted([d[1]["path"], d[2]["path"]]), picked(p)   # keep the 2021 720p: the 2021 2160p moves, the 1984 choice stands
    assert row_by_id(p, d[0]["path"]).locator(".verdict").inner_text().startswith("Keep this copy") and row_by_id(p, d[2]["path"]).locator(".verdict").inner_text().startswith("Moves to Junk")
    p.locator("#drawer [role=radiogroup] >> nth=0").locator("label:has-text('Keep both') input").check(); assert picked(p) == [d[2]["path"]], picked(p)
    p.click("#drawer button:text-is('Keep both, never show again') >> nth=1"); p.wait_for_timeout(300)
    assert posted("/api/ignore")[-1] == {"lib": "movies", "paths": [d[2]["path"], d[3]["path"]]}, posted("/api/ignore")   # only that film's two copies
    odd = [mg("Odd", "1080p.mkv", 19 * 10**8, "dup", dupkey="same film", best=True), mg("Odd", "720p.mkv", 9 * 10**8, "dup", dupkey="same film", best=False)]   # no title in the names: not shown to be one film
    p = open_movies(b, odd); open_title(p, "Odd"); assert p.locator("#drawer input[type=radio]").count() == 0 and p.locator("#drawer .frow").count() == 2
    p.locator("#drawer .frow input >> nth=0").check(); assert picked(p) == [odd[0]["path"]], picked(p)   # plain per-file ticks
    assert not p.errors, p.errors

def t_mcux3_5_f2_destructive(b):   # the paths that move files
    d = pair(); p = open_movies(b, d); open_title(p, "Film X")
    assert p.locator("#drawer .foot button.primary").is_disabled() and p.inner_text("#drawer .foot p").startswith("0 selected here")   # Keep both by default: nothing to move
    row_by_id(p, d[0]["path"]).locator("input").check(); mb = p.locator("#drawer .foot button.primary"); assert mb.inner_text().strip() == "Move 1 to Junk"
    mb.click(); p.wait_for_selector("#modal.show"); p.keyboard.press("Escape"); p.wait_for_timeout(150)   # Esc closes the confirm alone, the drawer and the choice stay
    assert not p.locator("#modal.show").count() and p.locator("#drawer.show").count() == 1 and picked(p) == [d[1]["path"]] and p.evaluate("openGroup") == "Film X"
    p.locator("#drawer label:has-text('Keep both (decide later)') input").check()
    n, m = len(posted("/api/quarantine")), len(posted("/api/ignore")); assert p.locator("#drawer .foot button.primary").is_disabled() and picked(p) == []
    p.wait_for_timeout(200); assert len(posted("/api/quarantine")) == n and len(posted("/api/ignore")) == m   # Keep both posts nothing
    row_by_id(p, d[0]["path"]).locator("input").check(); p.click("#drawer .foot button.primary"); p.wait_for_selector("#modal.show")
    assert "Move 1 files to Junk?" in p.inner_text("#modal"); p.click("#modal button:text-is('Move to Junk')"); p.wait_for_timeout(400)
    assert posted("/api/quarantine")[-1] == {"lib": "movies", "paths": [d[1]["path"]]}, posted("/api/quarantine")   # exactly the other copy
    assert not p.locator("#drawer.show").count() and p.evaluate("openGroup") is None and not p.errors, p.errors   # the title is gone: the drawer closed cleanly
    film = [mv("a.nfo", 10**6, "junk"), mv("b.txt", 10**6, "junk")]
    p = open_movies(b, film); card(p, "Film X").locator(".pick input").click(); open_title(p, "Film X"); p.click("#drawer .foot button:text-is('Keep')"); p.wait_for_timeout(400)
    assert not p.locator("#drawer.show").count() and p.evaluate("openGroup") is None and not p.errors, p.errors
    # a risky file picked inside a collapsed season stays counted, and its season says so
    tv = tv_show() + [tvx("Season 3/Extras.mkv", 20 * 10**6, "extra"), tvx("Season 3/e.nfo", 10**6, "junk")]
    p = open_page(b, 1280, tv=tv); open_title(p, "Show S"); p.click("#drawer button:text-is('Expand all')")
    p.locator("#drawer .frow:has-text('Extras.mkv') input").check(); p.click("#drawer button:text-is('Collapse all')")
    assert picked(p) == [tv[-2]["path"]] and p.inner_text("#drawer .foot p").startswith("1 selected here")
    s3 = p.locator("#drawer .season >> nth=2"); assert "1 selected" in s3.locator(".stog small").inner_text(), s3.inner_text()
    p.keyboard.press("Escape"); p.wait_for_timeout(250); open_title(p, "Show S")   # reopened: the season holding the choice opens by itself
    assert [g[0] for g in seasons(p)][2] == "Season 3" and seasons(p)[2][2] == "true" and "1 selected" in seasons(p)[2][1], seasons(p)
    assert not p.errors, p.errors

def t_mcux3_5_f3_never_selected_only_when_risky(b):   # "Never selected for you" is true only while the category is not low risk in Settings
    st = fresh()["settings"]; st["low"]["extra"] = True; st["low"]["other"] = True
    film = [mv("Deleted.mkv", 2 * 10**7, "extra"), mv("notes.docx", 10**5, "other")]
    p = open_movies(b, film, settings=st); open_title(p, "Film X"); got = reasons(p)
    assert got[film[0]["path"]] == "Video under 50 MB, such as a deleted scene" and got[film[1]["path"]] == "Not a video, subtitle or picture (.docx)", got
    assert "SAFE" in p.inner_text("#drawer section.sect:has-text('Extras') h3")

def t_mcux3_5_f9_f10_names(b):   # accessible names: Close, the pair's radio group, the footer status
    p = open_movies(b, pair()); open_title(p, "Film X")
    assert p.get_attribute("#drawer .close", "aria-label") == "Close" and p.locator("#drawer button:text-is('Close')").count() == 1
    assert p.get_attribute("#drawer .foot p", "role") == "status" and p.locator("#drawer [role=radiogroup][aria-label]").count() == 1
    assert "stop showing" in (p.get_attribute("#drawer .foot button:text-is('Keep')", "title") or "").lower()
