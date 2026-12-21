"""Page tests of MCUX3-7 (R2): the persistent result banner with Undo, which replaces the toast for Move to Junk and Keep.
Seam: Playwright page against the fake server; its POST log (posted) shows the undo bodies. Replies that differ from the fake's
default are given by page.route. Run them with python tests/test_ui.py."""
import copy, json, os
import uifake
from uifake import *

def fl(lib, g, rel, size, cat, **kw):
    return {"path": "media/%s/%s/%s" % (lib, g, rel), "group": g, "year": "", "folder": rel.split("/")[0] if "/" in rel else "", "name": rel, "size": size, "cat": cat, **kw}
def title_files(g, lib="tv"): return [fl(lib, g, "S01/a.txt", 4 * 10**6, "junk"), fl(lib, g, "S01/b.png", 3 * 10**6, "image"), fl(lib, g, "S01/c.nfo", 2 * 10**6, "junk")]   # 3 safe files, 9 MB
def lib_of(n): return [f for i in range(1, n + 1) for f in title_files("T%02d" % i)]   # n titles, 3n files, 9n MB
LIB = lib_of(9)
def paths_of(lst, *titles): return sorted(f["path"] for f in lst if f["group"] in titles)
def T(*nums): return ["T%02d" % n for n in nums]
def junked(lst): return [{**f, "cat": "junked", "lib": "tv"} for f in lst]
def stg(days):
    s = copy.deepcopy(fresh()["settings"]); s["purgeDays"] = days; return s

def server_moves(p, moved=None, errors=None, done=None):   # the fake server does not move anything: this route does what the real server does, then answers
    def h(r):
        body = r.request.post_data_json; ps = body["paths"]; ok = [x for x in ps if moved is None or x in moved]; S["calls"].append(("/api/quarantine", body))
        S.setdefault("_orig", {}).update({f["path"]: f for f in S["tv"] if f["path"] in ok})
        S["junk"] = S.get("junk", []) + junked([f for f in S["tv"] if f["path"] in ok]); S["tv"] = [f for f in S["tv"] if f["path"] not in ok]
        errs = errors if errors is not None else [x + ": Permission denied" for x in ps if x not in ok][:20]
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"done": len(ok) if done is None else done, "errors": errs}))
    p.route("**/api/quarantine", h)
def server_restores(p, restored=None, errors=None, done=None):   # what the real server does for /api/restore: files leave Junk and come back to the library
    def h(r):
        body = r.request.post_data_json; ps = body.get("paths", []); ok = [x for x in ps if restored is None or x in restored]; S["calls"].append(("/api/restore", body))
        back = [S.get("_orig", {}).get(f["path"], {**f, "cat": "junk"}) for f in S.get("junk", []) if f["path"] in ok]
        S["tv"] = S["tv"] + back; S["junk"] = [f for f in S.get("junk", []) if f["path"] not in ok]
        errs = errors if errors is not None else [x + ": Junk file is gone" for x in ps if x not in ok][:20]
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"done": len(ok) if done is None else done, "errors": errs}))
    p.route("**/api/restore", h)
def ign_item(x): return {"lib": "tv", "path": x, "group": "g", "name": "n", "cat": "junk", "when": "2026-12-20"}
def server_ignores(p, ign, skip=(), hide=True):   # the real ignore: paths not yet ignored are ignored (ign grows), done counts them, the rest is "N not found"; /api/all lists ign
    p.route("**/api/all", lambda r, _=None: (lambda resp: (lambda d: r.fulfill(response=resp, json={**d, "tv": [f for f in d["tv"] if not hide or f["path"] not in ign], "ignored": [ign_item(x) for x in ign]}))(resp.json()))(r.fetch()))   # an ignored file is not listed any more
    def h(r):
        body = r.request.post_data_json; ps = body["paths"]; new = [x for x in ps if x not in ign and x not in skip]; ign.extend(new); S["calls"].append(("/api/ignore", body))
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"done": len(new), "errors": [] if len(new) == len(ps) else ["%d not found" % (len(ps) - len(new))]}))
    p.route("**/api/ignore", h)
    def u(r):
        body = r.request.post_data_json; gone = [x for x in body["paths"] if x in ign]; ign[:] = [x for x in ign if x not in gone]; S["calls"].append(("/api/unignore", body))
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"done": len(gone), "errors": []}))
    p.route("**/api/unignore", u)
    p.evaluate("load(true)"); p.wait_for_function("n=>ignoredList.length===n", arg=len(ign))   # the page's own list is fresh when the test starts
def page(b, width=1280, tv=None, **kw):
    p = open_page(b, width, tv=LIB if tv is None else tv, **kw); server_restores(p); server_moves(p); return p
def tick(p, title): p.locator(".poster:has(.ptitle:text-is('%s')) .pick input" % title).click()
def move_titles(p, *titles):   # tick the titles, Move to Junk, confirm
    for t in titles: tick(p, t)
    p.click("#bar button.primary"); p.wait_for_selector("#modal.show"); p.click("#modal button:text-is('Move to Junk')")
def banner_text(p): return " ".join(p.inner_text("#banner").split())
def wait_banner(p, text): p.wait_for_function("t=>document.querySelector('#banner').innerText.replace(/\\s+/g,' ').includes(t)", arg=text)
def btns(p): return p.eval_on_selector_all("#banner button", "els=>els.map(e=>(e.textContent||e.ariaLabel).trim())")
def has_banner(p): return p.locator("#banner .banner").count() == 1
def wait_post(path, n=1):
    for _ in range(60):
        if len(posted(path)) >= n: return posted(path)
        time.sleep(.1)
    raise AssertionError("no POST to " + path)
def reply(p, route, body):   # answer a POST with a fixed JSON body and record the request body
    seen = []
    p.route("**/api/" + route, lambda r: (seen.append(r.request.post_data_json), r.fulfill(status=200, content_type="application/json", body=json.dumps(body))))
    return seen
def moved_page(b, **kw):   # T01..T07 moved to Junk: 21 files, 63 MB, banner up
    p = page(b, **kw); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7)); wait_banner(p, "Moved 21 files"); return p

def t_mcux3_7_ac1(b):   # the banner text, the purge sentence for 14 and 0 days, the three buttons, no toast, still there after 10 s
    p = page(b, settings=stg(14)); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7)); wait_banner(p, "Moved 21 files")
    t = banner_text(p); assert "Moved 21 files (63 MB) from 7 titles to Junk" in t, t
    assert "deletes it for good after 14 days" in t and "Nothing is deleted" in t and "Undo puts every file back where it was" in t, t
    assert btns(p) == ["Undo", "View Junk", "Close this message"], btns(p)
    assert posted("/api/quarantine")[0]["lib"] == "tv" and not p.locator("#toast.show").count(), "no toast"
    p.wait_for_timeout(10000); assert has_banner(p) and btns(p)[0] == "Undo" and not p.locator("#toast.show").count()
    assert "Moved 21 files" in banner_text(p) and not p.errors, p.errors
    p = page(b, settings=stg(0)); move_titles(p, "T01"); wait_banner(p, "Moved 3 files")
    t = banner_text(p); assert "Moved 3 files (9 MB) from 1 title to Junk" in t and "keeps it until you delete it" in t and "for good after" not in t, t
    p.click("#banner button[aria-label='Close this message']"); assert not has_banner(p) and not p.evaluate("sessionStorage.getItem('mc-undo')")   # Close hides it for good

def t_mcux3_7_ac2(b):   # Undo posts /api/restore with exactly the moved paths; "Put back 21 files" with Close only; failed paths stay out; a failing restore keeps Undo
    p = moved_page(b); p.click("#banner button:text-is('Undo')")
    body = wait_post("/api/restore"); assert len(body) == 1 and set(body[0]) == {"paths"} and sorted(body[0]["paths"]) == paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7)), body
    wait_banner(p, "Put back 21 files"); assert btns(p) == ["Close this message"], btns(p)
    p.click("#banner button[aria-label='Close this message']"); assert not has_banner(p)
    # the move itself only partly worked: the reply lists 3 failures, Undo covers the 18 that moved
    p = page(b); bad = paths_of(LIB, "T07"); seen = reply(p, "quarantine", {"done": 18, "errors": [x + ": Permission denied" for x in bad]})
    move_titles(p, *T(1, 2, 3, 4, 5, 6, 7)); wait_banner(p, "Moved 18 of 21 files"); t = banner_text(p)
    assert "3 could not be moved" in t and "Permission denied" in t, t
    p.click("#banner button:text-is('Undo')"); body = wait_post("/api/restore"); assert sorted(body[0]["paths"]) == paths_of(LIB, *T(1, 2, 3, 4, 5, 6)), body
    wait_banner(p, "Put back 18 files")
    # a restore that fails keeps Undo and shows the error; a second try works
    allp = paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7)); p = moved_page(b); seen = reply(p, "restore", {"done": 0, "errors": [x + ": Junk file is gone" for x in allp]})
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Junk file is gone"); assert "Undo" in btns(p) and "Put back" not in banner_text(p), btns(p)
    assert len(seen) == 1 and len(seen[0]["paths"]) == 21
    p.unroute("**/api/restore"); server_restores(p); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 21 files"); assert btns(p) == ["Close this message"] and not p.errors
    # one file of the 21 cannot be put back: 20 are back, Undo stays for the one left and names the error
    p = moved_page(b); seen = reply(p, "restore", {"done": 20, "errors": [allp[0] + ": Junk file is gone"]})
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 20 of 21 files"); assert "Junk file is gone" in banner_text(p) and "Moved 1 file" in banner_text(p) and btns(p)[0] == "Undo", banner_text(p)
    p.unroute("**/api/restore"); server_restores(p); p.click("#banner button:text-is('Undo')"); body = wait_post("/api/restore"); assert body[-1]["paths"] == [allp[0]], body

def t_mcux3_7_ac3(b):   # Keep: "Kept 3 files: they will not show up again", Undo posts /api/unignore {lib, paths}, no View Junk
    p = page(b); kept = reply(p, "ignore", {"done": 3, "errors": []}); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 3 files")   # the count is the server's done
    assert "Kept 3 files: they will not show up again" in banner_text(p) and btns(p) == ["Undo", "Close this message"], (banner_text(p), btns(p))
    assert not p.locator("#toast.show").count()
    assert kept == [{"lib": "tv", "paths": paths_of(LIB, "T01")}], kept
    undone = reply(p, "unignore", {"done": 3, "errors": []}); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 3 files"); assert undone == [{"lib": "tv", "paths": paths_of(LIB, "T01")}], undone
    assert btns(p) == ["Close this message"] and not p.errors, p.errors

def t_mcux3_7_ac4(b):   # ticking, search, drawer, Movies and back, saving Settings keep the banner and its Undo; a second move replaces it; Delete for good replaces it with no Undo
    mv = [fl("movies", "Film One", "Film One.txt", 4 * 10**6, "junk")]
    p = page(b, movies=mv); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7)); wait_banner(p, "Moved 21 files")
    def still(why): assert has_banner(p) and btns(p)[0] == "Undo" and "Moved 21 files" in banner_text(p), (why, banner_text(p))
    tick(p, "T08"); still("tick"); p.click("#bar button[aria-label='Clear selection']")
    p.fill("#q", "T0"); still("search"); p.fill("#q", "")
    p.locator(".poster .open").first.click(); p.wait_for_selector("#drawer.show"); still("drawer"); p.keyboard.press("Escape")
    goto(p, "Movies"); p.wait_for_selector(".poster"); still("Movies"); goto(p, "TV shows"); p.wait_for_selector(".poster"); still("back")
    settings(p, "Duplicates")
    p.select_option("select[aria-label=Size]", "larger"); p.click("#bar button:text-is('Save')"); p.wait_for_selector("#bar:has-text('All saved')")
    goto(p, "TV shows"); p.wait_for_selector(".poster"); still("Settings saved")
    n = len(posted("/api/restore")); move_titles(p, "T08"); wait_banner(p, "Moved 3 files")   # a second move replaces it
    assert has_banner(p) and "Moved 21" not in banner_text(p), banner_text(p)
    p.click("#banner button:text-is('Undo')"); body = wait_post("/api/restore", n + 1); assert [sorted(x["paths"]) for x in body[n:]] == [paths_of(LIB, "T08")], body   # only the second move: the first Undo is gone
    assert not p.errors, p.errors
    jk = junked(title_files("Old")); p = page(b, junk=jk); move_titles(p, "T01"); wait_banner(p, "Moved 3 files"); goto(p, "Junk"); p.wait_for_selector(".poster")
    tick(p, "Old"); p.click("#bar button.danger"); p.wait_for_selector("#modal.show"); p.fill("#modal input", "DELETE"); p.click("#modal button.danger")
    wait_post("/api/delete"); p.wait_for_function("!document.querySelector('#banner .banner')"); assert not has_banner(p) and not p.evaluate("sessionStorage.getItem('mc-undo')")

def t_mcux3_7_replaced_by_every_action(b):   # restore, delete, ignore, unignore, join, run, split and split-undo each replace the banner (their Undo is gone); a UI restore from Junk too
    for what in ("restore", "delete", "ignore", "unignore", "join", "run", "split", "split-undo"):
        p = moved_page(b); assert has_banner(p)
        p.evaluate("w=>fetch('api/'+w,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:'{}'})", what)
        p.wait_for_function("!document.querySelector('#banner .banner')"); assert btns(p) == [], what; assert not p.evaluate("sessionStorage.getItem('mc-undo')"), what
    jk = junked(title_files("Old")); p = page(b, junk=jk); move_titles(p, "T01"); wait_banner(p, "Moved 3 files"); goto(p, "Junk"); p.wait_for_selector(".poster")
    tick(p, "Old"); p.click("#bar button.primary"); wait_post("/api/restore"); p.wait_for_function("!document.querySelector('#banner .banner')"); assert btns(p) == []

def t_mcux3_7_ac5(b):   # a reload brings the banner back with only the paths still in Junk; none left = no banner; a new session shows none
    p = moved_page(b); keep = paths_of(LIB, *T(1, 2, 3, 4, 5, 6))   # 3 files (T07) were purged meanwhile
    S["junk"] = junked([f for f in LIB if f["path"] in keep]); S["tv"] = [f for f in LIB if f["path"] not in keep]
    p.reload(); p.wait_for_selector(".poster"); wait_banner(p, "Moved 18 files"); t = banner_text(p); assert "(54 MB) from 6 titles to Junk" in t and btns(p)[0] == "Undo", t
    p.click("#banner button:text-is('Undo')"); body = wait_post("/api/restore")[-1]; assert sorted(body["paths"]) == keep, body
    p = moved_page(b); S["junk"] = []; p.reload(); p.wait_for_selector(".poster"); p.wait_for_timeout(400)
    assert not has_banner(p) and not p.evaluate("sessionStorage.getItem('mc-undo')"), "nothing left in Junk"
    p = moved_page(b); p2 = page(b)   # another browser context is another session
    p2.wait_for_timeout(300); assert not has_banner(p2) and p2.locator("#banner").inner_text().strip() == "", "a new session has no banner"
    p = page(b); reply(p, "ignore", {"done": 6, "errors": []}); tick(p, "T01"); tick(p, "T02"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 6 files")   # Keep: shown again only for paths still ignored
    two = paths_of(LIB, "T01")
    p.route("**/api/all", lambda r: (lambda resp: r.fulfill(response=resp, json={**resp.json(), "ignored": [{"lib": "tv", "path": x, "group": "T01", "name": "x", "cat": "junk", "when": "2026-12-20"} for x in two]}))(r.fetch()))
    p.reload(); p.wait_for_selector(".poster"); wait_banner(p, "Kept 3 files"); undone = reply(p, "unignore", {"done": 3, "errors": []}); p.click("#banner button:text-is('Undo')")
    wait_banner(p, "Put back 3 files"); assert undone[-1] == {"lib": "tv", "paths": two}

def t_mcux3_7_ac6(b):   # role=status, no focus steal, "Moving F files to Junk..." while it runs, 44 px buttons at 390 px in both themes, no sideways scroll
    p = page(b); assert p.get_attribute("#banner", "role") == "status"
    p.evaluate("""()=>{const f0=window.fetch; window.fetch=(u,i)=>/api\\/quarantine/.test(u)?new Promise(res=>{window.__go=()=>res(f0(u,i))}):f0(u,i)}""")
    p.focus("#q"); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7)); wait_banner(p, "Moving 21 files to Junk...")
    assert not p.locator("#toast.show").count() and btns(p) == [], (btns(p), "busy: no buttons")
    p.evaluate("window.__go()"); wait_banner(p, "Moved 21 files")
    assert p.evaluate("!document.activeElement.closest('#banner')"), "the banner does not take focus"
    for theme in ("light", "dark"):
        for width in (1280, 390):
            p = moved_page(b, width=width); p.evaluate("t=>document.documentElement.setAttribute('data-theme',t)", theme); p.wait_for_timeout(100)
            hs = p.eval_on_selector_all("#banner button", "els=>els.map(e=>[e.textContent.trim()||e.ariaLabel,Math.round(e.getBoundingClientRect().height),Math.round(e.getBoundingClientRect().width)])")
            assert len(hs) == 3, hs
            if width == 390: assert all(h >= 44 and w >= 44 for _, h, w in hs), hs
            assert no_h_scroll(p), (theme, width)
            if width == 390: assert not [c for c in short_controls(p) if c[0].startswith(("BUTTON:Undo", "BUTTON:View", "BUTTON:Close"))], (theme, width)
            r = p.eval_on_selector("#banner .banner", "e=>{const b=e.getBoundingClientRect();return [Math.round(b.left),Math.round(b.right),innerWidth]}"); assert 0 <= r[0] and r[1] <= r[2], r
            assert not p.errors, p.errors

def t_mcux3_7_delete_modal(b):   # the Junk delete modal says it deletes everything in Junk, with the whole-Junk count; the typed DELETE stays
    jk = junked(title_files("Show A") + title_files("Show B")); p = page(b, junk=jk); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Show B")
    p.click("#bar button.danger"); p.wait_for_selector("#modal.show"); t = " ".join(p.inner_text("#modal").split())
    assert "This deletes everything in Junk (6 files), not only the titles you ticked." in t and "for good?" in t and "cannot be undone" in t, t
    assert p.locator("#modal button.danger").is_disabled(); p.fill("#modal input", "DELETE"); assert p.locator("#modal button.danger").is_enabled()
    jk = junked(title_files("Solo")[:1]); p = page(b, junk=jk); goto(p, "Junk"); p.wait_for_selector(".poster"); tick(p, "Solo"); p.click("#bar button.danger"); p.wait_for_selector("#modal.show")
    assert "everything in Junk (1 file), not only" in " ".join(p.inner_text("#modal").split())

def toast_text(p): p.wait_for_selector("#toast.show"); return " ".join(p.inner_text("#toast").split())
def junk_count(p): return p.evaluate("files.filter(f=>f.junked).length")

def t_mcux3_7_r1_nothing_moved(b):   # done:0 with a path-less error (preview mode): the error in a toast, no banner, no Undo, nothing marked as junked
    p = page(b); reply(p, "quarantine", {"done": 0, "errors": ["preview mode: nothing was changed"]})
    move_titles(p, *T(1, 2)); t = toast_text(p); assert "preview mode: nothing was changed" in t, t
    assert not has_banner(p) and p.locator("#banner").inner_text().strip() == "" and junk_count(p) == 0 and not p.evaluate("sessionStorage.getItem('mc-undo')")
    assert p.locator("#bar button.primary").is_enabled() or not p.locator("#bar").is_visible()

def t_mcux3_7_r1_capped_errors(b):   # the server lists at most 20 errors: 27 asked, 5 moved, 22 failed, 20 listed. The Undo covers the 5 that are now in Junk
    p = page(b); allp = paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); ok = set(allp[:5]); server_moves(p, moved=ok)
    seen = reply(p, "restore", {"done": 5, "errors": []})
    move_titles(p, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); wait_banner(p, "Moved 5 of 27 files"); assert has_banner(p) and btns(p)[0] == "Undo", banner_text(p)
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back"); assert len(seen) == 1 and sorted(seen[0]["paths"]) == sorted(ok), seen

def t_mcux3_7_r1_colon_in_path(b):   # a title with ': ' in its path: the failed file is matched by its full path, not by the text before the first ': '
    lst = [fl("tv", "Show: X", "a.nfo", 4 * 10**6, "junk"), fl("tv", "Show: X", "b.nfo", 3 * 10**6, "junk"), fl("tv", "Show: X", "c.png", 2 * 10**6, "image")] + title_files("Other")
    p = page(b, tv=lst); bad = "media/tv/Show: X/a.nfo"; server_moves(p, moved={f["path"] for f in lst} - {bad}); seen = reply(p, "restore", {"done": 5, "errors": []})
    move_titles(p, "Show: X", "Other"); wait_banner(p, "Moved 5 of 6 files"); t = banner_text(p); assert "1 could not be moved" in t and "Permission denied" in t, t
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back"); assert bad not in seen[0]["paths"] and len(seen[0]["paths"]) == 5, seen

def t_mcux3_7_r1_already_in_junk(b):   # a requested path that was already in Junk before the move never enters the Undo body
    p = page(b, tv=lib_of(2), junk=junked(title_files("T01")[:1])); dup = "media/tv/T01/S01/a.txt"; others = [f["path"] for f in lib_of(2) if f["path"] != dup]
    server_moves(p, moved=set(others), errors=[], done=5); seen = reply(p, "restore", {"done": 5, "errors": []})
    move_titles(p, "T01", "T02"); wait_banner(p, "Moved 5 of 6 files"); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back")
    assert sorted(seen[0]["paths"]) == sorted(others) and dup not in seen[0]["paths"], seen

def t_mcux3_7_r2_keep_replies(b):   # Keep reads the reply: done is the count, errors are shown, done:0 / non-JSON / HTTP errors give a toast and no banner
    t01 = paths_of(LIB, "T01"); p = page(b); server_ignores(p, [], skip={t01[2]}); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 2 of 3 files")
    assert "1 not found" in banner_text(p) and btns(p)[0] == "Undo", banner_text(p)
    seen = reply(p, "unignore", {"done": 0, "errors": ["3 not found"]}); p.click("#banner button:text-is('Undo')"); wait_banner(p, "3 not found"); assert btns(p)[0] == "Undo" and "Put back" not in banner_text(p)
    p.unroute("**/api/unignore"); seen = reply(p, "unignore", {"done": 2, "errors": ["1 not found"]}); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 2 files")
    assert btns(p) == ["Close this message"] and seen[0]["paths"] == t01[:2], seen   # the Undo covers only what this Keep ignored: the two now ignored, not the third
    for what, fulfil in (("done0", dict(status=200, content_type="application/json", body='{"done":0,"errors":["preview mode: nothing was changed"]}')), ("text", dict(status=200, content_type="text/html", body="<html>oops</html>")), ("http", dict(status=500, content_type="text/plain", body="boom"))):
        p = page(b); p.route("**/api/ignore", lambda r, _=None, f=fulfil: r.fulfill(**f)); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); t = toast_text(p)
        assert ("preview mode" in t if what == "done0" else "That did not work" in t), (what, t)
        assert not has_banner(p) and p.locator("#banner").inner_text().strip() == "", what
    uifake.CONSOLE_ERRORS[:] = [e for e in uifake.CONSOLE_ERRORS if "status of 500" not in e]   # the 500 above was on purpose; the runner fails on any other console error

def t_mcux3_7_r3_async_knas_wrapper(b):   # the kNAS patchFetch wraps window.fetch with an awaited delay: replacement and Undo's own call both still work
    old = uifake.KNAS_JS
    uifake.KNAS_JS = "window.KNAS={patchFetch(){const o=window.fetch.bind(window); window.fetch=async(u,i)=>{await new Promise(r=>setTimeout(r,40)); return o(u,i)}},init(){return Promise.resolve()},whenSignedOut:null,noticeTarget:''};"
    try:
        p = moved_page(b); p.evaluate("fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1'},body:'{}'})")   # any later action replaces the banner, whatever the order of the wrappers
        p.wait_for_function("!document.querySelector('#banner .banner')")
        p = moved_page(b); seen = reply(p, "restore", {"done": 0, "errors": ["media/tv/T01/S01/a.txt: Junk file is gone"]})
        p.click("#banner button:text-is('Undo')"); wait_banner(p, "Junk file is gone"); assert btns(p)[0] == "Undo" and len(seen) == 1, (btns(p), seen)   # Undo's own call did not drop its banner
        p.unroute("**/api/restore"); server_restores(p); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 21 files"); assert btns(p) == ["Close this message"]
        p = moved_page(b); p.evaluate("()=>{const f0=window.fetch; window.fetch=(u,i)=>/api\\/restore/.test(u)?new Promise(res=>{window.__go=()=>res(f0(u,i))}):f0(u,i)}")
        p.click("#banner button:text-is('Undo')"); assert p.get_attribute("#banner button.primary", "aria-busy") == "true" and p.locator("#banner button.primary").is_disabled()   # double click: one POST
        p.locator("#banner button.primary").dblclick(force=True); p.evaluate("window.__go()"); wait_banner(p, "Put back 21 files"); assert len(posted("/api/restore")) == 1, posted("/api/restore")
    finally: uifake.KNAS_JS = old

def t_mcux3_7_strip_only_on_library_pages(b):   # the Select all safe strip does not stay above Settings, Organise or Requests
    p = page(b); assert p.locator("#strip .strip").count() == 1
    for label in ("Settings", "Organise", "Requests"):
        goto(p, label); p.wait_for_timeout(150); assert p.locator("#strip").inner_text().strip() == "" and p.locator("#strip .strip").count() == 0, label
    goto(p, "TV shows"); p.wait_for_selector("#strip .strip")

def t_mcux3_7_close_button_own_css(b):   # the close button's 44 px box comes from banner.css, not from another lane's .ibtn rule
    with open(os.path.join(APP, "ui", "banner.css"), encoding="utf-8") as f: css = f.read()
    assert ".banner .ibtn" in css and "width:44px" in css.split(".banner .ibtn")[1].split("}")[0]

def t_mcux3_7_f1_keep_already_ignored(b):   # one requested path was ignored earlier: this Keep's Undo never unignores it; nothing derivable = toast, no banner
    t01 = paths_of(LIB, "T01"); ign = [t01[0]]; p = page(b); server_ignores(p, ign, hide=False); seen = reply(p, "unignore", {"done": 2, "errors": []})
    tick(p, "T01"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 2 of 3 files"); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 2 files")
    assert seen == [{"lib": "tv", "paths": t01[1:]}], seen
    p = page(b); server_ignores(p, [], skip=set(t01), hide=False); reply(p, "ignore", {"done": 1, "errors": ["2 not found"]}); tick(p, "T01"); p.click("#bar button:text-is('Keep')")
    t = toast_text(p); assert "1" in t and "2 not found" in t and not has_banner(p), t   # the server's list shows none of them newly ignored
    p = page(b); reply(p, "ignore", {"done": 3, "errors": []}); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 3 files")   # done == requested: the full list, no refresh needed
    seen = reply(p, "unignore", {"done": 3, "errors": []}); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 3 files"); assert seen[0]["paths"] == t01

def t_mcux3_7_f2_refresh_fails(b):   # the refresh after a move with unknown failures fails: no stuck "Moving..." line, a toast says it moved but could not refresh
    p = page(b); allp = paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); server_moves(p, moved=set(allp[:5])); p.route("**/api/all", lambda r, _=None: r.abort())
    move_titles(p, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); t = toast_text(p); assert "moved" in t.lower() and "could not refresh" in t, t
    p.wait_for_timeout(200); assert p.locator("#banner").inner_text().strip() == "" and not has_banner(p), banner_text(p)
    uifake.CONSOLE_ERRORS[:] = [e for e in uifake.CONSOLE_ERRORS if "ERR_FAILED" not in e]   # the aborted refresh above was on purpose

def t_mcux3_7_f3_undo_count_from_server(b):   # restore with >20 errors, or a path-less error: the count is the server's done, the banner stays with Undo over what is still in Junk
    allp = paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); first = set(allp[:5])
    for errs in (None, ["something odd happened"]):
        p = page(b); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); wait_banner(p, "Moved 27 files"); server_restores(p, restored=first, errors=errs)
        p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 5 of 27 files"); t = banner_text(p); assert "Put back 27" not in t and btns(p)[0] == "Undo", t
        n = len(posted("/api/restore")); p.click("#banner button:text-is('Undo')"); wait_post("/api/restore", n + 1); body = posted("/api/restore")[-1]
        assert sorted(body["paths"]) == sorted(set(allp) - first), len(body["paths"])   # the second Undo covers the 22 still in Junk
    p = page(b); move_titles(p, *T(1, 2, 3)); wait_banner(p, "Moved 9 files"); server_restores(p, restored=set(paths_of(LIB, "T01")), errors=[x + ": gone" for x in paths_of(LIB, "T02", "T03")])
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 3 of 9 files")   # the known case still works: errors by path, done matches

def t_mcux3_7_f4_newer_banner_wins(b):   # the unknown-branch refresh finishes after a newer action: it must not show its stale banner, and no "Moving..." line stays
    p = page(b); allp = paths_of(LIB, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); server_moves(p, moved=set(allp[:5]))
    p.evaluate("""()=>{const f0=window.fetch; window.fetch=(u,i)=>(window.__hold&&/api\\/all/.test(u))?new Promise(res=>{window.__held=true; window.__go=()=>res(f0(u,i))}):f0(u,i)}""")
    p.evaluate("window.__hold=true"); move_titles(p, *T(1, 2, 3, 4, 5, 6, 7, 8, 9)); p.wait_for_function("window.__held===true")
    p.evaluate("fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1'},body:'{}'})"); p.evaluate("window.__hold=false; window.__go()"); p.wait_for_timeout(600)
    assert not has_banner(p) and p.locator("#banner").inner_text().strip() == "", banner_text(p)

def t_mcux3_7_f6_error_field(b):   # a reply with only "error" still shows that text
    p = page(b); reply(p, "quarantine", {"error": "not allowed here"}); move_titles(p, "T01"); t = toast_text(p); assert "not allowed here" in t and not has_banner(p), t
    p = page(b); reply(p, "ignore", {"error": "not allowed here"}); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); t = toast_text(p); assert "not allowed here" in t and not has_banner(p), t

def tv_count(p): return int(p.inner_text("#nav .nav:has-text('TV shows') small"))
def t_mcux3_7_g1_keep_undo_refreshes(b):   # Keep then Undo: the titles are back in the grid and the counts (1.1.1 reloaded the lists after unignore)
    p = page(b); ign = []; server_ignores(p, ign); n = tv_count(p); tick(p, "T01"); p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 3 files")
    p.wait_for_function("document.querySelectorAll('.poster').length===8"); assert tv_count(p) == n - 3 and len(ign) == 3
    p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 3 files"); p.wait_for_function("document.querySelectorAll('.poster').length===9")
    assert tv_count(p) == n and p.locator(".poster:has(.ptitle:text-is('T01'))").count() == 1 and ign == [], (tv_count(p), n)

def t_mcux3_7_g2_repeated_undo_failure(b):   # two identical failing Undos leave the button usable: a third one that works succeeds
    p = moved_page(b); seen = reply(p, "restore", {"done": 0, "errors": ["media/tv/T01/S01/a.txt: Junk file is gone"]})
    for i in (1, 2):
        p.click("#banner button:text-is('Undo')"); wait_banner(p, "Junk file is gone"); p.wait_for_function("document.querySelector('#banner button.primary:not([disabled])')")
        assert len(seen) == i and p.get_attribute("#banner button.primary", "aria-busy") is None, (i, len(seen))
    p.unroute("**/api/restore"); server_restores(p); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 21 files"); assert btns(p) == ["Close this message"]

def t_mcux3_7_g3_undo_after_replace_still_refreshes(b):   # the banner was replaced while Undo ran: the lists are still refreshed (restored files are back, Junk copies gone), and no old banner appears
    p = moved_page(b); assert p.evaluate("files.some(f=>f.junked)")
    p.evaluate("""()=>{const f0=window.fetch; window.fetch=(u,i)=>/api\\/restore/.test(u)&&!window.__done?new Promise(res=>{window.__go=()=>res(f0(u,i))}):f0(u,i)}""")
    p.click("#banner button:text-is('Undo')"); p.evaluate("fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1'},body:'{}'})"); p.wait_for_function("!document.querySelector('#banner .banner')")
    p.evaluate("window.__done=true; window.__go()"); p.wait_for_function("!files.some(f=>f.junked)&&document.querySelectorAll('.poster').length===9")
    assert not has_banner(p), banner_text(p)

def t_mcux3_7_g4_older_reply_cannot_overwrite(b):   # two overlapping moves, the older reply arrives last: the newer banner stays, the newer busy line is not cleared
    p = page(b); a, bb = paths_of(LIB, "T01"), paths_of(LIB, "T02")
    p.evaluate("""()=>{const f0=window.fetch; window.__n=0; window.fetch=(u,i)=>/api\\/quarantine/.test(u)&&window.__n++===0?new Promise(res=>{window.__go=()=>res(f0(u,i))}):f0(u,i)}""")
    p.evaluate("(a)=>{window.__a=send('quarantine',{lib:'tv',paths:a},'moved to Junk')}", a); p.wait_for_function("window.__go!==undefined"); wait_banner(p, "Moving 3 files")
    p.evaluate("(b)=>send('quarantine',{lib:'tv',paths:b},'moved to Junk')", bb); wait_banner(p, "Moved 3 files"); newer = banner_text(p)
    p.evaluate("window.__go()"); p.evaluate("window.__a"); p.wait_for_timeout(500)
    assert banner_text(p) == newer and btns(p)[0] == "Undo" and "Moving" not in banner_text(p), banner_text(p)
    p.click("#banner button:text-is('Undo')"); body = wait_post("/api/restore"); assert sorted(body[-1]["paths"]) == bb, body   # the Undo is the newer move's

def t_mcux3_7_g5_no_unhandled_refresh_rejection(b):   # the fire-and-forget refreshes after Keep and Undo do not raise an unhandled rejection when /api/all fails
    n = len(uifake.CLIENT_ERRORS); p = page(b); reply(p, "ignore", {"done": 3, "errors": []}); tick(p, "T01"); p.route("**/api/all", lambda r, _=None: r.abort())
    p.click("#bar button:text-is('Keep')"); wait_banner(p, "Kept 3 files"); p.wait_for_timeout(500)
    reply(p, "unignore", {"done": 3, "errors": []}); p.click("#banner button:text-is('Undo')"); wait_banner(p, "Put back 3 files"); p.wait_for_timeout(500)
    assert len(uifake.CLIENT_ERRORS) == n, uifake.CLIENT_ERRORS[n:]
    uifake.CONSOLE_ERRORS[:] = [e for e in uifake.CONSOLE_ERRORS if "ERR_FAILED" not in e]
