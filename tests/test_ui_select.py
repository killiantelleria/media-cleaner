"""Page tests of MCUX3-3 (R1): the poster card shared by Movies and TV shows, nothing pre-ticked, the "Select all safe" strip,
the tick model through SEL and the sticky action bar. Run them with python tests/test_ui.py."""
import re, statistics
from uifake import *

def fl(lib, g, rel, size, cat, **kw):
    folder = rel.split("/")[0] if "/" in rel else ""
    return {"path": "media/%s/%s/%s" % (lib, g, rel), "group": g, "year": "", "folder": folder, "name": rel, "size": size, "cat": cat, **kw}
def tvf(g, rel, size, cat, **kw): return fl("tv", g, rel, size, cat, **kw)
def msz(n): return "%d MB" % round(n / 1e6) if n >= 1e6 else "under 1 MB"
def card(p, title): return p.locator(".poster:has(.ptitle:text-is('%s'))" % title)
def tick(p, title): card(p, title).locator(".pick input").click()
def picked(p): return sorted(p.evaluate("[...picked]"))
def bar_visible(p): return p.locator("#bar").is_visible()

ALPHA = [tvf("Alpha", "S01/readme.txt", 4 * 10**6, "junk"), tvf("Alpha", "S01/ad.png", 3 * 10**6, "image"), tvf("Alpha", "S02/Deleted.mkv", 2 * 10**7, "extra")]
BETA = [tvf("Beta", "S0%d/x.nfo" % i, 2 * 10**6, "junk") for i in (1, 2, 3)]
GAMMA = [tvf("Gamma", "S01/Gamma.avi", 1.2 * 10**9, "other"), tvf("Gamma", "S01/Gamma.extra.mkv", 2 * 10**7, "extra")]
DELTA = [tvf("Delta", "S01/y.nfo", 5 * 10**6, "junk")]
LIB = ALPHA + BETA + GAMMA + DELTA
def safe_titles(n, size=(4 * 10**6, 3 * 10**6)):
    return [tvf("T%02d" % i, "S01/%s" % nm, s, c) for i in range(1, n + 1) for nm, s, c in (("a.txt", size[0], "junk"), ("b.png", size[1], "image"))]
MANY = safe_titles(9) + [tvf("Zed", "S01/Zed.avi", 10**9, "other")]
def paths(lst, titles): return sorted(f["path"] for f in lst if f["group"] in titles)

def t_mcux3_3_ac1(b):   # nothing is ticked on open; the strip says what is safe; the bar is hidden; no strip without safe files
    for lib, label in (("tv", "TV shows"), ("movies", "Movies")):
        mv = [fl("movies", "Film One", "Film One.txt", 4 * 10**6, "junk"), fl("movies", "Film One", "Film One.png", 3 * 10**6, "image"), fl("movies", "Film Two", "Film Two.nfo", 5 * 10**6, "junk"), fl("movies", "Film Three", "Film Three.avi", 10**9, "other")]
        p = open_page(b, 1280, tv=LIB, movies=mv)
        if lib == "movies": goto(p, "Movies"); p.wait_for_selector(".poster")
        s, t, f, size = (3, 4, 6, msz(18 * 10**6)) if lib == "tv" else (2, 3, 3, msz(12 * 10**6))
        assert picked(p) == [] and not bar_visible(p), (lib, picked(p))
        assert p.inner_text("#strip b").strip() == "Safe junk in %d of %d titles: %d files, %s" % (s, t, f, size), p.inner_text("#strip")
        assert p.locator("#strip button:text-is('Select all safe (%d)')" % s).count() == 1
        assert not p.errors, p.errors
    p = open_page(b, 1280, tv=GAMMA + [tvf("Zed", "S01/z.avi", 10**9, "other")])   # only risky files: no strip
    assert not p.locator("#strip button").count() and p.locator("#strip").inner_text().strip() == "" and not bar_visible(p)

def t_mcux3_3_ac2(b):   # a card tick selects the safe files only; the card shows checked and the teal frame; untick removes all, risky included
    p = open_page(b, 1280, tv=LIB); c = card(p, "Alpha"); safe_ids = paths(ALPHA, "Alpha")[:2]; risky = [f["path"] for f in ALPHA if f["cat"] == "extra"][0]
    assert not c.locator(".pick input").is_checked()
    c.locator(".pick input").click()
    assert picked(p) == sorted(f["path"] for f in ALPHA if f["cat"] != "extra"), picked(p)
    assert c.locator(".pick input").is_checked() and "sel" in c.get_attribute("class") and p.evaluate("SEL.stateOf(new Map(viewGroups()).get('Alpha'))") == "ticked"
    probe = "(()=>{const s=document.createElement('i');s.style.color='var(--accent)';document.body.append(s);const c=getComputedStyle(s).color;s.remove();return c})()"
    p.wait_for_timeout(300)   # the border colour fades in
    assert c.evaluate("e=>getComputedStyle(e).borderTopColor") == p.evaluate(probe), "teal frame"
    assert bar_visible(p)   # the bar shows with a selection
    p.evaluate("SEL.add(['%s']); render()" % risky)   # the risky file chosen elsewhere (the drawer)
    assert p.evaluate("SEL.stateOf(new Map(viewGroups()).get('Alpha'))") == "mixed" and c.locator(".pick input").evaluate("e=>e.indeterminate") and "3 selected" in c.inner_text()
    c.locator(".pick input").click()
    assert picked(p) == [] and "sel" not in c.get_attribute("class") and not bar_visible(p)
    assert not p.errors, p.errors

def t_mcux3_3_ac3(b):   # a title with only risky files: no tick, a Review pill that opens the drawer, "N need your choice" in the warning colour
    p = open_page(b, 1280, tv=LIB); g = card(p, "Gamma")
    assert g.locator("input[type=checkbox]").count() == 0 and g.locator("button.reviewpill").inner_text().strip() == "Review"
    assert "2 need your choice" in g.inner_text() and "1 need your choice" in card(p, "Alpha").inner_text() and "need your choice" not in card(p, "Beta").inner_text()
    col = [int(x) for x in re.findall(r"\d+", g.locator(".pmeta.w").evaluate("e=>getComputedStyle(e).color"))[:3]]
    assert col[0] > 200 and col[1] > 140 and col[2] < 120, col   # the amber warning tone of the kNAS dark theme (readable on the fade)
    g.locator("button.reviewpill").click(); p.wait_for_selector("#drawer.show"); assert "Gamma" in p.inner_text("#drawer .hero h2")
    assert picked(p) == []

def t_mcux3_3_ac4(b):   # the bar with 7 titles ticked, Clear, and Select all M becoming All M selected
    p = open_page(b, 1280, tv=MANY); assert not bar_visible(p)
    for i in range(1, 8): tick(p, "T%02d" % i)
    assert bar_visible(p) and p.inner_text("#bar b") == "7 selected", p.inner_text("#bar")
    assert "14 files · 49 MB safe junk" in p.inner_text("#bar"), p.inner_text("#bar")
    assert p.locator("#bar button:text-is('Select all 9')").count() == 1 and p.locator("#bar button[aria-label='Clear selection']").count() == 1
    assert p.locator("#bar button:text-is('Keep')").count() == 1 and p.locator("#bar button.primary").inner_text().strip() == "Move 14 files to Junk"
    p.click("#bar button[aria-label='Clear selection']"); assert picked(p) == [] and not bar_visible(p) and p.locator(".poster input:checked").count() == 0
    for i in range(1, 8): tick(p, "T%02d" % i)
    p.click("#bar button:text-is('Select all 9')")
    assert picked(p) == paths(MANY, ["T%02d" % i for i in range(1, 10)]) and p.inner_text("#bar b") == "9 selected", picked(p)
    assert p.locator("#bar button:text-is('All 9 selected')").count() == 1 and "Zed" not in str(picked(p))
    assert p.locator(".poster input:checked").count() == 9

def t_mcux3_3_ac5(b):   # Move F files to Junk and Keep post what 1.1.1 posted
    p = open_page(b, 1280, tv=MANY); want = paths(MANY, ["T%02d" % i for i in range(1, 8)])
    for i in range(1, 8): tick(p, "T%02d" % i)
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); assert "Move 14 files to Junk?" in p.inner_text("#modal")
    p.click("#modal button:text-is('Move to Junk')")
    for _ in range(40):
        if posted("/api/quarantine"): break
        p.wait_for_timeout(100)
    body = posted("/api/quarantine"); assert len(body) == 1 and set(body[0]) == {"lib", "paths"} and body[0]["lib"] == "tv" and sorted(body[0]["paths"]) == want, body
    p = open_page(b, 1280, tv=MANY)
    for i in (1, 2): tick(p, "T%02d" % i)
    p.click("#bar button:text-is('Keep')")
    for _ in range(40):
        if posted("/api/ignore"): break
        p.wait_for_timeout(100)
    body = posted("/api/ignore"); assert len(body) == 1 and body[0]["lib"] == "tv" and sorted(body[0]["paths"]) == paths(MANY, ["T01", "T02"]), body

def jf(g, rel, size=2 * 10**6): return {**fl("tv", g, rel, size, "junked"), "lib": "tv"}
JUNK = [jf("Show A", "S01/old.nfo"), jf("Show A", "S01/a.txt"), jf("Show A", "S02/b.nfo"), jf("Show B", "S01/c.nfo"), jf("Show B", "S01/d.nfo")]
def t_mcux3_3_ac6(b):   # Junk: a card tick selects every file; Restore F files; Delete all junk (N files)... sits apart
    p = open_page(b, 1280, junk=JUNK); goto(p, "Junk"); p.wait_for_selector(".poster")
    assert picked(p) == [] and not bar_visible(p)
    tick(p, "Show A"); assert picked(p) == sorted("junk:" + f["path"] for f in JUNK if f["group"] == "Show A") and card(p, "Show A").locator(".pick input").is_checked()
    assert p.inner_text("#bar b") == "1 selected" and p.locator("#bar button.primary").inner_text().strip() == "Restore 3 files"
    assert p.locator("#bar button:text-is('Delete all junk (5 files)...')").count() == 1 and p.locator("#bar button:text-is('Keep')").count() == 0 and p.locator("#bar button:has-text('Move')").count() == 0
    p.click("#bar button.primary")
    for _ in range(40):
        if posted("/api/restore"): break
        p.wait_for_timeout(100)
    assert [sorted(x["paths"]) for x in posted("/api/restore")] == [paths(JUNK, ["Show A"])], posted("/api/restore")

def t_mcux3_3_junk_delete_all(b):   # the button says it deletes ALL of Junk (whole-Junk count, not the selection), is set apart, and posts every listed path
    p = open_page(b, 1280, junk=JUNK); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Show B")   # 1 of 2 titles, 2 of 5 files
    d = p.locator("#bar button.danger"); assert d.inner_text().strip() == "Delete all junk (5 files)...", d.inner_text()
    assert d.get_attribute("title") == "Deletes everything in Junk, not only the titles you ticked" and p.locator("#bar button.primary").inner_text().strip() == "Restore 2 files"
    a, r = d.bounding_box(), p.locator("#bar button.primary").bounding_box(); assert r["x"] - (a["x"] + a["width"]) >= 16, (a, r)   # a gap or divider between them
    d.click(); p.wait_for_selector("#modal.show"); assert "5 files for good?" in p.inner_text("#modal")
    p.fill("#modal input", "DELETE"); p.click("#modal button.danger")
    for _ in range(40):
        if posted("/api/delete"): break
        p.wait_for_timeout(100)
    assert [sorted(x["paths"]) for x in posted("/api/delete")] == [sorted(f["path"] for f in JUNK)], posted("/api/delete")

def t_mcux3_3_focus_and_opts(b):   # Select all (strip and bar) keeps keyboard focus; a redraw from art keeps badge/meta opts
    p = open_page(b, 1280, tv=MANY)
    p.focus("#strip button"); p.keyboard.press("Enter"); assert p.evaluate("document.activeElement.closest('#strip')!==null&&document.activeElement.tagName==='BUTTON'") and picked(p), "strip button keeps focus"
    p.keyboard.press("Enter"); assert p.evaluate("document.activeElement.closest('#strip')!==null"), "and again"
    p.click("#bar button[aria-label='Clear selection']"); tick(p, "T01"); tick(p, "T02")
    p.focus("#bar button:text-is('Select all 9')"); p.keyboard.press("Enter")
    assert p.evaluate("document.activeElement.closest('#bar')!==null&&document.activeElement.textContent==='All 9 selected'"), p.evaluate("document.activeElement.outerHTML")
    p.evaluate("renderGrid(viewGroups(),{badge:'2 d'}); redrawNow()"); assert p.locator(".poster .timer").count() == 10 and "2 d" in card(p, "T01").inner_text()

def t_mcux3_3_ac7(b):   # card text, no-poster look, phone layout, hit areas, white text on a dark fade
    mv = [fl("movies", "Film One", "Film One.txt", 4 * 10**6, "junk"), fl("movies", "Film One", "Film One.png", 3 * 10**6, "image"), fl("movies", "Film Two", "Film Two.avi", 10**9, "other")]
    p = open_page(b, 1280, tv=LIB, movies=mv)
    assert "2 seasons · 27 MB" in card(p, "Alpha").inner_text() and "3 seasons · 6 MB" in card(p, "Beta").inner_text() and "1 season · 5 MB" in card(p, "Delta").inner_text()
    c = card(p, "Alpha"); assert c.locator("img").count() == 0 and c.locator(".tile .art").inner_text().strip().lower() == "alpha" and "gradient" in c.locator(".tile").evaluate("e=>getComputedStyle(e).backgroundImage")
    goto(p, "Movies"); p.wait_for_selector(".poster"); assert "2 files · 7 MB" in card(p, "Film One").inner_text() and "1 file · 1.0 GB" in card(p, "Film Two").inner_text()
    for theme in ("light", "dark"):
        p.evaluate("document.documentElement.setAttribute('data-theme','%s')" % theme)
        assert card(p, "Film One").locator(".ptitle").evaluate("e=>getComputedStyle(e).color") == "rgb(255, 255, 255)" and card(p, "Film One").locator(".pmeta").first.evaluate("e=>getComputedStyle(e).color") == "rgb(255, 255, 255)"
    fade = card(p, "Film One").locator(".shade").evaluate("e=>getComputedStyle(e).backgroundImage"); alphas = [float(a) for a in re.findall(r"rgba?\(\d+, \d+, \d+(?:, ([\d.]+))?\)", fade) if a != ""]
    assert alphas and max(alphas) >= 0.7, fade
    q = open_page(b, 390, tv=LIB)
    cols = q.eval_on_selector(".grid", "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"); assert cols == 2, cols
    assert not small_hits(q), small_hits(q); assert no_h_scroll(q); assert not short_controls(q), short_controls(q)
    tick(q, "Alpha"); tick(q, "Beta"); q.wait_for_selector("#bar b"); assert no_h_scroll(q) and not small_hits(q) and not short_controls(q), (small_hits(q), short_controls(q))
    assert bar_visible(q) and q.evaluate("(()=>{const r=document.getElementById('bar').getBoundingClientRect();return r.left===0&&Math.round(r.right)===innerWidth})()")

def t_mcux3_3_bar_follows_menu(b):   # the bar starts at the menu edge: left:var(--menu-w,248px)
    p = open_page(b, 1280, tv=MANY); tick(p, "T01")
    assert p.evaluate("Math.round(document.getElementById('bar').getBoundingClientRect().left)") == 248
    p.evaluate("document.documentElement.style.setProperty('--menu-w','72px')"); assert p.evaluate("Math.round(document.getElementById('bar').getBoundingClientRect().left)") == 72
    p.evaluate("document.documentElement.style.setProperty('--menu-w','0px')"); assert p.evaluate("Math.round(document.getElementById('bar').getBoundingClientRect().left)") == 0

def t_mcux3_3_ac8(b):   # 300 titles: one card tick re-renders in under 100 ms
    p = open_page(b, 1280, tv=safe_titles(300)); assert p.locator(".poster").count() == 300
    ms = [p.evaluate("""(i)=>{const cb=document.querySelectorAll('.poster .pick input')[i]; const t=performance.now(); cb.click(); document.body.offsetHeight; return performance.now()-t}""", i) for i in range(5)]
    assert statistics.median(ms) < 100, ms
    assert len(picked(p)) == 10 and p.inner_text("#bar b") == "5 selected"
