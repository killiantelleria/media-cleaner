"""Run: python tests/test_audio.py  (default audio track; throwaway folder, no internet).
ffprobe, mkvpropedit and ffmpeg are FAKED: a "video" here is a small JSON file that lists its tracks, and the fake tools read
and rewrite that JSON. Sonarr, Radarr and Plex are fake HTTP servers on 127.0.0.1, so the app's own clients are exercised."""
import datetime, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
d = tempfile.mkdtemp()
os.environ.update(DATA_DIR=d, CONFIG_DIR=os.path.join(d, "cfg"), TRUSTED_GATE="127.0.0.1", POSTERS_ONLINE="0")
for name in ("SONARR_URL", "SONARR_API_KEY", "RADARR_URL", "RADARR_API_KEY", "PLEX_URL", "PLEX_TOKEN"): os.environ.pop(name, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")); sys.dont_write_bytecode = True
import app
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# --- fake tools ----------------------------------------------------------------
CALLS = []                # every tool call: (tool, file it worked on)
BREAK = {}                # "ffmpeg" / "mkvpropedit": "exit" (fails), "lose" (drops a track), "short" (cuts the film)
DURING = []               # callables run while ffmpeg "works"
PROBED, EDITING = [], []  # callables run once: after the first look at a file, and while mkvpropedit edits
FFMPEG = []               # every ffmpeg command line
FREE = [10**15]           # what the disk says is free

def a(lang, default=False, title="", **flags):
    return {"codec_type": "audio", "tags": {"language": lang, **({"title": title} if title else {})}, "disposition": {"default": int(default), **{k: 1 for k in flags}}}

def mk(rel, *audio, old=True, duration=100.0, dv=False):
    p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump({**({"dv": True} if dv else {}), "duration": duration, "streams": [{"codec_type": "video", "disposition": {"default": 1}}] + list(audio)}, f)
    if old: os.utime(p, (time.time() - 3600,) * 2)
    return p

def media(rel):
    with open(os.path.join(d, rel), encoding="utf-8") as f: return json.load(f)
def raw(rel):
    with open(os.path.join(d, rel), "rb") as f: return f.read()
def defaults(rel): return [s["disposition"]["default"] for s in media(rel)["streams"] if s["codec_type"] == "audio"]
def there(rel): return os.path.exists(os.path.join(d, rel))
def temps(): return [n for _, _, files in os.walk(d) for n in files if n.startswith(".audiodefault-tmp")]

def done(code=0, out="", err=""): return subprocess.CompletedProcess([], code, out, err)

def fake_run(cmd, **kw):
    tool = cmd[0]
    if tool == "ffprobe":
        path = cmd[-1]; CALLS.append((tool, os.path.basename(path)))
        try:
            with open(path, encoding="utf-8") as f: doc = json.load(f)
        except ValueError:
            return done(1, "", "Invalid data found when processing input")
        while PROBED: PROBED.pop(0)()
        return done(0, json.dumps({"streams": [dict(s, index=i) for i, s in enumerate(doc["streams"])], "format": {"duration": str(doc["duration"])}}))
    how = BREAK.get(tool)
    if tool == "mkvpropedit":
        path = cmd[2]; CALLS.append((tool, os.path.basename(path)))
        if how == "exit": return done(2, "Error: the file is not a Matroska file", "")
        with open(path, encoding="utf-8") as f: doc = json.load(f)
        audio = [s for s in doc["streams"] if s["codec_type"] == "audio"]
        while EDITING: EDITING.pop(0)()
        for i, word in enumerate(cmd):
            if word == "--edit": audio[int(cmd[i + 1].split(":a")[1]) - 1]["disposition"]["default"] = int(cmd[i + 3].split("=")[1])
        if how in ("lose", "short"):
            BREAK.pop(tool)   # only the change itself goes wrong, not the putting back
            if how == "lose": doc["streams"].pop()
            else: doc["duration"] -= 30
        with open(path, "w", encoding="utf-8") as f: json.dump(doc, f)
        return done()
    if tool == "ffmpeg":
        src, out = cmd[cmd.index("-i") + 1], cmd[-1]; CALLS.append((tool, os.path.basename(src))); FFMPEG.append(cmd)
        assert os.path.basename(out).startswith(".") and os.path.dirname(out) == os.path.dirname(src), "a hidden temp file beside the film"
        assert cmd[cmd.index("-c") + 1] == "copy" and cmd[cmd.index("-map") + 1] == "0", "streams are copied, never re-encoded or dropped"
        with open(src, encoding="utf-8") as f: doc = json.load(f)
        audio = [s for s in doc["streams"] if s["codec_type"] == "audio"]
        for i, word in enumerate(cmd):
            if word.startswith("-disposition:a:"):
                assert cmd[i + 1] in ("+default", "-default"), "only the default flag is touched: commentary and description flags stay"
                audio[int(word.rsplit(":", 1)[1])]["disposition"]["default"] = int(cmd[i + 1] == "+default")
        if how == "lose": doc["streams"].pop()
        if how == "short": doc["duration"] -= 30
        if how == "nodv": doc.pop("dv", None)
        if how == "retag": doc["streams"][0]["codec_tag_string"] = "hev1"
        with open(out, "w", encoding="utf-8") as f: json.dump(doc, f)
        for fn in DURING: fn()
        return done(1, "", "Conversion failed!") if how == "exit" else done()
    raise AssertionError(cmd)

app.subprocess.run = fake_run
app.shutil.which = lambda name, *x: "/usr/bin/" + name
app.shutil.disk_usage = lambda p: type("Usage", (), {"free": FREE[0], "total": 10**15, "used": 0})
def fake_dv(path):   # the fake films say in their JSON whether they carry a Dolby Vision box
    with open(path, encoding="utf-8") as f: return [b"dvvC"] if json.load(f).get("dv") else []
REAL_DV, app.dv_boxes = getattr(app, "dv_boxes", None), fake_dv

# --- fake Sonarr, Radarr, Plex -------------------------------------------------
SERIES, EPISODES, MOVIES, SHOWS, PUTS, GETS = [], {}, [], [], [], []

class Arr(BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def out(self, obj, code=200):
        body = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        GETS.append(self.path)
        if self.path.startswith("/library/"):
            if self.headers.get("X-Plex-Token") != "plex-key": return self.out({}, 401)
            if self.path == "/library/sections": return self.out({"MediaContainer": {"Directory": [{"key": "1", "type": "movie"}, {"key": "2", "type": "show"}]}})
            if self.path.startswith("/library/sections/2/all"): return self.out({"MediaContainer": {"Metadata": SHOWS}})
            return self.out({"MediaContainer": {}})
        if self.headers.get("X-Api-Key") not in ("sonarr-key", "radarr-key"): return self.out({}, 401)
        if self.path == "/api/v3/system/status": return self.out({"version": "4.0.1", "appName": "Sonarr"})
        if self.path == "/api/v3/series": return self.out(SERIES)
        if self.path.startswith("/api/v3/episodefile?seriesId="): return self.out(EPISODES.get(int(self.path.rsplit("=", 1)[1]), []))
        if self.path == "/api/v3/movie": return self.out(MOVIES)
        self.out({}, 404)
    def do_PUT(self):
        PUTS.append((self.path, self.headers.get("X-Plex-Token"))); self.out({})

srv = ThreadingHTTPServer(("127.0.0.1", 0), Arr); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port

def connect():
    r = app.save_secrets({"sonarrUrl": BASE, "sonarrKey": "sonarr-key", "radarrUrl": BASE, "radarrKey": "radarr-key"}); assert r["done"] == 1, r

def series(sid, title, language, *files, tvdb=None):
    """files: relative to the series folder. Sonarr sees the library as /arr/tv: another mount than ours."""
    SERIES.append({"id": sid, "title": title, "path": "/arr/tv/" + title, "tvdbId": tvdb or 1000 + sid, "statistics": {"episodeFileCount": len(files)},
                   **({"originalLanguage": {"name": language}} if language else {})})
    EPISODES[sid] = [{"path": "/arr/tv/%s/%s" % (title, f), "size": 1, "dateAdded": "x"} for f in files]

def movie(title, language, name):
    MOVIES.append({"title": title, "year": 2000, "path": "/arr/movies/%s (2000)" % title, "originalLanguage": {"name": language},
                   "movieFile": {"relativePath": name, "size": 1, "dateAdded": "x"}})

def reset():
    del SERIES[:], MOVIES[:], CALLS[:], SHOWS[:], PUTS[:], GETS[:], DURING[:]
    EPISODES.clear(); BREAK.clear(); app.AUDIO.clear(); del PROBED[:], EDITING[:], FFMPEG[:]; FREE[0] = 10**15
    for folder in ("media", "outside", "cfg"):
        shutil.rmtree(os.path.join(d, folder), ignore_errors=True)
    os.makedirs(os.path.join(d, "media/tv")); os.makedirs(os.path.join(d, "media/movies"))
    connect()

def wait_done():
    end = time.time() + 20
    while app.AUDIO.get("status") == "running":
        assert time.time() < end, app.AUDIO
        time.sleep(0.01)
    return dict(app.AUDIO)

def go(mode="run", how="run now"):
    r = app.start_audio(mode, how); assert r == {"done": 1, "errors": []}, r
    return wait_done()

ENG, SPA = "media/tv/Home Show/S01/", "media/tv/Casa/S01/"

# --- off by default ------------------------------------------------------------
reset()
assert app.DEFAULTS["audioDefault"] is False and app.settings()["audioDefault"] is False
assert app.clean_settings({})["audioDefault"] is False and app.clean_settings({"audioDefault": True})["audioDefault"] is True

# --- which track ---------------------------------------------------------------
assert app.audio_wanted({"originalLanguage": {"name": "Spanish"}}) == "spa"
for other in ({"originalLanguage": {"name": "English"}}, {"originalLanguage": {"name": "French"}}, {"originalLanguage": None}, {}):
    assert app.audio_wanted(other) == "eng", other
def pick(want, *tracks): return app.audio_pick({"streams": [{"codec_type": "video"}] + list(tracks)}, want)
assert pick("eng", a("spa", True), a("eng")) == 1 and pick("spa", a("eng", True), a("spa")) == 1
assert pick("eng", a("eng", True), a("spa")) is None, "already right"
assert pick("eng", a("spa", True)) is None and pick("spa", a("eng", True), a("fre")) is None, "no track in that language: left alone"
assert pick("eng", a("spa", True), a("eng", title="Director's Commentary"), a("eng")) == 2
assert pick("eng", a("spa", True), a("eng", comment=True), a("eng", visual_impaired=True), a("eng")) == 3
assert pick("eng", a("spa", True), a("eng", title="Audio Description"), a("eng")) == 2
assert pick("spa", a("eng", True), a("spa", title="Audiodescripción"), a("spa", title="Comentarios"), a("spa")) == 3
assert pick("eng", a("spa", True), a("eng", title="Commentary")) == 1, "only a commentary exists: still the right language"
assert pick("spa", a("eng", True), a("es-ES")) == 1 and pick("spa", a("es", True), a("eng")) is None
assert pick("eng", a("eng", True), a("spa", True)) == 0, "two defaults: only one stays"
assert pick("eng", a("spa"), a("eng")) == 1, "no default flag: the first track plays"

# --- paths: Sonarr's and Radarr's view, and nothing outside the libraries ---------
tvroot = os.path.realpath(os.path.join(d, "media/tv"))
assert app.arr_local("tv", "/arr/tv/Casa/S01/a.mkv", "/arr/tv/Casa") == os.path.join(tvroot, "Casa", "S01", "a.mkv")
assert app.arr_local("tv", "D:\\TV\\Casa\\a.mkv", "D:\\TV\\Casa") == os.path.join(tvroot, "Casa", "a.mkv")
same = os.path.join(tvroot, "Kids", "Casa", "a.mkv").replace(os.sep, "/")
assert app.arr_local("tv", same, same.rsplit("/", 1)[0]) == os.path.join(tvroot, "Kids", "Casa", "a.mkv"), "same mount: the path as it is"
for path, folder in (("/arr/tv/Casa/../../../outside/x.mkv", "/arr/tv/Casa"), ("/elsewhere/x.mkv", "/arr/tv/Casa"), ("/arr/tv/x.mkv", "/arr/tv/..")):
    try: app.arr_local("tv", path, folder); raise AssertionError("accepted " + path)
    except ValueError: pass

# --- a run: MKV header edit, MP4 copy, AVI skipped, one-track and no-language files left alone --
reset()
series(1, "Home Show", "English", "S01/Home Show S01E01.mkv", "S01/Home Show S01E02.mp4", "S01/Home Show S01E03.avi", "S01/Home Show S01E04.mkv", "S01/Home Show S01E05.mkv")
series(2, "Casa", "Spanish", "S01/Casa S01E01.mkv")
movie("Film", "French", "Film.m4v")
mk(ENG + "Home Show S01E01.mkv", a("spa", True), a("eng")); mk(ENG + "Home Show S01E02.mp4", a("spa", True), a("eng")); mk(ENG + "Home Show S01E03.avi", a("spa", True), a("eng"))
mk(ENG + "Home Show S01E04.mkv", a("spa", True)); mk(ENG + "Home Show S01E05.mkv", a("spa", True), a("fre"))
mk(SPA + "Casa S01E01.mkv", a("eng", True), a("spa")); mk("media/movies/Film (2000)/Film.m4v", a("fre", True), a("eng"))
untouched = {n: raw(ENG + n) for n in ("Home Show S01E03.avi", "Home Show S01E04.mkv", "Home Show S01E05.mkv")}
job = go()
assert job["status"] == "done" and job["changed"] == 4 and job["failed"] == 0 and job["done"] == job["total"] == 6, job
assert defaults(ENG + "Home Show S01E01.mkv") == [0, 1] and defaults(ENG + "Home Show S01E02.mp4") == [0, 1] and defaults(SPA + "Casa S01E01.mkv") == [0, 1]
assert defaults("media/movies/Film (2000)/Film.m4v") == [0, 1]
assert all(len(media(p)["streams"]) == 3 for p in (ENG + "Home Show S01E01.mkv", ENG + "Home Show S01E02.mp4")), "no track is removed"
assert all(raw(ENG + n) == v for n, v in untouched.items()) and not temps()
assert ("mkvpropedit", "Home Show S01E01.mkv") in CALLS and ("ffmpeg", "Home Show S01E02.mp4") in CALLS and not any("avi" in c[1] for c in CALLS)
view = app.audio_view()
hist = {h["file"]: h for h in view["history"]}
assert len(hist) == 4 and not view["failures"], view
h = hist["Casa S01E01.mkv"]; assert (h["lib"], h["title"], h["detail"], h["from"], h["to"]) == ("tv", "Casa", "S01E01", "English", "Spanish") and h["when"], h
h = hist["Film.m4v"]; assert (h["lib"], h["title"], h["detail"], h["from"], h["to"]) == ("movies", "Film (2000)", "", "French", "English"), h

# --- only new or changed files the next time; the state is on disk, so a restart keeps it ------
del CALLS[:]; job = go(); assert job["changed"] == 0 and job["failed"] == 0 and not CALLS, (job, CALLS)
mk(ENG + "Home Show S01E01.mkv", a("spa", True), a("eng"), duration=200.0)   # replaced by an upgrade
job = go(); assert job["changed"] == 1 and {c[1] for c in CALLS} == {"Home Show S01E01.mkv"}, (job, CALLS)
del CALLS[:]; SERIES[1]["originalLanguage"] = {"name": "English"}   # Sonarr corrected the original language
os.utime(os.path.join(d, SPA, "Casa S01E01.mkv"), (time.time() - 3600,) * 2)   # the first run touched it a moment ago
job = go(); assert job["changed"] == 1 and defaults(SPA + "Casa S01E01.mkv") == [1, 0], (job, CALLS)

# --- a file shared with a download (hard link): the other name stays byte for byte as it was ------
for ext in ("mkv", "mp4"):
    reset(); series(1, "Home Show", "English", "S01/e." + ext)
    mk(ENG + "e." + ext, a("spa", True), a("eng")); os.makedirs(os.path.join(d, "outside"), exist_ok=True)
    os.link(os.path.join(d, ENG, "e." + ext), os.path.join(d, "outside/seed." + ext)); before = raw("outside/seed." + ext)
    assert os.stat(os.path.join(d, ENG, "e." + ext)).st_nlink == 2
    job = go(); assert job["changed"] == 1 and defaults(ENG + "e." + ext) == [0, 1], job
    assert raw("outside/seed." + ext) == before and os.stat(os.path.join(d, "outside/seed." + ext)).st_nlink == 1 and not temps(), ext

# --- failed verification or a failed tool: the original stays as it was, the temp file goes ----------
for ext, tool, how, linked in (("mp4", "ffmpeg", "lose", False), ("mp4", "ffmpeg", "short", False), ("mp4", "ffmpeg", "exit", False),
                               ("mkv", "mkvpropedit", "lose", True), ("mkv", "mkvpropedit", "exit", True)):
    reset(); series(1, "Home Show", "English", "S01/e." + ext); mk(ENG + "e." + ext, a("spa", True), a("eng")); before = raw(ENG + "e." + ext)
    if linked: os.makedirs(os.path.join(d, "outside"), exist_ok=True); os.link(os.path.join(d, ENG, "e." + ext), os.path.join(d, "outside/seed"))
    BREAK[tool] = how; job = go()
    assert job["status"] == "done" and job["failed"] == 1 and job["changed"] == 0, (tool, how, job)
    assert raw(ENG + "e." + ext) == before and (not linked or raw("outside/seed") == before) and not temps(), (tool, how)
    view = app.audio_view(); assert not view["history"] and len(view["failures"]) == 1 and view["failures"][0]["error"] and view["failures"][0]["file"] == "e." + ext, view
    # tried again next time, and the failure goes once it works
    BREAK.clear(); job = go(); view = app.audio_view()
    assert job["changed"] == 1 and not view["failures"] and len(view["history"]) == 1, (tool, how, job, view)
# an MKV edited in place that does not check out gets its old flags back
reset(); series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng")); BREAK["mkvpropedit"] = "short"
job = go(); assert job["failed"] == 1 and defaults(ENG + "e.mkv") == [1, 0] and [c[0] for c in CALLS].count("mkvpropedit") == 2, (job, CALLS)
# replaced (by an upgrade) or moved away while the copy was running: it is not written back
reset(); series(1, "Home Show", "English", "S01/e.mp4"); mk(ENG + "e.mp4", a("spa", True), a("eng"))
DURING.append(lambda: mk(ENG + "e.mp4", a("eng", True), duration=300.0)); job = go()
assert job["failed"] == 1 and media(ENG + "e.mp4")["duration"] == 300.0 and not temps(), job
reset(); series(1, "Home Show", "English", "S01/e.mp4"); mk(ENG + "e.mp4", a("spa", True), a("eng"))
DURING.append(lambda: os.remove(os.path.join(d, ENG, "e.mp4"))); job = go()
assert job["failed"] == 1 and not there(ENG + "e.mp4") and not temps(), job

# --- one bad file does not stop the rest; a missing file is reported; a link out of the library is refused
reset(); series(1, "Home Show", "English", "S01/bad.mkv", "S01/gone.mkv", "S01/good.mkv")
os.makedirs(os.path.join(d, ENG), exist_ok=True)
with open(os.path.join(d, ENG, "bad.mkv"), "w") as f: f.write("not a video")
os.utime(os.path.join(d, ENG, "bad.mkv"), (time.time() - 3600,) * 2); mk(ENG + "good.mkv", a("spa", True), a("eng"))
job = go(); assert job["changed"] == 1 and job["failed"] == 2 and {f["file"] for f in app.audio_view()["failures"]} == {"bad.mkv", "gone.mkv"}, (job, app.audio_view())
reset(); series(1, "Home Show", "English", "S01/e.mkv"); target = mk("outside/e.mkv", a("spa", True), a("eng")); os.makedirs(os.path.join(d, ENG), exist_ok=True)
try: os.symlink(target, os.path.join(d, ENG, "e.mkv")); linked_ok = True
except (OSError, NotImplementedError): linked_ok = False; print("SKIP: no symlinks on this system, the link-escape check did not run")
if linked_ok:
    before = raw("outside/e.mkv"); job = go(); assert job["failed"] == 1 and raw("outside/e.mkv") == before and not CALLS, job

# --- just imported: left for the next run -----------------------------------------------
reset(); series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng"), old=False)
job = go(); assert job["changed"] == 0 and job["waiting"] == 1 and defaults(ENG + "e.mkv") == [1, 0] and not CALLS, job
os.utime(os.path.join(d, ENG, "e.mkv"), (time.time() - 700,) * 2); job = go(); assert job["changed"] == 1 and job["waiting"] == 0, job

# --- preview: lists what would change and touches nothing ----------------------------------
reset(); series(1, "Home Show", "English", "S01/Home Show S01E01.mkv"); series(2, "Casa", "Spanish", "S01/Casa S01E01.mp4", tvdb=77)
mk(ENG + "Home Show S01E01.mkv", a("spa", True), a("eng")); mk(SPA + "Casa S01E01.mp4", a("eng", True), a("spa"))
app.save_secrets({"plexUrl": BASE, "plexToken": "plex-key"}); SHOWS.extend([{"ratingKey": "10", "title": "Casa", "Guid": [{"id": "tvdb://77"}]}, {"ratingKey": "11", "title": "Home Show", "Guid": [{"id": "tvdb://1001"}]}])
before = (raw(ENG + "Home Show S01E01.mkv"), raw(SPA + "Casa S01E01.mp4"))
job = go("preview")
assert job["status"] == "done" and job["mode"] == "preview" and job["changed"] == 3, job
assert sorted((i["title"], i["detail"], i["from"], i["to"]) for i in job["items"]) == [("Casa", "Plex audio preference", "", "Spanish"), ("Casa", "S01E01", "English", "Spanish"), ("Home Show", "S01E01", "Spanish", "English")], job["items"]
assert (raw(ENG + "Home Show S01E01.mkv"), raw(SPA + "Casa S01E01.mp4")) == before and not PUTS and not temps() and {c[0] for c in CALLS} == {"ffprobe"}
assert not os.path.exists(os.path.join(app.CONFIG, "audio.json")) and not os.path.exists(os.path.join(app.CONFIG, "audio-seen.json")), "a preview remembers nothing"

# --- Plex: Spanish-original shows are set to Spanish, once each --------------------------------
job = go(); assert PUTS == [("/library/metadata/10/prefs?audioLanguage=es-ES", "plex-key")], PUTS
assert any(h["detail"] == "Plex audio preference" and h["title"] == "Casa" and h["to"] == "Spanish" for h in app.audio_view()["history"])
del PUTS[:]; go(); assert not PUTS, "only once each"
SHOWS.append({"ratingKey": "12", "title": "Casa 4K", "Guid": [{"id": "tvdb://77"}]}); go(); assert [p for p, _ in PUTS] == ["/library/metadata/12/prefs?audioLanguage=es-ES"]
# Plex not answering does not stop the files
reset(); series(1, "Casa", "Spanish", "S01/c.mkv"); mk(SPA + "c.mkv", a("eng", True), a("spa")); app.save_secrets({"plexUrl": "http://127.0.0.1:1", "plexToken": "plex-key"})
job = go(); assert job["status"] == "done" and job["changed"] == 1 and "Plex" in job["msg"], job
# Sonarr not answering does not stop the films
reset(); movie("Film", "English", "f.mkv"); mk("media/movies/Film (2000)/f.mkv", a("spa", True), a("eng")); app.save_secrets({"sonarrUrl": "http://127.0.0.1:1", "sonarrKey": "sonarr-key"})
job = go(); assert job["changed"] == 1 and "Sonarr" in job["msg"], job

# --- when it cannot start ------------------------------------------------------------------
reset(); app.save_secrets({"clear": ["sonarrKey", "radarrKey"]}); r = app.start_audio("run"); assert r["done"] == 0 and "Sonarr or Radarr" in r["errors"][0], r
reset(); app.READ_ONLY = True
assert app.start_audio("run")["errors"] == ["preview mode: nothing was changed"]
series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng")); job = go("preview"); assert job["changed"] == 1, job
app.READ_ONLY = False
real_which = app.shutil.which; app.shutil.which = lambda n, *x: None if n == "mkvpropedit" else "/usr/bin/" + n
assert "mkvpropedit" in app.start_audio("run")["errors"][0]; app.shutil.which = real_which
reset(); gate = threading.Event(); series(1, "Home Show", "English", "S01/e.mp4"); mk(ENG + "e.mp4", a("spa", True), a("eng")); DURING.append(lambda: gate.wait(10))
assert app.start_audio("run")["done"] == 1
assert "already running" in app.start_audio("run")["errors"][0] and "already running" in app.start_audio("preview")["errors"][0]
for _ in range(500):
    if temps(): break
    time.sleep(0.01)
assert app.audio_view()["job"]["status"] == "running" and app.audio_view()["job"]["total"] == 1
# the cleaner's own lists never show the half-made file
assert temps() and not [i for i in app.scan("tv") if "audiodefault" in i["path"]], app.scan("tv")
# what a restart in the middle finds: the run is marked, and so is the temp file
state = app.read_json("audio.json", {}); assert state["running"] == "run now" and state["tmp"].endswith(".audiodefault-tmp.mp4"), state
gate.set(); wait_done(); state = app.read_json("audio.json", {}); assert not state.get("running") and not state.get("tmp"), state

# --- the ffmpeg command: mp4 muxer also for .m4v, and the flag that keeps the Dolby Vision box ------------------
for ext in ("mp4", "m4v"):
    reset(); series(1, "Home Show", "English", "S01/e." + ext); mk(ENG + "e." + ext, a("spa", True), a("eng")); go()
    cmd = FFMPEG[-1]; assert cmd[-5:-1] == ["-strict", "unofficial", "-f", "mp4"] and "-movflags" in cmd, cmd

# --- Dolby Vision: the configuration box is read from the file, and a change that loses it is refused -----------
def box(kind, body): return (8 + len(body)).to_bytes(4, "big") + kind + body
record = bytes([1, 0, 0x10, 0x35, 0x10]) + bytes(19)
os.makedirs(os.path.join(d, "outside"), exist_ok=True)
probe_file = os.path.join(d, "outside/dv.mp4")
with open(probe_file, "wb") as f: f.write(box(b"ftyp", b"isom") + box(b"mdat", b"dvcC not this one" * 9) + box(b"moov", box(b"trak", box(b"hvc1", box(b"dvvC", record)))))
assert REAL_DV(probe_file) == [b"dvvC" + record[:5]], REAL_DV(probe_file)
with open(probe_file, "wb") as f: f.write(box(b"ftyp", b"isom") + box(b"moov", box(b"trak", box(b"avc1", b""))))
assert REAL_DV(probe_file) == []
for broken, word in ((None, None), ("nodv", "Dolby Vision"), ("retag", "did not check out")):
    reset(); series(1, "Home Show", "English", "S01/e.mp4"); p = mk(ENG + "e.mp4", a("spa", True), a("eng"), dv=True); before = raw(ENG + "e.mp4")
    if broken: BREAK["ffmpeg"] = broken
    job = go()
    if broken: assert job["failed"] == 1 and raw(ENG + "e.mp4") == before and not temps() and word in app.audio_view()["failures"][0]["error"], (broken, job, app.audio_view())
    else: assert job["changed"] == 1 and media(ENG + "e.mp4")["dv"], job

# --- the copy is flushed to disk before it replaces the film, and its folder after ----------------------------
reset(); series(1, "Home Show", "English", "S01/e.mp4"); mk(ENG + "e.mp4", a("spa", True), a("eng"))
order, real = [], (app.os.fsync, app.os.replace, app.sync_folder)
app.os.fsync = lambda fd: order.append("fsync file") or real[0](fd)
app.os.replace = lambda s, t: (order.append("replace") if os.path.basename(s).startswith(".audiodefault") else None) or real[1](s, t)
app.sync_folder = lambda folder: order.append("fsync folder " + os.path.basename(folder))
job = go(); app.os.fsync, app.os.replace, app.sync_folder = real
assert job["changed"] == 1 and order == ["fsync file", "replace", "fsync folder S01"], order

# --- no copy without room for it: the file plus 50 GB ---------------------------------------------------------
for ext, linked in (("mp4", False), ("mkv", True)):
    reset(); series(1, "Home Show", "English", "S01/e." + ext); mk(ENG + "e." + ext, a("spa", True), a("eng")); before = raw(ENG + "e." + ext)
    if linked: os.makedirs(os.path.join(d, "outside"), exist_ok=True); os.link(os.path.join(d, ENG, "e." + ext), os.path.join(d, "outside/seed"))
    FREE[0] = app.AUDIO_SPARE + len(before) - 1; job = go()
    error = app.audio_view()["failures"][0]["error"]
    assert app.AUDIO_SPARE == 50 * 10**9 and job["failed"] == 1 and "free" in error and "50 GB" in error, (job, error)
    assert raw(ENG + "e." + ext) == before and not temps() and not [c for c in CALLS if c[0] != "ffprobe"], CALLS
    FREE[0] = app.AUDIO_SPARE + len(before); assert go()["changed"] == 1
reset(); series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng")); FREE[0] = 0
assert go()["changed"] == 1, "an MKV edited in place makes no copy"
FREE[0] = 10**15

# --- an in-place edit looks at the file again just before: anything that moved since it was read stops it -------
def grow(p):
    with open(p, "a") as f: f.write(" ")
    os.utime(p, (time.time() - 3600,) * 2)
for how, change in (("linked", lambda p: os.link(p, os.path.join(d, "outside/seed"))), ("size", grow), ("time", lambda p: os.utime(p, (time.time() - 7200,) * 2))):
    reset(); series(1, "Home Show", "English", "S01/e.mkv"); p = mk(ENG + "e.mkv", a("spa", True), a("eng")); os.makedirs(os.path.join(d, "outside"), exist_ok=True)
    PROBED.append(lambda: change(p)); job = go()
    assert job["failed"] == 1 and defaults(ENG + "e.mkv") == [1, 0] and not [c for c in CALLS if c[0] == "mkvpropedit"], (how, job, CALLS)
    assert "changed" in app.audio_view()["failures"][0]["error"], how

# --- the owner of a replaced file stays ------------------------------------------------------------------------
had_chown = hasattr(app.os, "chown"); real_chown = getattr(app.os, "chown", None); real_readable = app.world_readable
for can, readable, changes in ((True, False, True), (False, True, True), (False, False, False)):
    reset(); series(1, "Home Show", "English", "S01/e.mp4"); p = mk(ENG + "e.mp4", a("spa", True), a("eng")); before = raw(ENG + "e.mp4"); owned = []
    def chown(path, uid, gid, can=can):
        owned.append((os.path.basename(path), uid, gid))
        if not can: raise PermissionError("Operation not permitted")
    app.os.chown, app.world_readable = chown, lambda path, readable=readable: readable
    was = os.stat(p); job = go()
    assert owned == [(".audiodefault-tmp.mp4", was.st_uid, was.st_gid)], owned
    assert (job["changed"] == 1) is changes and not temps(), (can, readable, job)
    if not changes: assert raw(ENG + "e.mp4") == before and "owner" in app.audio_view()["failures"][0]["error"]
app.world_readable = real_readable
if had_chown: app.os.chown = real_chown
else: del app.os.chown

# --- a run can be stopped: looked at before each file ----------------------------------------------------------
def held(how="run now", on=None):
    """Three films; the first copy waits until the returned event is set."""
    reset(); series(1, "Home Show", "English", "S01/a.mp4", "S01/b.mp4", "S01/c.mp4")
    for n in "abc": mk(ENG + n + ".mp4", a("spa", True), a("eng"))
    if on is not None: app.write_json("settings.json", app.clean_settings({"audioDefault": on}))
    gate = threading.Event(); DURING.append(lambda: gate.wait(10))
    assert app.start_audio("run", how)["done"] == 1
    for _ in range(1000):
        if any(c[0] == "ffmpeg" for c in CALLS): break
        time.sleep(0.01)
    return gate
reset(); assert app.stop_audio() == {"done": 0, "errors": ["nothing is running"]}
gate = held(); app.write_json("audio.json", {**app.read_json("audio.json", {}), "failures": {"media/tv/Home Show/S01/c.mp4": {"file": "c.mp4", "error": "old"}}})
assert app.stop_audio() == {"done": 1, "errors": []} and app.audio_view()["job"]["stopping"] is True
gate.set(); job = wait_done()
assert job["status"] == "stopped" and job["changed"] == 1 and job["done"] == 1 and job["total"] == 3, job
assert defaults(ENG + "a.mp4") == [0, 1] and defaults(ENG + "b.mp4") == [1, 0] and defaults(ENG + "c.mp4") == [1, 0] and not temps()
assert not app.read_json("audio.json", {}).get("running"), "a stopped run is not picked up again"
assert go()["changed"] == 2, "the next run does the rest"
# switching the setting off stops a scheduled run, not one started by hand
gate = held("schedule", on=True); app.write_json("settings.json", app.clean_settings({"audioDefault": False})); gate.set(); job = wait_done()
assert job["status"] == "stopped" and job["done"] == 1, job
gate = held("run now", on=True); app.write_json("settings.json", app.clean_settings({"audioDefault": False})); gate.set(); assert wait_done()["changed"] == 3

# --- after a restart: a run started by hand is not picked up, only its temp file goes ---------------------------
reset(); series(1, "Home Show", "English", "S01/a.mkv", "S01/b.mkv"); mk(ENG + "a.mkv", a("spa", True), a("eng")); go(); mk(ENG + "b.mkv", a("spa", True), a("eng"))
left = mk(ENG + ".audiodefault-tmp.mkv", a("eng", True)); state = app.read_json("audio.json", {}); state.update(running="run now", tmp="media/tv/Home Show/S01/.audiodefault-tmp.mkv"); app.write_json("audio.json", state)
del CALLS[:]; app.AUDIO.clear(); app.resume_audio()
assert not os.path.exists(left) and not app.AUDIO and not CALLS and not app.read_json("audio.json", {}).get("running"), app.AUDIO
# a scheduled run goes on, and finished files are not read again
app.write_json("settings.json", app.clean_settings({"audioDefault": True})); app.write_json("audio.json", {**app.read_json("audio.json", {}), "running": "schedule"})
app.resume_audio(); job = wait_done(); assert job["how"] == "schedule" and job["changed"] == 1 and {c[1] for c in CALLS} == {"b.mkv"}, (job, CALLS)
app.AUDIO.clear(); del CALLS[:]; app.resume_audio(); assert not app.AUDIO and not CALLS, "nothing was interrupted: nothing starts"
app.write_json("settings.json", app.clean_settings({})); app.write_json("audio.json", {"running": "schedule"}); app.resume_audio(); assert not app.AUDIO, "a scheduled run is not resumed once switched off"
# a leftover path that is not one of our temp files is never removed
keep = mk("outside/keep.mkv", a("eng")); app.write_json("audio.json", {"tmp": "outside/keep.mkv"}); app.resume_audio(); assert os.path.exists(keep)

# --- an edit in place is written down first, so a kill in the middle is reported after the restart --------------
reset(); series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng")); snapshot = []
EDITING.append(lambda: snapshot.append(app.read_json("audio.json", {}))); go()
assert snapshot[0]["editing"]["path"] == "media/tv/Home Show/S01/e.mkv" and snapshot[0]["editing"]["title"] == "Home Show", snapshot
assert not app.read_json("audio.json", {}).get("editing"), "cleared once the edit is done"
app.write_json("audio.json", snapshot[0]); app.write_json("audio-seen.json", {"media/tv/Home Show/S01/e.mkv": "old"}); app.AUDIO.clear(); app.resume_audio()
first = app.audio_view()["history"][0]
assert first["file"] == "e.mkv" and first["title"] == "Home Show" and "stopped while this file was being edited" in first["error"], first
assert "media/tv/Home Show/S01/e.mkv" not in app.read_json("audio-seen.json", {}) and not app.read_json("audio.json", {}).get("editing"), "read again next time"

# --- the scheduled clean runs it as one more step, only when switched on --------------------------------
class Stop(BaseException): pass
def one_tick(on):
    app.write_json("settings.json", app.clean_settings({"audioDefault": on, "schedule": {"on": True}}))
    ran, real = [], (app.time.sleep, app.next_run, app.run_auto, app.start_audio)
    def stop(s): raise Stop
    app.time.sleep, app.next_run = stop, lambda plan, now: datetime.datetime.min
    app.run_auto = lambda how: ran.append("clean") or {}
    app.start_audio = lambda mode, how="run now": ran.append((mode, how)) or {"done": 1, "errors": []}
    try: app.scheduler()
    except Stop: pass
    finally: app.time.sleep, app.next_run, app.run_auto, app.start_audio = real
    return ran
reset()
assert one_tick(False) == ["clean"] and one_tick(True) == ["clean", ("run", "schedule")]

# --- connections: saved like Seerr and Plex, keys never come back -----------------------------------
reset(); c = app.connections(); assert c["sonarrUrl"] == BASE and c["sonarrSet"] and c["radarrSet"] and "sonarr-key" not in json.dumps(c) and "radarr-key" not in json.dumps(c), c
r = app.save_secrets({"sonarrUrl": "nonsense"}); assert r["done"] == 0 and "Sonarr address" in r["errors"][0], r
r = app.save_secrets({"radarrUrl": BASE + "/other"}); assert r["done"] == 1 and "Radarr" in r["note"] and not app.connections()["radarrSet"], r

# --- the API, as the page calls it -------------------------------------------------------------
reset(); web = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler); threading.Thread(target=web.serve_forever, daemon=True).start()
app.Handler.log_message = lambda *x: None
def call(route, body=None, user="someone", csrf=True):
    req = urllib.request.Request("http://127.0.0.1:%d/api/%s" % (web.server_port, route), data=None if body is None else json.dumps(body).encode(),
                                 headers={**({"Remote-User": user} if user else {}), **({"X-Cleaner": "1"} if csrf else {})})
    try:
        with urllib.request.urlopen(req) as res: return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e: return e.code, None
code, v = call("audio")
assert code == 200 and set(v) == {"on", "connected", "readOnly", "next", "job", "history", "failures"}, v
assert v["on"] is False and v["connected"] == {"sonarr": True, "radarr": True} and v["next"] == "" and v["job"] == {"status": "idle"} and v["history"] == [] and v["failures"] == []
app.write_json("settings.json", app.clean_settings({"audioDefault": True, "schedule": {"on": True}})); v = call("audio")[1]; assert v["on"] is True and v["next"], v
assert call("audio", user=None)[0] == 401 and call("audio-run", {}, user=None)[0] == 401 and call("audio-run", {}, csrf=False)[0] == 403
series(1, "Home Show", "English", "S01/e.mkv"); mk(ENG + "e.mkv", a("spa", True), a("eng"))
app.READ_ONLY = True
assert call("audio-run", {})[1] == {"done": 0, "errors": ["preview mode: nothing was changed"]} and call("audio-preview", {})[1]["done"] == 1
wait_done(); assert call("audio")[1]["job"]["items"] and defaults(ENG + "e.mkv") == [1, 0]
app.READ_ONLY = False
assert call("audio-run", {})[1] == {"done": 1, "errors": []}; wait_done(); v = call("audio")[1]
assert v["job"]["status"] == "done" and v["job"]["changed"] == 1 and v["history"][0]["file"] == "e.mkv" and defaults(ENG + "e.mkv") == [0, 1], v
assert call("audio-stop", {})[1] == {"done": 0, "errors": ["nothing is running"]} and call("audio-stop", {}, user=None)[0] == 401 and call("audio-stop", {}, csrf=False)[0] == 403
app.READ_ONLY = True; assert call("audio-stop", {})[1] == {"done": 0, "errors": ["nothing is running"]}, "a preview can be stopped in read-only mode"; app.READ_ONLY = False
for which in ("sonarr", "radarr"):
    r = call(which + "-test", {})[1]; assert r["done"] == 1 and r["version"] == "4.0.1", r
    r = call(which + "-test", {which + "Url": BASE, which + "Key": "wrong"})[1]; assert r["done"] == 0 and "401" in r["errors"][0] and "wrong" not in r["errors"][0], r
    r = call(which + "-test", {which + "Url": "http://127.0.0.1:1"})[1]; assert r["done"] == 0 and r["errors"], "a saved key never goes to another address"
# --- the Languages page: what a scan read is kept, so the page never probes ---------------------------------------
def rows(view="all", q="", offset=0): return app.languages_view(view, q, offset)
def line(v): return [(i["title"], i["detail"], i["status"]) for i in v["items"]]
def library():
    reset()
    series(1, "Home Show", "English", "S01/Home Show S01E01.mkv", "S01/Home Show S01E02.mkv", "S01/Home Show S01E03.mkv", "S01/Home Show S01E04.mkv")
    series(2, "Casa", "Spanish", "S01/Casa S01E01.mp4")
    movie("Film", "French", "Film.mkv")
    mk(ENG + "Home Show S01E01.mkv", a("eng", True), a("hin")); mk(ENG + "Home Show S01E02.mkv", a("spa", True), a("eng"))
    mk(ENG + "Home Show S01E03.mkv", a("spa", True)); mk(ENG + "Home Show S01E04.mkv", a("eng", True))   # E04: one right track, not listed
    mk(SPA + "Casa S01E01.mp4", a("spa", True), a("por")); mk("media/movies/Film (2000)/Film.mkv", a("fre", True), a("eng"))
library(); v = rows(); assert v["scanned"] is False and v["items"] == [] and v["fix"] == v["all"] == 0, v
go("preview"); del CALLS[:], GETS[:]; v = rows()
assert v["scanned"] is True and (v["fix"], v["all"], v["total"]) == (2, 5, 5), v
assert line(v) == [("Casa", "S01E01", "correct"), ("Film (2000)", "", "should be English"), ("Home Show", "S01E01", "correct"), ("Home Show", "S01E02", "should be English"), ("Home Show", "S01E03", "no English track")], line(v)
assert v["items"][0]["tracks"] == [{"name": "Spanish", "default": True}, {"name": "Portuguese", "default": False}] and v["items"][0]["has"] == ["spa", "por"] and v["items"][2]["tracks"][1]["name"] == "Hindi", v["items"]
assert [i[:2] for i in line(rows("fix"))] == [("Film (2000)", ""), ("Home Show", "S01E02")] and rows("fix")["total"] == 2
assert line(rows(q="casa s01")) == [("Casa", "S01E01", "correct")] and rows(q="casa")["all"] == 5 and rows(q="e02", view="fix")["total"] == 1
assert not CALLS and not GETS, "opening the page reads no film and asks Sonarr nothing"
assert d not in json.dumps(v) and "media/" not in json.dumps(v), "no path goes to the browser"
assert not os.path.exists(os.path.join(app.CONFIG, "audio.json")) and not os.path.exists(os.path.join(app.CONFIG, "audio-seen.json"))
ids = {(i["title"], i["detail"]): i["id"] for i in v["items"]}
app.LANG_PAGE = 2; assert [len(rows(offset=o)["items"]) for o in (0, 2, 4)] == [2, 2, 1] and rows(offset=4)["total"] == 5 and rows(offset=99)["offset"] == 4, rows(offset=99); app.LANG_PAGE = 100

# state from 1.5.0 has no track data: read once more, then not again
library(); go(); os.remove(os.path.join(app.CONFIG, "audio-tracks.json")); assert not rows()["scanned"]
del CALLS[:]; go(); assert {c[0] for c in CALLS} == {"ffprobe"} and len(CALLS) == 6 and rows()["all"] == 5 and rows()["fix"] == 0, (CALLS, rows())
del CALLS[:]; go(); go("preview"); assert not CALLS, CALLS

# --- Make default: a choice per file, the same job and the same safety code ----------------------------------------
library(); go("preview"); ids = {(i["title"], i["detail"]): i["id"] for i in rows()["items"]}
E2, CASA, E3 = ids[("Home Show", "S01E02")], ids[("Casa", "S01E01")], ids[("Home Show", "S01E03")]
def choose(to, *which):
    r = app.start_default(list(which), to)
    if r["done"]: wait_done()
    return r
del CALLS[:], GETS[:]; r = choose("spa", E2, CASA)
assert r == {"done": 1, "errors": [], "skipped": 0} and not GETS, (r, GETS)
job = dict(app.AUDIO); assert (job["status"], job["how"], job["total"], job["done"], job["changed"]) == ("done", "chosen", 2, 2, 0), job
assert defaults(ENG + "Home Show S01E02.mkv") == [1, 0] and defaults(ENG + "Home Show S01E01.mkv") == [1, 0] and defaults("media/movies/Film (2000)/Film.mkv") == [1, 0], "only the ticked files"
item = {i["id"]: i for i in rows()["items"]}[E2]; assert (item["choice"], item["status"], item["fix"]) == ("spa", "correct", False), item
assert go()["changed"] == 1 and defaults(ENG + "Home Show S01E02.mkv") == [1, 0], "the run respects the choice (only the film changed)"
# English on the same file, then Suggested clears it
del CALLS[:]; assert choose("eng", E2)["done"] == 1 and defaults(ENG + "Home Show S01E02.mkv") == [0, 1] and ("mkvpropedit", "Home Show S01E02.mkv") in CALLS
assert app.audio_view()["history"][0]["to"] == "English" and {i["id"]: i for i in rows()["items"]}[E2]["choice"] == "eng"
assert choose("spa", E2)["done"] == 1 and defaults(ENG + "Home Show S01E02.mkv") == [1, 0], "a file the cleaner itself just wrote does not wait the 10 minutes"
assert choose("suggested", E2)["done"] == 1 and defaults(ENG + "Home Show S01E02.mkv") == [0, 1] and app.read_json("audio-choices.json", {}) == {"media/tv/Casa/S01/Casa S01E01.mp4": "spa"}
# only tracks the file has
r = choose("eng", CASA, E3); assert r["done"] == 0 and "English" in r["errors"][0] and "media/tv/Home Show/S01/Home Show S01E03.mkv" not in app.read_json("audio-choices.json", {}), r
r = choose("eng", CASA, E2); assert r == {"done": 1, "errors": [], "skipped": 1}, r
# the automatic run goes back to the suggested language when the chosen one is gone from the file
app.write_json("audio-choices.json", {"media/tv/Home Show/S01/Home Show S01E02.mkv": "spa"}); mk(ENG + "Home Show S01E02.mkv", a("fre", True), a("eng"), duration=300.0)
go(); assert defaults(ENG + "Home Show S01E02.mkv") == [0, 1]
# refused: nothing is written
before = app.read_json("audio-choices.json", {})
for bad in ((["nope"], "eng"), ([], "eng"), ([E2], "fre"), ("x", "eng"), ([1], "eng")):
    r = app.start_default(*bad); assert r["done"] == 0 and r["errors"], (bad, r)
app.READ_ONLY = True; r = app.start_default([E2], "eng"); assert r["errors"] == ["preview mode: nothing was changed"], r; app.READ_ONLY = False
mk(SPA + "Casa S01E01.mp4", a("por", True), a("spa"))
gate = threading.Event(); DURING.append(lambda: gate.wait(10)); assert app.start_default([CASA], "suggested")["done"] == 1
assert "already running" in app.start_default([E2], "eng")["errors"][0]; gate.set(); wait_done()
assert "media/tv/Home Show/S01/Home Show S01E02.mkv" in before and app.read_json("audio-choices.json", {}).get("media/tv/Home Show/S01/Home Show S01E02.mkv") == "spa", "a refused start saves nothing"
# Stop ends it after the file in hand
library(); go("preview"); every = [i["id"] for i in rows()["items"]]; gate = threading.Event(); EDITING.append(lambda: gate.wait(10))
assert app.start_default(every, "suggested")["done"] == 1
for _ in range(1000):
    if any(c[0] != "ffprobe" for c in CALLS): break
    time.sleep(0.01)
assert app.stop_audio()["done"] == 1; gate.set(); job = wait_done(); assert job["status"] == "stopped" and job["changed"] == 1 and job["total"] == 5, job
# a kept entry that points outside the library is refused by the same guard as Sonarr's paths
library(); os.makedirs(os.path.join(d, "outside"), exist_ok=True); mk("outside/x.mkv", a("spa", True), a("eng")); held_bytes = raw("outside/x.mkv")
for key in ("outside/x.mkv", "media/tv/../../outside/x.mkv"):
    app.write_json("audio-tracks.json", {key: {"lib": "tv", "title": "X", "detail": "", "orig": "English", "audio": [a("spa", True), a("eng")]}})
    r = choose("eng", rows()["items"][0]["id"]); assert app.AUDIO["failed"] == 1 and app.AUDIO["changed"] == 0 and raw("outside/x.mkv") == held_bytes, (key, app.AUDIO)
# a file Sonarr no longer lists, or that is gone, leaves the list; its failures are not forgotten by a chosen-files job
library(); go("preview"); os.remove(os.path.join(d, ENG, "Home Show S01E01.mkv")); del MOVIES[:]; go("preview")
assert [(i["title"], i["detail"]) for i in rows()["items"]] == [("Casa", "S01E01"), ("Home Show", "S01E02"), ("Home Show", "S01E03")], rows()
app.write_json("audio.json", {"failures": {"media/tv/other.mkv": {"file": "other.mkv", "error": "old"}}}); choose("suggested", rows()["items"][0]["id"])
assert [f["file"] for f in app.audio_view()["failures"]] == ["other.mkv"], app.audio_view()

# --- the languages are settings; the defaults are what 1.5.0 did ------------------------------------------------------
reset(); s = app.settings(); assert (s["audioPreferred"], s["audioKeep"]) == ("eng", ["spa"]), s
assert app.clean_settings({"audioPreferred": "xx", "audioKeep": "spa"})["audioPreferred"] == "eng" and app.clean_settings({"audioKeep": "spa"})["audioKeep"] == ["spa"]
c = app.clean_settings({"audioPreferred": "fre", "audioKeep": ["jpn", "nope", 7, {"a": 1}, "jpn", "spa"]}); assert (c["audioPreferred"], c["audioKeep"]) == ("fre", ["jpn", "spa"]), c
assert app.clean_settings({"audioKeep": []})["audioKeep"] == [] and app.clean_settings({"audioPreferred": ["eng"]})["audioPreferred"] == "eng"
def says(**kw): app.write_json("settings.json", app.clean_settings(kw))
says(audioPreferred="fre", audioKeep=["jpn", "spa"])
for name, want in (("Japanese", "jpn"), ("Spanish", "spa"), ("English", "fre"), ("French", "fre"), (None, "fre")):
    assert app.audio_wanted({"originalLanguage": {"name": name}} if name else {}) == want, (name, want)
says(audioKeep=[]); assert app.audio_wanted({"originalLanguage": {"name": "Spanish"}}) == "eng"
assert app.everything()["languages"]["eng"] == "English" and app.everything()["languages"]["jpn"] == "Japanese"

# a changed setting is re-evaluated by the next scan, also for files already seen; the page says it at once
library(); go(); seen = app.read_json("audio-seen.json", {}); assert seen["media/tv/Casa/S01/Casa S01E01.mp4"].endswith(":spa") and seen["media/movies/Film (2000)/Film.mkv"].endswith(":eng"), seen
del CALLS[:]; go(); assert not CALLS
says(audioPreferred="spa", audioKeep=[]); item = {(i["title"], i["detail"]): i for i in rows()["items"]}
assert item[("Film (2000)", "")]["status"] == "no Spanish track" and item[("Home Show", "S01E02")]["status"] == "should be Spanish" and item[("Home Show", "S01E02")]["want"] == "spa", item
job = go(); assert job["changed"] == 1 and defaults(ENG + "Home Show S01E02.mkv") == [1, 0] and ("ffprobe", "Home Show S01E02.mkv") in CALLS, (job, CALLS)
says(); go(); assert defaults(ENG + "Home Show S01E02.mkv") == [0, 1], "back to the defaults"
# a kept language that is not Spanish: the French original goes back to French
says(audioKeep=["spa", "fre"]); job = go(); assert job["changed"] == 1 and defaults("media/movies/Film (2000)/Film.mkv") == [1, 0], job
# a chosen language the file has wins over any setting; when it is gone, a changed setting is still seen
ids = {(i["title"], i["detail"]): i["id"] for i in rows()["items"]}; E2 = ids[("Home Show", "S01E02")]
says(); app.write_json("audio-choices.json", {"media/tv/Home Show/S01/Home Show S01E02.mkv": "eng"}); go(); says(audioPreferred="spa"); go()
assert defaults(ENG + "Home Show S01E02.mkv") == [0, 1], "the choice wins"
app.write_json("audio-choices.json", {"media/tv/Home Show/S01/Home Show S01E02.mkv": "ger"}); go(); assert defaults(ENG + "Home Show S01E02.mkv") == [1, 0]
says(); go(); assert defaults(ENG + "Home Show S01E02.mkv") == [0, 1], "the file lacks the choice: the new setting applies"

# Make default offers the preferred and the kept languages, nothing else
library(); says(audioPreferred="por", audioKeep=["jpn"]); go("preview"); CASA = {i["title"]: i["id"] for i in rows()["items"]}["Casa"]
assert app.start_default([CASA], "spa")["errors"] == ["reload the page and try again"] and app.start_default([CASA], "eng")["done"] == 0
assert app.start_default([CASA], "por")["done"] == 1; wait_done(); assert defaults(SPA + "Casa S01E01.mp4") == [0, 1]
assert "Japanese" in app.start_default([CASA], "jpn")["errors"][0]

# Plex: a kept-language show is set to its own language; the others are not touched
reset(); says(audioKeep=["spa", "fre"]); series(1, "Casa", "Spanish", "S01/c.mkv", tvdb=1); series(2, "Maison", "French", "S01/m.mkv", tvdb=2); series(3, "Home Show", "English", "S01/h.mkv", tvdb=3)
for rel in (SPA + "c.mkv", "media/tv/Maison/S01/m.mkv", ENG + "h.mkv"): mk(rel, a("eng", True), a("spa"))
app.save_secrets({"plexUrl": BASE, "plexToken": "plex-key"}); SHOWS.extend([{"ratingKey": str(n), "title": t, "Guid": [{"id": "tvdb://%d" % n}]} for n, t in ((1, "Casa"), (2, "Maison"), (3, "Home Show"))])
go(); assert sorted(p for p, _ in PUTS) == ["/library/metadata/1/prefs?audioLanguage=es-ES", "/library/metadata/2/prefs?audioLanguage=fr-FR"], PUTS
assert {(h["title"], h["to"]) for h in app.audio_view()["history"] if h["detail"] == "Plex audio preference"} == {("Casa", "Spanish"), ("Maison", "French")}
del PUTS[:]; go(); assert not PUTS, "once each"

# --- the API of the page -------------------------------------------------------------------------------------------
library(); go("preview")
code, v = call("languages?view=fix&q=&offset=0"); assert code == 200 and v["fix"] == 2 and len(v["items"]) == 2 and set(v) == {"items", "fix", "all", "total", "offset", "limit", "scanned"}, v
assert call("languages?view=all&q=casa&offset=x")[1]["total"] == 1 and call("languages")[1]["total"] == 2
body = {"ids": [v["items"][0]["id"]], "to": "eng"}
assert call("languages", user=None)[0] == 401 and call("audio-default", body, user=None)[0] == 401 and call("audio-default", body, csrf=False)[0] == 403
app.READ_ONLY = True; assert call("audio-default", body)[1] == {"done": 0, "errors": ["preview mode: nothing was changed"]}; app.READ_ONLY = False
assert call("audio-default", {"ids": "x"})[1]["done"] == 0 and call("audio-default", [1])[1]["done"] == 0
assert call("audio-default", body)[1] == {"done": 1, "errors": [], "skipped": 0}; wait_done()
assert defaults("media/movies/Film (2000)/Film.mkv") == [0, 1] and call("languages")[1]["fix"] == 1

web.shutdown(); srv.shutdown()
shutil.rmtree(d, ignore_errors=True)
print("audio tests passed")
