"""Run: python tests/test_app.py  (works on a throwaway folder, no internet)."""
import base64, json, os, sys, tempfile, threading, urllib.error, urllib.request
d = tempfile.mkdtemp()
os.environ.update(DATA_DIR=d, CONFIG_DIR=os.path.join(d, "cfg"), CLEANER_PASSWORD="pw", POSTERS_ONLINE="0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")); sys.dont_write_bytecode = True
import app

def mk(rel, size=10):
    p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.truncate(size)

MB, show = app.MB, "media/tv/Show A/S01/"
for n, s in [("Show A S01E01.mkv", 500*MB), ("Show A S01E01.srt", 10), ("Show A S01E01.jpg", 10), ("readme.txt", 10), ("x.nfo", 10),
             ("ad.png", 10), ("sample.mkv", 20*MB), ("Deleted Scenes.mkv", 20*MB), ("Show A S01E02.mkv", 300*MB), ("Show A S01E02.mp4", 200*MB), ("notes.docx", 10)]:
    mk(show + n, s)
mk("media/tv/Show A/poster.jpg"); mk("media/tv/Show A/extra/junk.url"); os.makedirs(os.path.join(d, "media/tv/Show A/empty one"))
mk("media/movies/Film.Name.2020.1080p.x264/Film.mkv", 900*MB); mk("media/movies/Film.Name.2020.1080p.x264/RARBG.txt")

assert app.title_of("Film.Name.2020.1080p.x264") == ("Film Name", "2020")
assert app.title_of("Orbit Crew X-1") == ("Orbit Crew X-1", "")
assert app.title_of("2001") == ("2001", "")
found = {os.path.basename(i["path"]): i for i in app.scan("tv")}
cats = {}
for n, i in found.items(): cats.setdefault(i["cat"], []).append(n)
assert sorted(cats["junk"]) == ["junk.url", "readme.txt", "x.nfo"], cats
assert cats["image"] == ["ad.png"] and cats["sample"] == ["sample.mkv"] and cats["folder"] == ["empty one"], cats
assert cats["extra"] == ["Deleted Scenes.mkv"] and cats["other"] == ["notes.docx"], cats
assert sorted(cats["dup"]) == ["Show A S01E02.mkv", "Show A S01E02.mp4"], cats
safe = [i["path"] for i in found.values() if i["cat"] in ("junk", "image", "sample", "folder")]
r = app.quarantine("tv", safe + [show + "Show A S01E01.mkv", "../../etc/passwd"])
assert r["done"] == 6 and len(r["errors"]) == 2, r
assert os.path.exists(os.path.join(d, show, "Show A S01E01.mkv")) and not os.path.exists(os.path.join(d, "media/tv/Show A/extra"))
junk = app.junk_list()
assert len(junk) == 6 and {j["group"] for j in junk} == {"Show A"}, junk
assert app.restore(["media/tv/Show A/empty one", "media/tv/Show A/extra/junk.url"])["done"] == 2
assert os.path.isdir(os.path.join(d, "media/tv/Show A/empty one")) and os.path.exists(os.path.join(d, "media/tv/Show A/extra/junk.url"))
assert app.restore(["../media/tv/Show A/poster.jpg"])["done"] == 0
# franchise folders are NOT duplicates; the same film twice IS; CD parts are not
import shutil
mk("media/movies/Bad Boys/Bad Boys 1995 (1080p).mkv", 900*MB); mk("media/movies/Bad Boys/Bad.Boys.II.2003.1080.BluRay.mp4", 900*MB); mk("media/movies/Bad Boys/Bad.Boys.For.Life.2020.mp4", 900*MB)
mk("media/movies/Braveheart/Braveheart [HDRip][CD1].avi", 900*MB); mk("media/movies/Braveheart/Braveheart [HDRip][CD2].avi", 900*MB)
mk("media/movies/Heat (1995)/Heat.1995.720p.mkv", 900*MB); mk("media/movies/Heat 1995 1080p/Heat.1995.1080p.BluRay.mkv", 900*MB)
assert app.film_key("Bad.Boys.II.2003.1080.BluRay.X264.YIFY.mp4") == ("bad boys ii", "2003") and app.film_key("Braveheart [HDRip][CD1].avi") is None
found_dups = sorted(i["name"] for i in app.scan("movies") if i["cat"] == "dup")
assert len(found_dups) == 2 and all("Heat" in n for n in found_dups), found_dups
for folder in ("Bad Boys", "Braveheart", "Heat (1995)", "Heat 1995 1080p"):
    shutil.rmtree(os.path.join(d, "media/movies", folder))
movie = app.scan("movies")
assert [(i["name"], i["group"], i["year"]) for i in movie] == [("RARBG.txt", "Film Name", "2020")], movie
a = app.art("tv", "Show A", "", "Show A"); assert a["poster"] and a["poster"].startswith("poster/"), a
assert app.art("tv", "Nothing Here", "", "")["poster"] is None

# settings, schedule, purge
s = app.clean_settings({"extensions": ["txt", ".MKV", "srt", "*.log", "bad name"], "schedule": {"time": "99:99"}, "low": {"dup": True}})
assert app.clean_settings({"schedule": {"day": "12"}})["schedule"]["day"] == 6
assert s["extensions"] == [".log", ".txt"] and s["schedule"]["time"] == "05:00" and "dup" not in s["low"], s
import datetime as dt
sunday = {"every": "weekly", "day": 6, "time": "05:00"}
assert app.next_run(sunday, dt.datetime(2026, 12, 14, 12)) == dt.datetime(2026, 12, 20, 5)
assert app.next_run({"every": "daily", "day": 0, "time": "05:00"}, dt.datetime(2026, 12, 14, 4)) == dt.datetime(2026, 12, 14, 5)
mk(show + "new.txt"); mk(show + "Keep me.txt")
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "limit": 0}))
assert "over the limit" in app.run_auto("test")["note"] and os.path.exists(os.path.join(d, show, "new.txt"))
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"]}))
r = app.run_auto("test")
assert r["moved"] >= 1 and not os.path.exists(os.path.join(d, show, "new.txt")) and os.path.exists(os.path.join(d, show, "Keep me.txt")), r
for n in ("Show A S01E02.mkv", "Show A S01E02.mp4", "Deleted Scenes.mkv", "notes.docx"):
    assert os.path.exists(os.path.join(d, show, n)), "high risk file was cleaned: " + n
before = len(app.junk_list())
assert app.delete_junk(30)["done"] == 0 and len(app.junk_list()) == before
stamps = app.read_json("junked.json", {}); stamps[show + "new.txt"] = 0; app.write_json("junked.json", stamps)
assert app.delete_junk(30)["done"] == 1 and len(app.junk_list()) == before - 1

srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
app.Handler.log_message = lambda *x: None
def get(path, pw="pw", data=None, extra={}):
    req = urllib.request.Request("http://127.0.0.1:%d/%s" % (srv.server_port, path), data=data,
                                 headers={"Authorization": "Basic " + base64.b64encode(("u:" + pw).encode()).decode(), **extra})
    try:
        with urllib.request.urlopen(req) as res: return res.status, res.read()
    except urllib.error.HTTPError as e: return e.code, b""
assert get("")[0] == 200 and get("", pw="bad")[0] == 401
code, body = get("api/all"); assert code == 200 and set(json.loads(body)) == {"tv", "movies", "junk", "disk", "readOnly", "settings", "runs", "next"}
assert get(a["poster"])[0] == 200 and get("poster/../app.py")[0] == 404
assert get("api/delete", data=b"{}")[0] == 403
app.READ_ONLY = True
assert json.loads(get("api/delete", data=b"{}", extra={"X-Cleaner": "1"})[1])["done"] == 0 and app.junk_list()
app.READ_ONLY = False
left = len(app.junk_list())
assert get("api/settings", data=b'{"purgeDays": 7}', extra={"X-Cleaner": "1"})[0] == 200 and app.settings()["purgeDays"] == 7
assert json.loads(get("api/delete", data=b"{}", extra={"X-Cleaner": "1"})[1])["done"] == left
assert app.junk_list() == [] and os.path.exists(os.path.join(d, show, "Show A S01E01.mkv"))
srv.shutdown(); print("ALL TESTS PASSED")
