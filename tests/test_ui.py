"""Run: python tests/test_ui.py   (needs Playwright with a Chromium: pip install playwright; skips itself if it is missing).

Drives the real page (app/ui.html, ui.css, ui.js) in a headless browser against a small FAKE server defined here:
it serves the page files, stands in for the kNAS files (/_knas/*) and answers the /api/* calls with fixed JSON that follows
the MC-UX-1 contract (seerr-requests, seerr.failed, version). No real app, no Seerr, no Plex, no secrets, no internet.
One test per acceptance criterion of lane MCB-1 (AC-1 .. AC-8). Port: UI_TEST_PORT, default 8792."""
import datetime as dt, json, os, re, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, "..", "app")
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("SKIP: playwright is not installed (pip install playwright)"); sys.exit(0)
PORT = int(os.environ.get("UI_TEST_PORT", "8792")); BASE = "http://127.0.0.1:%d/" % PORT
FAKE_KEY = "FAKEKEY-do-not-render-0001"   # an obvious fake: it must never show up in the page

TOKENS = ":root{--canvas:#f7f7f5;--surface:#fff;--sunken:#efefec;--line:#dcdcd6;--ink:#16181d;--muted:#5b6068;--subtle:#8a8f98;--accent:#4f46e5;--accent-hover:#4338ca;--accent-soft:#eceafd;--on-accent:#fff;--positive:#1a7f4b;--warning:#b45309;--negative:#b42318;--scrim:rgba(0,0,0,.4);--overlay-shadow:0 8px 30px rgba(0,0,0,.2);--r1:4px;--r2:6px;--r3:10px;--font:system-ui,sans-serif;--mono:ui-monospace,monospace}"
KBAR = "body::before{content:'kNAS';display:block;height:52px;background:#111;color:#fff;padding:16px;font-size:14px}"
KNAS_JS = "window.KNAS={patchFetch(){},init(){return Promise.resolve()},whenSignedOut:null,noticeTarget:''};"

def ago(zone=True, **kw):   # Seerr's createdAt is UTC; the contract sends the full ISO string with the Z
    t = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(**kw)); return t.strftime("%Y-%m-%dT%H:%M:%S.000Z") if zone else t.strftime("%Y-%m-%dT%H:%M")
def fresh():
    return {"plex": True, "seerr": True, "failedCount": 2, "mode": "failed", "readOnly": False, "calls": [], "gets": [],
            "version": {"number": "1.1.0", "build": "3f9c2a1", "deployed": "2026-12-20 09:14"},
            "failed": [{"id": 57, "title": "Ray Gunn", "year": "2026", "type": "movie", "requestedBy": "killiantelleria", "created": ago(hours=3)},
                       {"id": 58, "title": "Orbit Crew", "year": "2024", "type": "tv", "requestedBy": "ana", "created": ago(days=2)}],
            "history": [{"when": "2026-12-19 08:00", "how": "schedule", "found": 2, "retried": 2, "stillFailed": 0, "note": ""},
                        {"when": "2026-12-18 08:00", "how": "run now (request #51)", "found": 1, "retried": 0, "stillFailed": 1, "note": "Seerr said no"},
                        {"when": "2026-12-17 08:00", "how": "run now", "found": 1, "retried": 1, "stillFailed": 5, "note": ""},
                        {"when": "2026-12-16 08:00", "how": "schedule", "ok": False, "found": 0, "retried": 0, "stillFailed": 0, "note": "Seerr did not answer"}],
            "settings": {"low": {"junk": True, "image": True, "sample": True, "folder": True, "extra": False, "other": False}, "extensions": [".nfo", ".txt"], "keep": [],
                         "schedule": {"on": False, "every": "weekly", "day": 6, "time": "05:00"}, "purgeDays": 0, "limit": 2000, "plexTrash": True, "plexAuto": True,
                         "seerrRetry": {"on": True, "time": "08:00"}, "dupGood": [720, 1080], "dupSource": True, "dupHevc": True, "dupSize": "smaller"}}
S = fresh()
def tv_file(p, g, size, cat): return {"path": p, "group": g, "year": "", "folder": "S01", "name": "S01/" + p.split("/")[-1], "size": size, "cat": cat}

def all_json():
    seerr = {"set": S["seerr"], "last": S["history"][0], "next": "Sun 20 Dec, 08:00", "failed": S["failedCount"] if S["seerr"] else None}
    d = {"tv": [tv_file("media/tv/Show A/S01/readme.txt", "Show A", 10, "junk"), tv_file("media/tv/Show A/S01/x.nfo", "Show A", 10, "junk"), tv_file("media/tv/Show B/S01/ad.png", "Show B", 10, "image")],
         "movies": [], "junk": [], "disk": {"used": 10**12, "total": 2 * 10**12}, "readOnly": S["readOnly"], "settings": S["settings"], "runs": [],
         "plex": {"set": S["plex"]}, "conn": {"seerrUrl": "http://192.168.1.20:5055" if S["seerr"] else "", "seerrSet": S["seerr"], "seerrKey": FAKE_KEY, "plexToken": FAKE_KEY, "plexUrl": "http://192.168.1.20:32400" if S["plex"] else "", "plexSet": S["plex"]},
         "seerr": seerr, "ignored": [], "next": ""}
    if S["version"] is not None: d["version"] = S["version"]
    return d

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ctype="application/json", code=200):
        b = body if isinstance(body, bytes) else body.encode()
        try: self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        except ConnectionError: pass   # the test closed the page while a slow answer was pending
    def do_GET(self):
        p = self.path.split("?")[0]; S["gets"].append(p)
        files = {"/": ("ui.html", "text/html"), "/ui.css": ("ui.css", "text/css"), "/ui.js": ("ui.js", "text/javascript"), "/logo.svg": ("logo.svg", "image/svg+xml")}
        if p in files:
            with open(os.path.join(APP, files[p][0]), "rb") as f: return self.send(f.read(), files[p][1])
        if p == "/_knas/knas.js": return self.send(KNAS_JS, "text/javascript")
        if p == "/_knas/theme.js": return self.send("", "text/javascript")
        if p == "/_knas/tokens.css": return self.send(TOKENS, "text/css")
        if p == "/_knas/kbar.css": return self.send(KBAR, "text/css")
        if p == "/api/all":
            time.sleep(S.get("allDelay", 0)); return self.send(json.dumps(all_json()))
        if p == "/api/log": return self.send("2026-12-19 08:00:00 INFO    start: port 8792\n2026-12-19 08:00:01 INFO    scan: tv 3 files", "text/plain")
        if p == "/api/split":
            items = [{"id": "a", "collection": "Coll", "film": "Alpha (2001)", "files": [{"from": "media/movies/Coll/Alpha.mkv"}], "size": 4 * 10**8, "blocked": ""}] if S.get("split") else []
            return self.send(json.dumps({"items": items, "undo": None}))
        if p == "/api/art": return self.send(json.dumps({"poster": None, "title": "", "year": ""}))
        if p == "/api/seerr-requests":
            if not S["seerr"]: return self.send(json.dumps({"set": False, "on": False, "next": "", "failed": [], "history": S["history"], "error": ""}))
            err = {"error": "Seerr said 401 (check the API key)", "slow": "Seerr did not answer in 8 s", "toolong": "Seerr took too long to answer"}.get(S["mode"], "")
            if S["mode"] == "partial": return self.send(json.dumps({"set": True, "on": True, "next": ""}))
            failed = [] if S["mode"] in ("empty", "error", "slow", "toolong") else S["failed"]
            out = {"set": True, "on": True, "next": "Sun 20 Dec, 08:00", "failed": failed, "history": S["history"], "error": err}
            if "total" in S: out["total"] = S["total"]
            return self.send(json.dumps(out))
        self.send("not found", "text/plain", 404)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"); S["calls"].append((self.path, body))
        if self.path == "/api/seerr-retry":
            time.sleep(S.get("retryDelay", 0))
            if S.get("retryFail"): return self.send(json.dumps({"done": 0, "stillFailed": len(S["failed"]), "errors": []}))
            if "id" in body: S["failed"] = [r for r in S["failed"] if r["id"] != body["id"]]
            else: S["failed"] = []
            S["failedCount"] = len(S["failed"])
            return self.send(json.dumps({"done": 1, "stillFailed": len(S["failed"]), "errors": []}))
        if self.path == "/api/settings": S["settings"] = body
        if self.path == "/api/secrets" and S.get("secretsError"): return self.send(json.dumps({"done": 0, "errors": [S["secretsError"]]}))
        if self.path == "/api/plex-scan": return self.send(json.dumps({"done": 2, "errors": []}))
        if self.path == "/api/plex-test": return self.send(json.dumps({"libraries": 2, "errors": []}))
        if self.path == "/api/seerr-test": return self.send(json.dumps({"who": "admin", "failed": 2, "errors": []}))
        self.send(json.dumps({"done": 1, "errors": []}))

def posted(path): return [b for p, b in S["calls"] if p == path]
LABELS = ["TV shows", "Movies", "Junk", "Organise", "Requests", "Settings"]
TABS = ["Cleaning", "Duplicates", "Connections", "Seerr retry", "Logs", "About"]
TABBAR = ".tabs [role=tab]"

def open_page(browser, width, tz=None, hash="", **state):
    S.clear(); S.update(fresh()); S.update(state)
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width < 700 else 900}, timezone_id=tz)   # no touch: the strictest case for the 44 px rule
    ctx.set_default_timeout(8000); page = ctx.new_page(); errors = []; page.on("pageerror", lambda e: errors.append(str(e))); page.errors = errors
    page.goto(BASE + hash); page.wait_for_selector("#nav .nav"); page.wait_for_selector(".tabs" if hash == "#settings" else ".poster")
    return page
def nav_labels(page): return page.eval_on_selector_all("#nav .nav", "els=>els.map(e=>e.querySelector('span').textContent)")
def settings(page, tab="Cleaning"):
    page.click("#nav .nav:has-text('Settings')"); page.click(TABBAR + ":text-is('%s')" % tab); page.wait_for_selector(".panel")
def toast(page): page.wait_for_selector("#toast.show"); return page.inner_text("#toast")
def no_h_scroll(page): return page.evaluate("document.documentElement.scrollWidth<=innerWidth && document.body.scrollWidth<=innerWidth")
def short_controls(page):
    return page.evaluate("""()=>[...document.querySelectorAll('button,a.btn,[role=tab],select,input.field,summary,.search input')].filter(e=>e.offsetParent&&!e.closest('[hidden]')).map(e=>[e.tagName+':'+(e.textContent||e.ariaLabel||'').trim().slice(0,30),e.getBoundingClientRect().height]).filter(([n,h])=>h<43.5)""")

def small_hits(page):   # every visible tick box must sit in a 44 px hit area (its label or the card's .pick), not just its 22 px square
    return page.evaluate("""()=>[...document.querySelectorAll('input[type=checkbox]')].filter(e=>e.offsetParent).map(e=>{const h=e.closest('label,.pick')||e,r=h.getBoundingClientRect();return [e.ariaLabel||'?',h===e?'bare':h.className,Math.round(r.width),Math.round(r.height)]}).filter(([n,k,w,h])=>w<43.5||h<43.5)""")
def t_ac1(b):
    for w in (1280, 390):
        p = open_page(b, w)
        assert nav_labels(p) == LABELS, nav_labels(p)
        assert not p.locator("#nav :text('Update Plex')").count(), "Update Plex must not be a menu item"
        btn = p.locator("#hact button:text-is('Update Plex')"); assert btn.count() == 1 and btn.is_visible()
        tb, hb = p.locator("#title").bounding_box(), btn.bounding_box(); assert abs((hb["y"] + hb["height"] / 2) - (tb["y"] + tb["height"] / 2)) < 30, "button is not next to the title"
        btn.click(); assert "Plex is rescanning" in toast(p); assert posted("/api/plex-scan") == [{}]
        PX = "#hact button:text-is('Update Plex')"
        for name, want in (("TV shows", 1), ("Movies", 1), ("Junk", 1), ("Organise", 1), ("Requests", 0), ("Settings", 0)):   # only on the four pages you open, not on Requests or Settings
            p.click("#nav .nav:has-text('%s')" % name); p.wait_for_timeout(200); assert p.locator(PX).count() == want, (name, want)
        for tab in TABS: p.click(TABBAR + ":text-is('%s')" % tab); assert p.locator(PX).count() == 0, "no Update Plex on Settings > " + tab
        p3 = open_page(b, w, readOnly=True)
        for name in ("TV shows", "Movies", "Junk", "Organise"): p3.click("#nav .nav:has-text('%s')" % name); p3.wait_for_timeout(200); assert p3.locator(PX).is_disabled(), "disabled in preview on " + name
        p2 = open_page(b, w, plex=False); assert p2.locator("#hact button:text-is('Update Plex')").count() == 0, "no Plex, no button"
def t_ac2(b):
    p = open_page(b, 1280); badge = p.locator("#nav .nav:has-text('Requests') small.badge"); assert badge.inner_text() == "2"
    p = open_page(b, 1280, failedCount=0); assert "Requests" in nav_labels(p) and p.locator("#nav small.badge").count() == 0, "no badge at zero"
    p = open_page(b, 1280, failedCount=None); assert p.locator("#nav small.badge").count() == 0, "no badge when unknown (null)"
    p = open_page(b, 1280, seerr=False); assert nav_labels(p) == [l for l in LABELS if l != "Requests"], nav_labels(p)
def t_ac3(b):
    for w in (1280, 390):
        p = open_page(b, w); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow")
        rows = p.locator(".rrow"); assert rows.count() == 2
        r0 = rows.nth(0).inner_text(); assert "Ray Gunn" in r0 and "2026" in r0 and "Movie" in r0 and "killiantelleria" in r0 and "3 h ago" in r0, r0
        r1 = rows.nth(1).inner_text(); assert "Orbit Crew" in r1 and "TV" in r1 and "ana" in r1 and "2 days ago" in r1, r1
        assert rows.nth(0).locator("button:text-is('Retry')").count() == 1 and p.locator("#hact button:text-is('Retry all')").count() == 1
        txt = p.inner_text("#content"); assert "Next" in txt and "Sun 20 Dec, 08:00" in txt and "run now (request #51)" in txt and "Seerr said no" in txt, txt
        gets = S["gets"].count("/api/seerr-requests"); rows.nth(0).locator("button:text-is('Retry')").click()
        assert "Sent again" in toast(p); p.wait_for_function("document.querySelectorAll('.rrow').length===1")
        assert posted("/api/seerr-retry") == [{"id": 57}] and S["gets"].count("/api/seerr-requests") > gets, "reload after retry"
        assert p.locator("#nav small.badge").inner_text() == "1", "badge follows the list"
        p.click("#hact button:text-is('Retry all')"); p.wait_for_selector(".empty:has-text('Nothing failed')"); assert posted("/api/seerr-retry")[-1] == {}
        p = open_page(b, w, mode="empty"); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".empty:has-text('Nothing failed')"); assert "run now (request #51)" in p.inner_text("#content")
        p = open_page(b, w, mode="error"); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".empty:has-text('error')")
        assert "Seerr said 401" in p.inner_text("#content") and "run now (request #51)" in p.inner_text("#content"), "error state keeps the history"
def t_ac4(b):
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Settings')"); p.wait_for_selector(".tabs")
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
        p = open_page(b, w); p.click("#nav .nav:has-text('Settings')")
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
def t_ac7(b):
    p = open_page(b, 390); views = [("shows", lambda: None), ("requests", lambda: p.click("#nav .nav:has-text('Requests')"))]
    for name, go in views:
        go(); p.wait_for_timeout(150); assert no_h_scroll(p), name + " scrolls sideways"; assert not short_controls(p), (name, short_controls(p))
    p.click("#nav .nav:has-text('Settings')")
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); p.wait_for_timeout(150)
        assert no_h_scroll(p), tab + " scrolls sideways"; assert not short_controls(p), (tab, short_controls(p))
    ov = p.evaluate("(()=>{const t=document.querySelector('.tabs');return [getComputedStyle(t).overflowX,t.scrollWidth>t.clientWidth]})()"); assert ov == ["auto", True], ov
    assert not small_hits(p), small_hits(p)   # settings toggles
    p = open_page(b, 390); assert not small_hits(p), ("cards", small_hits(p)); p.click(".poster .open >> nth=0"); p.wait_for_selector("#drawer.show"); assert not small_hits(p), ("drawer", small_hits(p)); p.click("#drawer button:text-is('Close')")
    p = open_page(b, 390, split=True); p.click("#nav .nav:has-text('Organise')"); p.wait_for_selector("#content .panel .opt"); assert not small_hits(p), ("organise", small_hits(p))
    q = open_page(b, 1280); q.click("#nav .nav:has-text('Settings')"); q.click(TABBAR + ":text-is('Connections')"); assert no_h_scroll(q)
    assert q.evaluate("(()=>{const r=document.querySelector('.panel').getBoundingClientRect();return r.width<=760.5})()")
def t_ac8(b):
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Settings')"); p.click(TABBAR + ":text-is('Connections')")
    for l in ("Seerr API key", "Plex token"): assert p.input_value("input[aria-label='%s']" % l) == "" and p.get_attribute("input[aria-label='%s']" % l, "type") == "password"
    assert "saved (type to replace)" in p.get_attribute("input[aria-label='Seerr API key']", "placeholder")
    def leaks(): return p.evaluate("(k)=>document.body.innerText.includes(k)||document.documentElement.outerHTML.includes(k)||[...document.querySelectorAll('input,textarea,select')].some(e=>(e.value||'').includes(k)||(e.placeholder||'').includes(k))", FAKE_KEY)
    for tab in TABS:
        p.click(TABBAR + ":text-is('%s')" % tab); p.wait_for_selector(".panel"); assert not leaks(), "a key-shaped value from /api/all is rendered on " + tab
    p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert not leaks(), "key rendered on Requests"
    # the library pages still work: pick, clean dialog, back
    p.click("#nav .nav:has-text('TV shows')"); p.wait_for_selector(".poster"); assert p.locator(".poster").count() == 2 and "3 ticked" in p.inner_text("#bar")
    p.click("#bar button:text-is('Untick all')"); assert "0 ticked" in p.inner_text("#bar"); p.click("#bar button:text-is('Tick all 3')"); p.click("#bar button.primary"); p.wait_for_selector("#modal.show")
    assert "Move 3 files to Junk?" in p.inner_text("#modal"); p.click("#modal button:text-is('Cancel')")
    p.click(".poster .open >> nth=0"); p.wait_for_selector("#drawer.show"); p.click("#drawer button:text-is('Close')")
    p.click("#nav .nav:has-text('Junk')"); assert "Junk is empty" in p.inner_text("#content")
    p.click("#nav .nav:has-text('Movies')"); assert "This library is clean" in p.inner_text("#content")
    p.click("#nav .nav:has-text('Organise')"); p.wait_for_selector("#content .panel, #content .empty")
    assert not p.errors, p.errors

def t_fix_time(b):   # Seerr's createdAt is UTC: "3 h ago" must not depend on the browser's time zone
    for tz in ("Pacific/Auckland", "America/Los_Angeles", "UTC"):
        for zone in (True, False):   # with the Z, and an old-style string with no zone designator (read as UTC)
            S.clear(); fr = fresh(); fr["failed"][0]["created"] = ago(zone=zone, hours=3); fr["failed"][1]["created"] = ago(zone=zone, days=2)
            p = open_page(b, 1280, tz=tz); S.update(fr); p.click("#nav .nav:has-text('Settings')"); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow")
            t = p.inner_text("#content"); assert "3 h ago" in t and "2 days ago" in t, (tz, zone, t)
    off = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3) + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%S+05:30")
    p = open_page(b, 1280, tz="Pacific/Auckland"); S["failed"][0]["created"] = off; p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert "3 h ago" in p.inner_text(".rrow >> nth=0"), "an explicit +hh:mm offset is honoured"
    p = open_page(b, 1280, tz="Pacific/Auckland"); S["failed"][0]["created"] = "+2026-bad"; S["failed"][0].pop("requestedBy")
    p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); t = p.inner_text(".rrow >> nth=0"); assert "Requested by someone" in t and "NaN" not in t and "undefined" not in t and "2026-bad" not in t, t
def t_fix_messages(b):
    p = open_page(b, 1280, secretsError="Seerr address must look like http://192.168.1.20:5055"); settings(p, "Connections"); p.fill("input[aria-label='Seerr API key']", "x"); p.click("#bar button:text-is('Save')")
    assert "Settings saved, connections not" in toast(p) and "must look like" in p.inner_text("#toast"); assert "Unsaved changes" in p.inner_text("#bar"), "stays unsaved when connections failed"
    p.click(TABBAR + ":text-is('Cleaning')"); assert "Unsaved changes" in p.inner_text("#bar")
def t_fix_preview(b):
    p = open_page(b, 1280, readOnly=True); assert p.locator("#hact button:text-is('Update Plex')").is_disabled(); settings(p, "Cleaning")
    assert p.locator("#bar button:text-is('Save')").is_disabled() and "preview" in p.inner_text("#bar").lower(), p.inner_text("#bar")
    p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert p.locator(".rrow button").first.is_disabled()
def t_fix_requests(b):
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert p.locator("#content button:text-is('Retry schedule')").count() == 1
    p = open_page(b, 1280, mode="partial"); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".panel"); assert not p.errors, p.errors
    assert "Nothing failed" in p.inner_text("#content")   # a reply with no failed / history arrays must not break the page
def t_fix_slow_retry(b):   # Retry pressed, then the owner leaves while Seerr is slow: the new page keeps its own header
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); S["retryDelay"] = 1.5
    p.locator(".rrow button:text-is('Retry')").first.click(); p.click("#nav .nav:has-text('Movies')"); p.wait_for_timeout(2500)
    assert p.inner_text("#title") == "Movies" and p.locator("#hact button:text-is('Retry all')").count() == 0 and "Seerr requests that failed" not in p.inner_text("#sub"), (p.inner_text("#title"), p.inner_text("#sub"))
    assert not p.errors, p.errors
def t_fix_save_pending(b):   # after a good save the bar says All saved at once, even while /api/all is still slow
    p = open_page(b, 1280); settings(p, "Cleaning"); p.click("label.opt:has-text('Extras') input"); S["allDelay"] = 2.5; p.click("#bar button:text-is('Save')")
    p.wait_for_selector("#bar:has-text('All saved')", timeout=1500); assert p.locator("#bar button:text-is('Save')").is_enabled() and "Saving" not in p.inner_text("#bar"), p.inner_text("#bar")
def t_r3_feedback(b):
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); S["retryDelay"] = 1.5
    p.locator(".rrow button:text-is('Retry')").first.click()
    assert p.locator(".rrow button:text-is('Sending...')").count() == 1 and p.locator("#hact button:text-is('Retry all')").is_disabled(), "pressed button says Sending..."
    assert "This can take a few seconds per request" in p.inner_text("#content")
    t = toast(p); assert t == "Sent again", t
    p.wait_for_selector(".rrow button:text-is('Retry')"); assert "few seconds per request" not in p.inner_text("#content"), "note gone after the reload"
    p.evaluate("document.getElementById('toast').classList.remove('show')"); p.click("#hact button:text-is('Retry all')"); assert p.locator("#hact button:text-is('Sending all...')").count() == 1; t = toast(p); assert t.startswith("Sent again: 1"), t
    S["failed"] = fresh()["failed"]; S["retryFail"] = True; p.click("#nav .nav:has-text('Movies')"); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); p.evaluate("document.getElementById('toast').classList.remove('show')")
    p.locator(".rrow button:text-is('Retry')").first.click(); t = toast(p); assert t == "Could not send request again", t
    hist = p.inner_text("#content"); assert "found 2, sent again 2" in hist and "Could not reach Seerr" in hist, hist
    rows = [r for r in p.locator(".opt").all_inner_texts()]; r3 = [r for r in rows if "2026-12-17" in r][0]; assert "found 1, sent again 1" in r3 and "still failed" not in r3, r3
    assert "still failed" in [r for r in rows if "2026-12-18" in r][0]
def t_r3_errorbox(b):
    for mode, head in (("error", "Seerr returned an error"), ("slow", "Seerr did not answer"), ("toolong", "Seerr did not answer")):
        p = open_page(b, 1280, mode=mode); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".alert"); assert p.inner_text(".alert b") == head, (mode, p.inner_text(".alert b"))
    n = S["gets"].count("/api/seerr-requests"); S["mode"] = "failed"; p.click(".alert button:text-is('Try again')"); p.wait_for_selector(".rrow"); assert S["gets"].count("/api/seerr-requests") > n and p.locator(".alert").count() == 0
def t_r3_total(b):
    p = open_page(b, 1280, total=120); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert "Showing 2 of 120 failed requests" in p.inner_text("#content")
    p = open_page(b, 1280); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert "Showing" not in p.inner_text("#content")
    p = open_page(b, 1280, total=2); p.click("#nav .nav:has-text('Requests')"); p.wait_for_selector(".rrow"); assert "Showing" not in p.inner_text("#content")
def t_r3_menu(b):
    p = open_page(b, 390); fade = p.evaluate("(()=>{const a=document.getElementById('nav');return [a.classList.contains('more'),getComputedStyle(a,'::after').content,a.scrollWidth>a.clientWidth]})()"); assert fade[0] and fade[1] != "none" and fade[2], fade
    p = open_page(b, 390, hash="#settings"); p.wait_for_timeout(300)
    vis = p.evaluate("(()=>{const a=document.getElementById('nav').getBoundingClientRect(),n=document.querySelector('#nav .nav.on').getBoundingClientRect();return [n.left>=a.left-1,n.right<=a.right+1,document.querySelector('#nav .nav.on span').textContent]})()"); assert vis == [True, True, "Settings"], vis
    p.evaluate("document.getElementById('nav').scrollLeft=9999"); p.wait_for_timeout(100); assert not p.evaluate("document.getElementById('nav').classList.contains('more')"), "no fade once scrolled to the end"
    q = open_page(b, 1280); assert not q.evaluate("document.getElementById('nav').classList.contains('more')")
def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    failed = []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM") or None)   # PW_CHROMIUM: path of an already installed chrome.exe
            for name, fn in list(globals().items()):
                if not name.startswith(("t_ac", "t_fix", "t_r3")): continue
                try: fn(b); print("ok   ", name)
                except Exception as e: failed.append(name); print("FAIL ", name, "-", type(e).__name__, str(e).splitlines()[0][:300] if str(e) else traceback.format_exc().splitlines()[-3])
            b.close()
    finally:
        srv.shutdown()
    print("ALL UI TESTS PASSED" if not failed else "UI TESTS FAILED: " + ", ".join(failed)); sys.exit(1 if failed else 0)
if __name__ == "__main__": main()
