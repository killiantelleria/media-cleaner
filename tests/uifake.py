"""Shared fake server and helpers for the page tests (tests/test_ui.py runs every tests/test_ui_*.py).

A small FAKE server: it serves the page files (app/ui.html and app/ui/<name>.js|css), stands in for the kNAS files (/_knas/*) and
answers the /api/* calls with fixed JSON that follows the MC-UX-1 contract (seerr-requests, seerr.failed, version). No real app,
no Seerr, no Plex, no secrets, no internet. Fixture overrides: open_page(b, w, tv=[...], movies=[...], junk=[...]).
Navigation goes through goto(page, label), which opens the phone menu first when a visible #menubtn exists."""
import datetime as dt, json, os, re, sys, threading, time, traceback, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ThreadingHTTPServer.request_queue_size = 256   # the stdlib listen backlog is 5: on a loaded machine Chromium's parallel requests got ERR_CONNECTION_REFUSED and random tests failed
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.join(HERE, "..", "app")
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("SKIP: playwright is not installed (pip install playwright)"); sys.exit(0)
PORT = int(os.environ.get("UI_TEST_PORT", "8792")); BASE = "http://127.0.0.1:%d/" % PORT
FAKE_KEY = "FAKEKEY-do-not-render-0001"   # an obvious fake: it must never show up in the page
LEAK = "()=>[...document.querySelectorAll('input,textarea')].map(e=>e.value+' '+(e.placeholder||'')).join(' ')+' '+document.documentElement.outerHTML"   # page.evaluate(LEAK) text: no key-shaped value may be in it
CONSOLE_ERRORS, CLIENT_ERRORS = [], []    # collected over the whole run, checked by the runner (no console error, no api/clienterror post)

TOKENS = ":root{--canvas:#f7f7f5;--surface:#fff;--sunken:#efefec;--line:#dcdcd6;--ink:#16181d;--muted:#5b6068;--subtle:#8a8f98;--accent:#4f46e5;--accent-hover:#4338ca;--accent-soft:#eceafd;--on-accent:#fff;--positive:#1a7f4b;--warning:#b45309;--negative:#b42318;--scrim:rgba(0,0,0,.4);--overlay-shadow:0 8px 30px rgba(0,0,0,.2);--r1:4px;--r2:6px;--r3:10px;--font:system-ui,sans-serif;--mono:ui-monospace,monospace}"
KBAR = "body::before{content:'kNAS';display:block;height:52px;background:#111;color:#fff;padding:16px;font-size:14px}"
KNAS_JS = "window.KNAS={patchFetch(){},init(){return Promise.resolve()},whenSignedOut:null,noticeTarget:''};"

def ago(zone=True, **kw):   # Seerr's createdAt is UTC; the contract sends the full ISO string with the Z
    t = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(**kw)); return t.strftime("%Y-%m-%dT%H:%M:%S.000Z") if zone else t.strftime("%Y-%m-%dT%H:%M")
def audio(**kw):   # GET /api/audio
    return {**{"on": False, "connected": {"sonarr": True, "radarr": True}, "readOnly": False, "next": "", "job": {"status": "idle"}, "history": [], "failures": []}, **kw}
def downloads(**kw):   # GET /api/downloads
    return {**{"connected": {"qbit": True, "sonarr": True, "radarr": True}, "auto": False, "readOnly": False, "running": False, "checked": ago(minutes=2), "error": "",
               "summary": {"ok": True}, "items": [], "log": []}, **kw}
def fresh():
    return {"downloads": downloads(), "audio": audio(), "audioNext": [], "arr": True, "next": "", "plex": True, "seerr": True, "failedCount": 2, "mode": "failed", "readOnly": False, "calls": [], "gets": [],
            "version": {"number": "1.1.0", "build": "3f9c2a1", "deployed": "2026-12-20 09:14"},
            "failed": [{"id": 57, "title": "Ray Gunn", "year": "2026", "type": "movie", "requestedBy": "killiantelleria", "created": ago(hours=3)},
                       {"id": 58, "title": "Orbit Crew", "year": "2024", "type": "tv", "requestedBy": "ana", "created": ago(days=2)}],
            "history": [{"when": "2026-12-19 08:00", "how": "schedule", "found": 2, "retried": 2, "stillFailed": 0, "note": ""},
                        {"when": "2026-12-18 08:00", "how": "run now (request #51)", "found": 1, "retried": 0, "stillFailed": 1, "note": "Seerr said no"},
                        {"when": "2026-12-17 08:00", "how": "run now", "found": 1, "retried": 1, "stillFailed": 5, "note": ""},
                        {"when": "2026-12-16 08:00", "how": "schedule", "ok": False, "found": 0, "retried": 0, "stillFailed": 0, "note": "Seerr did not answer"}],
            "settings": {"low": {"junk": True, "image": True, "sample": True, "folder": True, "extra": False, "other": False}, "extensions": [".nfo", ".txt"], "keep": [],
                         "schedule": {"on": False, "every": "weekly", "day": 6, "time": "05:00"}, "purgeDays": 0, "limit": 2000, "plexTrash": True, "plexAuto": True,
                         "seerrRetry": {"on": True, "time": "08:00"}, "dupGood": [720, 1080], "dupSource": True, "dupHevc": True, "dupSize": "smaller",
                         "audioDefault": False, "audioPreferred": "eng", "audioKeep": ["spa"],
                         "dlAuto": False, "dlEvery": 10, "dlPrivate": False, "dlRules": {"stalled": {"on": True, "strikes": 3, "hours": 24}, "metadata": {"on": True, "strikes": 3, "hours": 24},
                         "failed": {"on": True, "strikes": 3, "hours": 24}, "slow": {"on": False, "strikes": 3, "kbps": 100}, "seeding": {"on": False}}}}
S = fresh()
def tv_file(p, g, size, cat): return {"path": p, "group": g, "year": "", "folder": "S01", "name": "S01/" + p.split("/")[-1], "size": size, "cat": cat}

def all_json():
    seerr = {"set": S["seerr"], "last": S["history"][0], "next": "Sun 20 Dec, 08:00", "failed": S["failedCount"] if S["seerr"] else None}
    tv = [tv_file("media/tv/Show A/S01/readme.txt", "Show A", 10, "junk"), tv_file("media/tv/Show A/S01/x.nfo", "Show A", 10, "junk"), tv_file("media/tv/Show B/S01/ad.png", "Show B", 10, "image")]
    d = {"tv": S.get("tv", tv), "movies": S.get("movies", []), "junk": S.get("junk", []), "disk": {"used": 10**12, "total": 2 * 10**12}, "readOnly": S["readOnly"], "settings": S["settings"], "runs": [],
         "languages": {"eng": "English", "spa": "Spanish", "fre": "French", "ger": "German", "ita": "Italian", "por": "Portuguese", "jpn": "Japanese"},
         "plex": {"set": S["plex"]}, "conn": {"seerrUrl": "http://192.168.1.20:5055" if S["seerr"] else "", "seerrSet": S["seerr"], "seerrKey": FAKE_KEY, "plexToken": FAKE_KEY, "plexUrl": "http://192.168.1.20:32400" if S["plex"] else "", "plexSet": S["plex"]},
         "seerr": seerr, "ignored": [], "next": S["next"]}
    d["conn"].update(sonarrUrl="http://192.168.1.20:8989" if S["arr"] else "", sonarrSet=S["arr"], radarrUrl="http://192.168.1.20:7878" if S["arr"] else "", radarrSet=S["arr"])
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
        files = {"/": ("ui.html", "text/html"), "/logo.svg": ("logo.svg", "image/svg+xml"), "/favicon.svg": ("favicon.svg", "image/svg+xml")}
        m = re.fullmatch(r"/ui/([a-z]+)\.(js|css)", p)   # the same allow-list as app.py: /ui/<name>.js|css, lower-case names only
        if m and os.path.isfile(os.path.join(APP, "ui", m.group(1) + "." + m.group(2))): files[p] = ("ui/" + m.group(1) + "." + m.group(2), "text/css" if m.group(2) == "css" else "text/javascript")
        if p in files:
            with open(os.path.join(APP, files[p][0]), "rb") as f: return self.send(f.read(), files[p][1])
        if p == "/_knas/knas.js": return self.send(KNAS_JS, "text/javascript")
        if p == "/_knas/theme.js": return self.send("", "text/javascript")
        if p == "/_knas/tokens.css": return self.send(TOKENS, "text/css")
        if p == "/_knas/kbar.css": return self.send(KBAR, "text/css")
        if p == "/api/all":
            time.sleep(S.get("allDelay", 0)); return self.send(json.dumps(all_json()))
        if p == "/api/audio":
            if S["audioNext"]: S["audio"]["job"] = S["audioNext"].pop(0)   # one step of a running job per look
            return self.send(json.dumps(S["audio"]))
        if p == "/api/downloads": return self.send(json.dumps(S["downloads"]))
        if p == "/api/remove": return self.send(json.dumps(S["remove"]))
        if p == "/api/languages":   # as app.py languages_view: a page of what the last scan read
            get = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query)); rows = S.get("langRows", [])
            shown = [r for r in rows if (get.get("view") == "all" or r["fix"]) and get.get("q", "").lower() in (r["title"] + " " + r["detail"]).lower()]
            n = S.get("langLimit", 100); off = max(0, min(int(get.get("offset", 0)), (len(shown) - 1) // n * n))
            return self.send(json.dumps({"items": shown[off:off + n], "fix": sum(r["fix"] for r in rows), "all": len(rows), "total": len(shown), "offset": off, "limit": n, "scanned": S.get("scanned", True)}))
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
        if self.path == "/api/clienterror": CLIENT_ERRORS.append(body)
        if self.path == "/api/seerr-retry":
            time.sleep(S.get("retryDelay", 0))
            if S.get("retryFail"): return self.send(json.dumps({"done": 0, "stillFailed": len(S["failed"]), "errors": []}))
            if "id" in body: S["failed"] = [r for r in S["failed"] if r["id"] != body["id"]]
            else: S["failed"] = []
            S["failedCount"] = len(S["failed"])
            return self.send(json.dumps({"done": 1, "stillFailed": len(S["failed"]), "errors": []}))
        if self.path == "/api/settings": S["settings"] = body
        if self.path == "/api/remove-preview": return self.send(json.dumps(S["plan"]))
        if self.path == "/api/remove": return self.send(json.dumps({"done": len(body["ids"]), "errors": []}))
        if self.path == "/api/ignore" and body.get("lib") == "downloads": return self.send(json.dumps({"done": len(body["paths"]), "errors": [], "keys": ["qbit:" + i for i in body["paths"]]}))
        if self.path == "/api/downloads-act" and S.get("actError"): return self.send(json.dumps({"done": 0, "errors": [S["actError"]]}))
        if self.path == "/api/qbit-test": return self.send(json.dumps({"done": 1, "errors": [], "version": "v5.0.0", "torrents": 3}))
        if self.path == "/api/audio-stop": S["audioNext"] = list(S.get("afterStop", []))
        if self.path in ("/api/sonarr-test", "/api/radarr-test"): return self.send(json.dumps({"done": 1, "version": "4.0.1", "errors": []}))
        if self.path in ("/api/audio-preview", "/api/audio-run") and S.get("audioError"): return self.send(json.dumps({"done": 0, "errors": [S["audioError"]]}))
        if self.path == "/api/audio-default":
            if S.get("audioDefaultError"): return self.send(json.dumps({"done": 0, "errors": [S["audioDefaultError"]]}))
            return self.send(json.dumps({"done": 1, "errors": [], "skipped": 0}))
        if self.path == "/api/secrets" and S.get("secretsError"): return self.send(json.dumps({"done": 0, "errors": [S["secretsError"]]}))
        if self.path == "/api/plex-scan": return self.send(json.dumps({"done": 2, "errors": []}))
        if self.path == "/api/plex-test": return self.send(json.dumps({"libraries": 2, "errors": []}))
        if self.path == "/api/seerr-test": return self.send(json.dumps({"who": "admin", "failed": 2, "errors": []}))
        self.send(json.dumps({"done": 1, "errors": []}))

def posted(path): return [b for p, b in S["calls"] if p == path]
LABELS = ["TV shows", "Movies", "Junk", "Organise", "Languages", "Downloads", "Remove", "Requests", "Settings"]
TABS = ["Cleaning", "Duplicates", "Audio language", "Downloads", "Connections", "Seerr retry", "Logs", "About"]
TABBAR = ".tabs [role=tab]"

def open_page(browser, width, tz=None, hash="", **state):
    S.clear(); S.update(fresh()); S.update(state)
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width < 700 else 900}, timezone_id=tz)   # no touch: the strictest case for the 44 px rule
    ctx.set_default_timeout(8000); page = ctx.new_page(); errors = []; page.on("pageerror", lambda e: errors.append(str(e))); page.errors = errors
    page.on("console", lambda m: m.type == "error" and CONSOLE_ERRORS.append(m.text))
    page.goto(BASE + hash); page.wait_for_selector("#nav .nav"); page.wait_for_selector(".tabs" if hash == "#settings" else ".poster")
    return page
def goto(page, label):   # menu navigation: on phones a later release hides the menu behind #menubtn; open it first when it is there
    if page.locator("#menubtn").is_visible(): page.click("#menubtn")
    page.click("#nav .nav:has-text('%s')" % label)
def nav_labels(page): return page.eval_on_selector_all("#nav .nav", "els=>els.map(e=>e.querySelector('span').textContent)")
def settings(page, tab="Cleaning"):
    goto(page, "Settings"); page.click(TABBAR + ":text-is('%s')" % tab); page.wait_for_selector(".panel")
def toast(page): page.wait_for_selector("#toast.show"); return page.inner_text("#toast")
def no_h_scroll(page): return page.evaluate("document.documentElement.scrollWidth<=innerWidth && document.body.scrollWidth<=innerWidth")
def short_controls(page):
    return page.evaluate("""()=>[...document.querySelectorAll('button,a.btn,[role=tab],select,input.field,summary,.search input')].filter(e=>e.offsetParent&&!e.closest('[hidden]')).map(e=>[e.tagName+':'+(e.textContent||e.ariaLabel||'').trim().slice(0,30),e.getBoundingClientRect().height]).filter(([n,h])=>h<43.5)""")

def small_hits(page):   # every visible tick box must sit in a 44 px hit area (its label or the card's .pick), not just its 22 px square
    return page.evaluate("""()=>[...document.querySelectorAll('input[type=checkbox]')].filter(e=>e.offsetParent).map(e=>{const h=e.closest('label,.pick')||e,r=h.getBoundingClientRect();return [e.ariaLabel||'?',h===e?'bare':h.className,Math.round(r.width),Math.round(r.height)]}).filter(([n,k,w,h])=>w<43.5||h<43.5)""")
