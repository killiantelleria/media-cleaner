"""Fix lane FIXA of release 1.2.0 (product test defects D1, D4, D5, D7, D8): picks hidden by a search are named, the shared modal traps focus,
one file is never "1 files", Shift+Arrow ranges from the anchor, and a reload or Back keeps the page. Run them with python tests/test_ui.py."""
from uifake import *

def tvf(g, rel, size, cat, lib="tv"): return {"path": "media/%s/%s/%s" % (lib, g, rel), "group": g, "year": "", "folder": rel.split("/")[0], "name": rel, "size": size, "cat": cat}
def safe_titles(names, lib="tv"): return [tvf(n, "S01/a.txt", 4 * 10**6, "junk", lib) for n in names]
def settle(p): p.wait_for_function("busy===0&&queue.length===0"); p.wait_for_timeout(400)
def cards(p): return p.locator(".grid > .poster")
def card(p, title): return p.locator(".poster:has(.ptitle:text-is('%s'))" % title)
def tick(p, title): card(p, title).locator(".pick input").click()
def picked(p): return sorted(p.evaluate("[...picked]"))
def mtext(p): return " ".join(p.inner_text("#modal").split())
def btext(p): return " ".join(p.inner_text("#bar").split())
def path(g): return "media/tv/%s/S01/a.txt" % g
FILLER = ["Filler Show 01", "Filler Show 02", "Filler Show 03"]
def search_hidden(b, **kw):   # Filler Show 01 and 02 ticked, then the search leaves only 03 on screen
    p = open_page(b, 1280, tv=safe_titles(FILLER), **kw); tick(p, "Filler Show 01"); tick(p, "Filler Show 02"); p.fill("#q", "filler show 03"); p.wait_for_timeout(100)
    assert cards(p).count() == 1 and picked(p) == sorted([path(FILLER[0]), path(FILLER[1])]); return p

# ---- D1: never act on picks the user cannot see
def t_mcux3_fix_d1_bar_and_move(b):
    p = search_hidden(b); t = btext(p)
    assert "2 selected" in t and "2 files hidden by your search or filter" in t and "Move 2 files to Junk" in t, t
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); m = mtext(p)
    assert "Move 2 files to Junk?" in m and "including 2 files hidden by your search or filter" in m, m
    p.click("#modal button:text-is('Move to Junk')"); p.wait_for_timeout(300)
    assert posted("/api/quarantine")[0]["paths"] == sorted([path(FILLER[0]), path(FILLER[1])]), posted("/api/quarantine")   # the posted paths are unchanged

def t_mcux3_fix_d1_keep(b):
    p = search_hidden(b); n = len(posted("/api/ignore"))
    p.click("#bar button:text-is('Keep')"); p.wait_for_selector("#modal.show"); m = mtext(p)
    assert "Keep 2 files?" in m and "including 2 files hidden by your search or filter" in m and len(posted("/api/ignore")) == n, m   # a dialog first, nothing posted yet
    p.click("#modal button:text-is('Cancel')"); p.wait_for_timeout(100); assert len(posted("/api/ignore")) == n and len(picked(p)) == 2
    p.click("#bar button:text-is('Keep')"); p.click("#modal button:text-is('Keep')"); p.wait_for_timeout(300)
    assert posted("/api/ignore")[-1]["paths"] == sorted([path(FILLER[0]), path(FILLER[1])]), posted("/api/ignore")

def t_mcux3_fix_d1_visible_only_and_filter(b):   # nothing hidden: no extra words, Keep acts at once; a Show filter hides picks too
    p = open_page(b, 1280, tv=safe_titles(FILLER)); tick(p, "Filler Show 01")
    assert "hidden" not in btext(p); p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); assert "hidden" not in mtext(p) and "Move 1 file to Junk?" in mtext(p), mtext(p)
    p.click("#modal button:text-is('Cancel')"); p.click("#bar button:text-is('Keep')"); p.wait_for_timeout(300); assert not p.locator("#modal.show").count() and len(posted("/api/ignore")) == 1
    mixed = safe_titles(["Safe One", "Safe Two"]) + [tvf("Risky One", "S01/r.avi", 10**9, "other")]
    p = open_page(b, 1280, tv=mixed); tick(p, "Safe One"); tick(p, "Safe Two"); p.evaluate("fShow='risky'; render()")
    assert "2 files hidden by your search or filter" in btext(p), btext(p)

def t_mcux3_fix_d1_restore(b):
    jk = [dict(tvf(n, "S01/a.txt", 4 * 10**6, "junk"), path="media/junk/%s/a.txt" % n) for n in FILLER]
    p = open_page(b, 1280, junk=jk, tv=[tvf("Other", "S01/o.txt", 10, "junk")]); goto(p, "Junk"); p.wait_for_selector(".poster")
    tick(p, "Filler Show 01"); tick(p, "Filler Show 02"); p.fill("#q", "filler show 03"); p.wait_for_timeout(100)
    assert "2 files hidden by your search or filter" in btext(p), btext(p)
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); m = mtext(p)
    assert "Restore 2 files?" in m and "including 2 files hidden by your search or filter" in m, m
    p.click("#modal button:text-is('Restore')"); p.wait_for_timeout(300)
    assert posted("/api/restore")[-1]["paths"] == ["media/junk/Filler Show 01/a.txt", "media/junk/Filler Show 02/a.txt"], posted("/api/restore")

# ---- D4: the modal is a real dialog
def t_mcux3_fix_d4_dialog(b):
    p = open_page(b, 1280, tv=safe_titles(["A One", "B Two"])); tick(p, "A One"); opener = "#bar button.primary"
    p.focus(opener); p.click(opener); p.wait_for_selector("#modal.show"); box = p.locator("#modal .box")
    assert box.get_attribute("role") == "alertdialog" and box.get_attribute("aria-modal") == "true" and box.get_attribute("aria-labelledby"), box.evaluate("e=>e.outerHTML")[:200]
    act = lambda: p.evaluate("document.activeElement.textContent")
    assert act() == "Cancel", act()   # the safe choice has the focus: a stray Enter must not move files
    for want in ("Move to Junk", "Cancel", "Move to Junk"): p.keyboard.press("Tab"); assert act() == want and p.evaluate("!!document.activeElement.closest('#modal')"), (want, act())   # wraps forward
    p.keyboard.press("Shift+Tab"); assert act() == "Cancel"; p.keyboard.press("Shift+Tab"); assert act() == "Move to Junk" and p.evaluate("!!document.activeElement.closest('#modal')")   # wraps back
    p.keyboard.press("Escape"); assert not p.locator("#modal.show").count() and p.evaluate("document.activeElement===document.querySelector('#bar button.primary')"), p.evaluate("document.activeElement.outerHTML")[:120]
    p.click(opener); p.wait_for_selector("#modal.show"); p.keyboard.press("Enter"); p.wait_for_timeout(200)   # Enter on the initial focus cancels
    assert not p.locator("#modal.show").count() and not posted("/api/quarantine") and p.evaluate("document.activeElement===document.querySelector('#bar button.primary')")

def t_mcux3_fix_d4_focus_return_and_word(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"])); p.focus("#q")
    p.evaluate("modal('Sure?','Text','Yes','primary',()=>{window.__ok=1})"); p.wait_for_selector("#modal.show"); p.keyboard.press("Tab"); p.keyboard.press("Tab"); p.keyboard.press("Tab")
    assert p.evaluate("!!document.activeElement.closest('#modal')"); p.click("#modal button:text-is('Cancel')"); assert p.evaluate("document.activeElement.id") == "q", "Cancel gives the focus back"
    p.evaluate("modal('Sure?','Text','Yes','primary',()=>{window.__ok=1})"); p.click("#modal button:text-is('Yes')"); assert p.evaluate("window.__ok") == 1 and p.evaluate("document.activeElement.id") == "q", "OK gives it back too"
    p.evaluate("modal('Type it','Text','Go','danger',()=>{},'DELETE')"); p.wait_for_selector("#modal.show"); assert p.evaluate("document.activeElement.tagName") == "INPUT", "the typed word keeps the input focus"
    p.keyboard.press("Shift+Tab"); assert p.evaluate("document.activeElement.textContent") == "Cancel", "Shift+Tab from the input wraps to the last live control"
    p.keyboard.press("Escape"); assert p.evaluate("document.activeElement.id") == "q"

# ---- D5: one file is "1 file"
def t_mcux3_fix_d5_plurals(b):
    one = [tvf("Solo", "S01/a.txt", 4 * 10**6, "junk"), tvf("Solo", "S01/b.mkv", 10**9, "extra")]
    p = open_page(b, 1280, tv=one); tick(p, "Solo"); p.evaluate("SEL.add(['%s']); repaint()" % one[1]["path"]); p.evaluate("SEL.remove(['%s']); repaint()" % one[0]["path"])   # only the video you chose
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); m = mtext(p)
    assert "Move 1 file to Junk?" in m and "1 video you ticked yourself" in m and "1 files" not in m and "1 videos" not in m, m
    p.click("#modal button:text-is('Cancel')"); p.evaluate("SEL.add(['%s','%s']); repaint()" % (one[0]["path"], one[1]["path"])); p.click("#bar button.primary"); m = mtext(p)
    assert "Move 2 files to Junk?" in m and "including 1 video you ticked yourself" in m, m
    p.click("#modal button:text-is('Cancel')"); p.evaluate("SEL.reset(); SEL.add(['%s']); repaint()" % one[0]["path"]); p.click("#bar button.primary"); p.click("#modal button:text-is('Move to Junk')"); p.wait_for_timeout(300)
    jk = [dict(tvf("Solo", "S01/a.txt", 4 * 10**6, "junk"), path="media/junk/Solo/a.txt")]
    p = open_page(b, 1280, junk=jk, tv=safe_titles(["Other"])); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Solo")
    p.click("#bar button.danger"); p.wait_for_selector("#modal.show"); m = mtext(p); assert "Delete 1 file for good?" in m and "1 files" not in m, m
    p.fill("#modal input", "DELETE"); p.click("#modal button.danger"); p.wait_for_timeout(300); assert "1 files" not in p.inner_text("#toast"), p.inner_text("#toast")
    jk2 = [dict(tvf(n, "S01/a.txt", 4 * 10**6, "junk"), path="media/junk/%s/a.txt" % n) for n in ("One", "Two")]
    p = open_page(b, 1280, junk=jk2, tv=safe_titles(["Other"])); goto(p, "Junk"); p.wait_for_selector(".poster"); p.click("#bar button.danger") if p.locator("#bar button.danger").count() else (tick(p, "One"), p.click("#bar button.danger"))
    p.wait_for_selector("#modal.show"); assert "Delete 2 files for good?" in mtext(p), mtext(p)

# ---- D8: Shift+Arrow ranges from the anchor
def t_mcux3_fix_d8_shift_arrow_range(b):
    p = open_page(b, 1280, tv=safe_titles(["T%02d" % i for i in range(1, 7)])); p.evaluate("fSort='name'; render()"); settle(p)
    ctl = lambda i: cards(p).nth(i).locator(".pick input"); ticked = lambda: p.eval_on_selector_all(".grid > .poster", "els=>els.filter(e=>e.querySelector('.pick input:checked')).map(e=>e.querySelector('.ptitle').textContent)")
    ctl(0).click(); ctl(0).focus(); p.keyboard.press("ArrowRight"); p.keyboard.press("ArrowRight")   # tick A, plain arrows away
    p.keyboard.press("Shift+ArrowRight"); assert ticked() == ["T01", "T02", "T03", "T04"], ticked()   # no gap: the anchor to the new focus
    p.keyboard.press("Shift+ArrowRight"); assert ticked() == ["T01", "T02", "T03", "T04", "T05"], ticked()
    # identical to shift-click on the same target
    q = open_page(b, 1280, tv=safe_titles(["T%02d" % i for i in range(1, 7)])); q.evaluate("fSort='name'; render()"); settle(q)
    q.locator(".grid > .poster").nth(0).locator(".pick input").click(); q.locator(".grid > .poster").nth(3).locator(".pick input").click(modifiers=["Shift"])
    assert q.eval_on_selector_all(".grid > .poster", "els=>els.filter(e=>e.querySelector('.pick input:checked')).length") == 4

# ---- D7: the page is in the address
def title(p): return p.inner_text("#title").strip()
def t_mcux3_fix_d7_reload_and_back(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"]), movies=safe_titles(["Film X"], "movies")); p.evaluate("window.__mark=1")
    goto(p, "Movies"); p.wait_for_selector(".poster:has-text('Film X')"); assert p.evaluate("location.hash") == "#movies"
    goto(p, "Junk"); p.wait_for_function("document.querySelector('#title').textContent.startsWith('Junk')"); assert p.evaluate("location.hash") == "#junk"
    p.go_back(); p.wait_for_function("document.querySelector('#title').textContent==='Movies'"); assert p.evaluate("window.__mark") == 1, "Back switches the page without a reload"
    p.go_back(); p.wait_for_function("document.querySelector('#title').textContent==='TV shows'"); assert p.evaluate("window.__mark") == 1
    p.go_forward(); p.wait_for_function("document.querySelector('#title').textContent==='Movies'"); assert p.evaluate("window.__mark") == 1
    p.reload(); p.wait_for_function("document.querySelector('#title').textContent==='Movies'"); assert p.locator(".poster:has-text('Film X')").count() == 1 and p.locator("#nav .nav.on").inner_text().startswith("Movies")
    for label, h_ in (("Organise", "#organise"), ("Settings", "#settings"), ("Junk", "#junk")):
        goto(p, label); p.wait_for_timeout(200); assert p.evaluate("location.hash") == h_, label
        p.reload(); p.wait_for_selector("#nav .nav.on"); p.wait_for_timeout(300); assert p.locator("#nav .nav.on").inner_text().startswith(label), (label, p.locator("#nav .nav.on").inner_text())
    assert not p.errors, p.errors

def t_mcux3_fix_d7_old_hashes(b):   # #requests and #settings still open their pages; #open= still opens the drawer on TV shows
    q = open_page(b, 1280, tv=safe_titles(["A One"]))
    q.goto(BASE + "#requests"); q.reload(); q.wait_for_selector("#nav .nav.on"); q.wait_for_timeout(400); assert q.locator("#nav .nav.on").inner_text().startswith("Requests")
    q.goto(BASE + "#open=A%20One"); q.reload(); q.wait_for_selector("#drawer.show"); assert "A One" in q.inner_text("#drawer .hero h2") and q.locator("#nav .nav.on").inner_text().startswith("TV shows")
    q.goto(BASE + "#nonsense"); q.reload(); q.wait_for_selector(".poster"); assert q.locator("#nav .nav.on").inner_text().startswith("TV shows")

# ---- review round: R1 hidden picks are counted by FILE (a search can hide files of a title that stays on screen)
def multi(lib="tv"): return [tvf("Multi", "S01/" + n, 4 * 10**6, "junk", lib) for n in ("x.nfo", "y.txt", "z.txt", "w.txt", "v.txt")]
def t_mcux3_fix_r1_hidden_files_of_a_visible_title(b):
    p = open_page(b, 1280, tv=multi()); tick(p, "Multi"); assert len(picked(p)) == 5; p.fill("#q", ".nfo"); p.wait_for_timeout(100)
    assert cards(p).count() == 1 and "4 files hidden by your search or filter" in btext(p) and "Move 5 files to Junk" in btext(p), btext(p)
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); m = mtext(p); assert "including 4 files hidden by your search or filter" in m, m
    p.click("#modal button:text-is('Cancel')"); p.click("#bar button:text-is('Keep')"); p.wait_for_selector("#modal.show"); m = mtext(p)
    assert "Keep 5 files?" in m and "including 4 files hidden by your search or filter" in m and not posted("/api/ignore"), m
    p.click("#modal button:text-is('Keep')"); p.wait_for_timeout(300); assert len(posted("/api/ignore")[-1]["paths"]) == 5   # the posted paths are unchanged
    jk = [dict(f, path=f["path"].replace("media/tv/", "media/junk/")) for f in multi()]
    p = open_page(b, 1280, junk=jk, tv=safe_titles(["Other"])); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Multi"); p.fill("#q", ".nfo"); p.wait_for_timeout(100)
    assert "4 files hidden by your search or filter" in btext(p), btext(p)
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); m = mtext(p); assert "Restore 5 files?" in m and "including 4 files hidden by your search or filter" in m, m
    p.click("#modal button:text-is('Restore')"); p.wait_for_timeout(300); assert len(posted("/api/restore")[-1]["paths"]) == 5

def t_mcux3_fix_r1_drawer_acts_on_what_it_shows(b):   # the drawer lists the matching file only: its Move posts that one file, and says so
    p = open_page(b, 1280, tv=multi()); tick(p, "Multi"); p.fill("#q", ".nfo"); p.wait_for_timeout(100); card(p, "Multi").locator(".open").click(); p.wait_for_selector("#drawer.show")
    assert p.inner_text("#drawer .foot p b") == "1", p.inner_text("#drawer .foot")
    p.click("#drawer .foot button.primary"); p.wait_for_selector("#modal.show"); assert "Move 1 file to Junk?" in mtext(p) and "hidden" not in mtext(p), mtext(p)
    p.click("#modal button:text-is('Move to Junk')"); p.wait_for_timeout(300); assert posted("/api/quarantine")[-1]["paths"] == ["media/tv/Multi/S01/x.nfo"], posted("/api/quarantine")

# ---- R2: a malformed #open= does not kill the hash handling; a hashchange before the first load is followed afterwards
def t_mcux3_fix_r2_malformed_open_and_early_hash(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"]), movies=safe_titles(["Film X"], "movies")); p.evaluate("window.__mark=1")
    p.goto(BASE + "#open=%"); p.reload(); p.wait_for_selector(".poster"); p.wait_for_timeout(300); assert not p.errors, p.errors
    goto(p, "Movies"); p.wait_for_selector(".poster:has-text('Film X')"); p.go_back(); p.wait_for_function("document.querySelector('#title').textContent==='TV shows'")
    p.go_forward(); p.wait_for_function("document.querySelector('#title').textContent==='Movies'")
    S["allDelay"] = 1.5; ctx = p.context; q = ctx.new_page(); q.goto(BASE, wait_until="commit"); q.wait_for_function("typeof booted!=='undefined'&&booted===false")
    q.evaluate("location.hash='#junk'"); q.wait_for_function("document.querySelector('#title')&&document.querySelector('#title').textContent.startsWith('Junk')", timeout=15000)
    assert q.locator("#nav .nav.on").inner_text().startswith("Junk"); S["allDelay"] = 0

# ---- R3: a page change closes an open confirmation; nothing is posted
def t_mcux3_fix_r3_navigation_closes_dialogs(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"]), movies=safe_titles(["Film X"], "movies")); goto(p, "Movies"); p.wait_for_selector(".poster:has-text('Film X')"); tick(p, "Film X")
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); p.go_back(); p.wait_for_function("document.querySelector('#title').textContent==='TV shows'")
    assert not p.locator("#modal.show").count() and not posted("/api/quarantine"), "Back closes the Move dialog"
    jk = [dict(tvf("Old", "S01/a.txt", 4 * 10**6, "junk"), path="media/junk/Old/a.txt")]
    p = open_page(b, 1280, junk=jk, tv=safe_titles(["A One"])); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Old"); p.click("#bar button.danger"); p.wait_for_selector("#modal.show")
    p.go_back(); p.wait_for_function("document.querySelector('#title').textContent==='TV shows'"); assert not p.locator("#modal.show").count() and not posted("/api/delete"), "Back closes the typed-DELETE dialog"
    p.evaluate("location.hash='#movies'"); p.wait_for_timeout(200); p.evaluate("modal('x','y','Go','primary',()=>{})"); p.evaluate("location.hash='#junk'"); p.wait_for_timeout(300)
    assert not p.locator("#modal.show").count(), "a hash edit closes it too"

# ---- R4: Back with unsaved Settings keeps the history entries
def t_mcux3_fix_r4_dirty_settings_back(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"])); goto(p, "Settings"); p.wait_for_selector(".tabs"); p.evaluate("dirty=true"); n = p.evaluate("history.length")
    p.go_back(); p.wait_for_selector("#modal.show"); assert "Leave without saving" in mtext(p); p.wait_for_function("location.hash==='#settings'"); assert p.evaluate("history.length") == n
    p.click("#modal button:text-is('Cancel')"); p.wait_for_timeout(200); assert p.inner_text("#title") != "TV shows"
    p.go_back(); p.wait_for_selector("#modal.show"); assert "Leave without saving" in mtext(p), "the entry below is still there: Back asks again"
    p.click("#modal button:text-is('Leave')"); p.wait_for_function("document.querySelector('#title').textContent==='TV shows'"); assert not p.errors, p.errors

# ---- O1 plurals, O2 focus fallback, O3 Shift+Arrow shrinks, nits
def t_mcux3_fix_o1_plurals(b):
    p = open_page(b, 1280, tv=[tvf("Solo", "S01/a.txt", 4 * 10**6, "junk")]); s = p.inner_text("#sub"); assert "1 file to review in 1 title" in s and "1 files" not in s and "1 titles" not in s, s
    assert p.locator("#nav .nav:has-text('TV shows')").get_attribute("aria-label") == "TV shows, 1 file", p.locator("#nav .nav:has-text('TV shows')").get_attribute("aria-label")
    jk = [dict(tvf("Old", "S01/a.txt", 4 * 10**6, "junk"), path="media/junk/Old/a.txt")]
    p = open_page(b, 1280, junk=jk); goto(p, "Junk"); p.wait_for_selector(".poster"); assert "1 file waiting" in p.inner_text("#sub"), p.inner_text("#sub")

def t_mcux3_fix_o2_focus_fallback_and_labels(b):
    p = open_page(b, 1280, tv=safe_titles(["A One"])); settle(p)
    p.evaluate("const x=document.createElement('button');x.id='gone';document.body.append(x);x.focus();modal('T','Some text','Yes','primary',()=>{});x.remove()"); p.wait_for_selector("#modal.show")
    assert p.locator("#modal .box").get_attribute("aria-describedby"); d = p.locator("#modal .box").get_attribute("aria-describedby"); assert p.locator("#" + d).inner_text() == "Some text"
    p.keyboard.press("Escape"); assert p.evaluate("document.activeElement!==document.body&&(!!document.activeElement.closest('#content,#main'))"), p.evaluate("document.activeElement.outerHTML")[:100]
    p.evaluate("modal('T','Some text','Go','danger',()=>{},'DELETE')"); p.wait_for_selector("#modal.show"); assert p.locator("#modal input").get_attribute("aria-label") == "Type DELETE to confirm"

def on_review(p): return p.evaluate("document.activeElement.classList.contains('reviewpill')")
def t_mcux3_fix_o3_shift_arrow_shrinks(b):
    p = open_page(b, 1280, tv=safe_titles(["T%02d" % i for i in range(1, 7)]) + [tvf("T02x", "S01/r.avi", 10**9, "other")]); p.evaluate("fSort='name'; render()"); settle(p)
    ctl = lambda i: cards(p).nth(i).locator(".pick input, .reviewpill").first; ticked = lambda: p.eval_on_selector_all(".grid > .poster", "els=>els.filter(e=>e.querySelector('.pick input:checked')).map(e=>e.querySelector('.ptitle').textContent)")
    ctl(1).click(); ctl(1).focus()   # T02 is ticked first: it stays when the run shrinks past it
    for _ in range(4): p.keyboard.press("Shift+ArrowRight")   # cards: T01 T02 T02x(Review) T03 T04 T05 T06; focus ends on T05
    assert ticked() == ["T02", "T03", "T04", "T05"], ticked()
    p.keyboard.press("Shift+ArrowLeft"); assert ticked() == ["T02", "T03", "T04"], ticked()   # the card the run ticked and left behind is unticked
    p.keyboard.press("Shift+ArrowLeft"); p.keyboard.press("Shift+ArrowLeft"); assert ticked() == ["T02"] and on_review(p), ticked()   # on the Review card: it never gets a tick; T02 (ticked before the run) stays
    p.keyboard.press("Shift+ArrowLeft"); p.keyboard.press("Shift+ArrowLeft"); assert ticked() == ["T01", "T02"], ticked()   # past the anchor the other way
    assert not p.errors, p.errors
