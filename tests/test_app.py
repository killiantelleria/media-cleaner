"""Run: python tests/test_app.py  (works on a throwaway folder, no internet)."""
import base64, datetime, json, os, re, socket, sys, tempfile, threading, time, urllib.error, urllib.request
d = tempfile.mkdtemp()
os.environ.update(DATA_DIR=d, CONFIG_DIR=os.path.join(d, "cfg"), TRUSTED_GATE="127.0.0.1", POSTERS_ONLINE="0")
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
# MC-UX-3 R3 (MCUX3-8 AC-1): junk items carry the day they were moved ("YYYY-MM-DD" from junked.json, "" when there is no stamp)
today = datetime.date.today().isoformat()
assert all(j["junked"] == today for j in junk), [(j["path"], j.get("junked")) for j in junk]
mk("_junk/media/tv/Old Show/S01/old.txt")   # a junk file written by an older version: no stamp in junked.json
old = {j["path"]: j for j in app.junk_list()}["media/tv/Old Show/S01/old.txt"]; assert old["junked"] == "", old
assert {j["junked"] for j in app.junk_list() if j["path"] != old["path"]} == {today}
assert old["junkedTs"] == 0 and all(0 < j["junkedTs"] <= time.time() and time.time() - j["junkedTs"] < 600 and isinstance(j["junkedTs"], int) for j in junk), [(j["path"], j.get("junkedTs")) for j in junk]   # the stamp as epoch seconds: the page needs no time zone
good = app.read_json("junked.json", {}); app.write_json("junked.json", []); bad = {j["path"]: j for j in app.junk_list()}   # a junked.json that is not an object: every item is unknown
assert bad[old["path"]]["junked"] == "" and all(j["junked"] == "" and j["junkedTs"] == 0 for j in bad.values()), bad; app.write_json("junked.json", good)
assert [app.junk_stamp(x) for x in (0, -5, "0", "-1", 0.0)] == [1] * 5, "a numeric stamp of 0 or less is the earliest moment: due now, never a promise of more time"   # the page then shows "0 d", as the purge (delete_junk) deletes it at once
assert [app.junk_stamp(x) for x in (None, "", "x", float("nan"), float("inf"), 1e30, [], {})] == [0] * 8 and app.junk_stamp("1700000000.7") == 1700000000
good = app.read_json("junked.json", {}); app.write_json("junked.json", {**good, old["path"]: 0}); assert {j["path"]: j for j in app.junk_list()}[old["path"]]["junkedTs"] == 1; app.write_json("junked.json", good)
os.remove(os.path.join(d, "_junk/media/tv/Old Show/S01/old.txt")); app.prune(os.path.join(d, "_junk/media/tv/Old Show/S01"), os.path.join(d, "_junk"))
assert app.restore(["media/tv/Show A/empty one", "media/tv/Show A/extra/junk.url"])["done"] == 2
assert os.path.isdir(os.path.join(d, "media/tv/Show A/empty one")) and os.path.exists(os.path.join(d, "media/tv/Show A/extra/junk.url"))
assert app.restore(["../media/tv/Show A/poster.jpg"])["done"] == 0

# Recycle bins of Radarr and Sonarr (DATA/_recycle/<app>): listed on Junk, restored to their library, erased only inside the bins
def there(rel): return os.path.exists(os.path.join(d, rel))
def age(rel, days): os.utime(os.path.join(d, rel), (time.time() - days * 86400,) * 2)
film, ep = "_recycle/radarr/Old Film (1999)/Old Film (1999).mkv", "_recycle/sonarr/Show B/Season 1/Show B S01E01.mkv"
mk(film, 30); mk(ep, 40); mk("_recycle/other/x.txt"); age(film, 2)
bins = {j["path"]: j for j in app.bin_list()}
assert set(bins) == {film, ep}, sorted(bins)
f_, e_ = bins[film], bins[ep]
assert (f_["from"], f_["lib"], f_["group"], f_["year"], f_["name"], f_["size"], f_["cat"]) == ("radarr", "movies", "Old Film", "1999", "Old Film (1999).mkv", 30, "junked"), f_
assert (e_["from"], e_["lib"], e_["group"], e_["name"]) == ("sonarr", "tv", "Show B", "Season 1/Show B S01E01.mkv"), e_
assert f_["junkedTs"] == int(os.path.getmtime(os.path.join(d, film))) and f_["junked"] == datetime.date.fromtimestamp(f_["junkedTs"]).isoformat(), "when deleted = the time the arr set on the file"
assert {j["from"] for j in app.junk_list()} == {"cleaner"} and {film, ep} <= {j["path"] for j in app.everything()["junk"]}
back = "media/movies/Old Film (1999)/Old Film (1999).mkv"
mk(back, 5); r = app.restore([film]); assert r["done"] == 0 and "already there" in r["errors"][0] and os.path.getsize(os.path.join(d, back)) == 5 and there(film), r   # never over a file
os.remove(os.path.join(d, back)); r = app.restore([film, ep]); assert r["done"] == 2 and not r["errors"], r
assert there(back) and there("media/tv/Show B/Season 1/Show B S01E01.mkv") and not there(film) and not there("_recycle/radarr/Old Film (1999)") and there("_recycle/radarr") and there("_recycle/sonarr")
# a restore that fails leaves no folder behind: nothing to move, or a move that fails
for gone in ("_recycle/radarr/Nope (2000)/Nope.mkv", "media/tv/Nope/S01/a.txt"):
    r = app.restore([gone]); assert r["done"] == 0 and r["errors"] and not there("media/movies/Nope (2000)") and not there("media/tv/Nope"), (gone, r)
stuck = "_recycle/sonarr/New Show/Season 1/e.mkv"; mk(stuck); os.makedirs(os.path.join(d, "media/tv/Kept Show"), exist_ok=True); mk("_recycle/sonarr/Kept Show/Season 9/e.mkv")
real_rename = app.os.rename
def no_rename(a, b): raise OSError("cannot move across devices")
app.os.rename = no_rename
try: r = app.restore([stuck, "_recycle/sonarr/Kept Show/Season 9/e.mkv"])
finally: app.os.rename = real_rename
assert r["done"] == 0 and len(r["errors"]) == 2 and there(stuck), r
assert not there("media/tv/New Show") and not there("media/tv/Kept Show/Season 9") and there("media/tv/Kept Show"), "only the folders this restore made are removed"
assert app.delete_junk(paths=[stuck, "_recycle/sonarr/Kept Show/Season 9/e.mkv"])["done"] == 2
os.rmdir(os.path.join(d, "media/tv/Kept Show"))
# nothing outside the bins: paths that climb out, and folders in _recycle that are not an arr's
mk("outside/secret.txt")
for bad in ("_recycle/radarr/../../outside/secret.txt", "_recycle/sonarr/../../outside/secret.txt", "_recycle/radarr/../sonarr/x.mkv", "_recycle/other/x.txt"):
    mk("_recycle/sonarr/x.mkv")
    assert app.restore([bad])["done"] == 0 and app.delete_junk(paths=[bad])["done"] == 0 and there("outside/secret.txt") and there("_recycle/sonarr/x.mkv") and there("_recycle/other/x.txt"), bad
os.remove(os.path.join(d, "_recycle/sonarr/x.mkv"))
# symlinks: nothing escapes through a link in a bin, a bin that is a link, or a link where a file would go back
def link(to, rel, folder=False):
    p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    try: os.symlink(os.path.join(d, to), p, target_is_directory=folder); return True
    except (OSError, NotImplementedError): return False
if link("outside/secret.txt", "_recycle/radarr/Sly/file.mkv"):
    link("outside", "_recycle/radarr/Sly/dir", True)
    via = ["_recycle/radarr/Sly/file.mkv", "_recycle/radarr/Sly/dir/secret.txt"]
    assert not app.bin_list(), app.bin_list()
    assert app.restore(via)["done"] == 0 and app.delete_junk(paths=via)["done"] == 0 and app.delete_junk()["done"] >= 0 and there("outside/secret.txt")
    mk("_recycle/sonarr/Show L/e.mkv"); link("outside", "media/tv/Show L", True)
    r = app.restore(["_recycle/sonarr/Show L/e.mkv"]); assert r["done"] == 0 and r["errors"] and not there("outside/e.mkv") and there("_recycle/sonarr/Show L/e.mkv"), r
    shutil_rm = __import__("shutil").rmtree
    os.remove(os.path.join(d, "media/tv/Show L")); shutil_rm(os.path.join(d, "_recycle")); link("outside", "_recycle/radarr", True)
    assert not app.bin_list() and app.restore(["_recycle/radarr/secret.txt"])["done"] == 0 and app.delete_junk(paths=["_recycle/radarr/secret.txt"])["done"] == 0
    app.delete_junk(); assert there("outside/secret.txt"), "a bin that is a link is left alone"
    os.remove(os.path.join(d, "_recycle/radarr"))
    print("recycle bin symlinks tested")
else:
    print("SKIP: this system does not allow symlinks, the symlink checks did not run")
# Delete for good: the chosen ones, or everything; the purge by age is for the cleaner's own junk only (the arrs empty their bins)
mk(film); mk(ep); mk("_junk/media/tv/Gone/a.txt"); mk("_junk/media/tv/Gone/b.txt"); age(film, 60)
assert app.delete_junk(7)["done"] == 0 and there(film), "no second purge for the arr bins"
assert app.delete_junk(paths=[])["done"] == 0 and there(film) and there("_junk/media/tv/Gone/a.txt"), "an empty choice erases nothing"
r = app.delete_junk(paths=[film, "media/tv/Gone/a.txt"]); assert r["done"] == 2 and not r["errors"] and not there(film) and not there("_junk/media/tv/Gone/a.txt") and there(ep) and there("_junk/media/tv/Gone/b.txt"), r
r = app.delete_junk(paths=["media/tv/nothing.txt"]); assert r["done"] == 0 and r["errors"], r
mk(film); assert app.delete_junk()["done"] >= 3 and not app.junk_list() and not app.bin_list() and there("_recycle/radarr") and there(back)
# the daily purge of the cleaner's junk runs when the scheduled clean is off
class Stop(BaseException): pass
def one_day(days, read_only=False):
    """Run the scheduler for two ticks of the same day; returns (old file erased, a second old file erased on the second tick, arr file kept)."""
    app.write_json("settings.json", app.clean_settings({"purgeDays": days})); assert not app.settings()["schedule"]["on"]
    stamps = app.read_json("junked.json", {})
    for n in ("one", "two"): stamps["media/tv/Daily/%s.txt" % n] = time.time() - 10 * 86400
    app.write_json("junked.json", stamps); mk("_junk/media/tv/Daily/one.txt"); mk(ep); age(ep, 60)
    ticks, real = [], app.time.sleep
    def tick(s):
        ticks.append(s)
        if len(ticks) == 2: raise Stop
        mk("_junk/media/tv/Daily/two.txt")
    app.time.sleep, app.READ_ONLY = tick, read_only
    try: app.scheduler()
    except Stop: pass
    finally: app.time.sleep, app.READ_ONLY = real, False
    out = (not there("_junk/media/tv/Daily/one.txt"), not there("_junk/media/tv/Daily/two.txt"), there(ep))
    app.delete_junk(); return out
assert one_day(7) == (True, False, True), "schedule off: junk older than 7 days is still erased, once a day"
assert one_day(0) == (False, False, True) and one_day(7, read_only=True) == (False, False, True)
# a purge that fails is not tried again until tomorrow and does not hold up the scheduled clean
app.write_json("settings.json", app.clean_settings({"purgeDays": 7, "schedule": {"on": True}}))
ticks, purges, runs, real = [], [], [], (app.time.sleep, app.delete_junk, app.next_run, app.run_auto)
def tick(s):
    ticks.append(s)
    if len(ticks) == 3: raise Stop
def broken(*a, **k): purges.append(a); raise OSError("disk trouble")
app.time.sleep, app.delete_junk = tick, broken
app.next_run, app.run_auto = lambda plan, now: datetime.datetime.min, lambda how: runs.append(how) or {}
try: app.scheduler()
except Stop: pass
finally: app.time.sleep, app.delete_junk, app.next_run, app.run_auto = real
assert len(purges) == 1 and runs == ["schedule"] * 3, (len(purges), runs)
os.remove(os.path.join(app.CONFIG, "settings.json"))
__import__("shutil").rmtree(os.path.join(d, "media/movies/Old Film (1999)")); __import__("shutil").rmtree(os.path.join(d, "media/tv/Show B"))
# put back what the tests below expect in Junk
for p in app.quarantine("tv", [i["path"] for i in app.scan("tv") if i["cat"] in ("junk", "image", "sample", "folder")])["errors"]: raise AssertionError(p)
# franchise folders are NOT duplicates; the same film twice IS; CD parts are not
import shutil
mk("media/movies/Bad Boys/Bad Boys 1995 (1080p).mkv", 900*MB); mk("media/movies/Bad Boys/Bad.Boys.II.2003.1080.BluRay.mp4", 900*MB); mk("media/movies/Bad Boys/Bad.Boys.For.Life.2020.mp4", 900*MB)
mk("media/movies/Braveheart/Braveheart [HDRip][CD1].avi", 900*MB); mk("media/movies/Braveheart/Braveheart [HDRip][CD2].avi", 900*MB)
mk("media/movies/Heat (1995)/Heat.1995.720p.mkv", 900*MB); mk("media/movies/Heat 1995 1080p/Heat.1995.1080p.BluRay.mkv", 900*MB)
assert app.film_key("Bad.Boys.II.2003.1080.BluRay.X264.YIFY.mp4") == ("bad boys ii", "2003") and app.film_key("Braveheart [HDRip][CD1].avi") is None
found_dups = sorted(i["name"] for i in app.scan("movies") if i["cat"] == "dup")
assert len(found_dups) == 2 and all("Heat" in n for n in found_dups), found_dups
parts_found = sorted(i["name"] for i in app.scan("movies") if i["cat"] == "parts")
assert parts_found == ["Braveheart [HDRip][CD1].avi", "Braveheart [HDRip][CD2].avi"], parts_found
assert app.part_number("Braveheart [HDRip][CD2].avi") == 2 and app.part_key("Braveheart [HDRip][CD1].avi") == app.part_key("Braveheart [HDRip][CD2].avi")
job = {"id": "t", "status": "running", "progress": 0, "msg": ""}; app.join_job(job, "movies", [])
assert job["status"] == "failed", job
# the same film in two differently named folders is ONE card
mk("media/movies/www.Site.org - Dune 2021/Dune.2021.720p.mkv", 900*MB); mk("media/movies/Dune (2021)/Dune.2021.1080p.mkv", 900*MB)
dune = [i for i in app.scan("movies") if "Dune" in i["name"]]
assert len(dune) == 2 and len({i["group"] for i in dune}) == 1, dune
for fol in ("www.Site.org - Dune 2021", "Dune (2021)"): shutil.rmtree(os.path.join(d, "media/movies", fol))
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

import shutil as _sh
if _sh.which("ffmpeg") and _sh.which("ffprobe"):
    import subprocess
    keep_mb = app.MB; app.MB = 1024   # tiny files count as "big" for this test
    for n in (1, 2):
        sub_dir = os.path.join(d, "media/movies/Short Film"); os.makedirs(sub_dir, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=3:size=320x240:rate=15", "-f", "lavfi", "-i", "sine=duration=3",
                        "-c:v", "mpeg4", "-q:v", "2", "-shortest", os.path.join(sub_dir, "Short Film (2000) [CD%d].avi" % n)], check=True)
    ps = [i["path"] for i in app.scan("movies") if i["cat"] == "parts"]
    assert len(ps) == 2, ps
    job = {"id": "j1", "status": "running", "progress": 0, "msg": ""}; app.join_job(job, "movies", ps)
    assert job["status"] == "done", job
    assert os.path.exists(os.path.join(d, "media/movies/Short Film/Short Film (2000).avi"))
    assert sum(1 for j in app.junk_list() if "Short Film" in j["path"]) == 2
    assert "checked" in job["msg"] and "1 joins" in job["msg"] and job["msg"].startswith("joined into Short Film (2000).avi"), job
    jl = app.probe_seconds(os.path.join(d, "media/movies/Short Film/Short Film (2000).avi")); assert abs(jl - 6) < 1, jl
    # a part whose audio is missing must be refused, with the parts left where they were
    for n in (1, 2):
        sub_dir = os.path.join(d, "media/movies/Silent Film"); os.makedirs(sub_dir, exist_ok=True)
        args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=3:size=320x240:rate=15"]
        if n == 1: args += ["-f", "lavfi", "-i", "sine=duration=3"]
        args += ["-c:v", "mpeg4", "-q:v", "2"] + (["-shortest"] if n == 1 else []) + [os.path.join(sub_dir, "Silent Film (2001) [CD%d].avi" % n)]
        subprocess.run(args, check=True)
    ps2 = [i["path"] for i in app.scan("movies") if i["cat"] == "parts" and "Silent" in i["path"]]
    job2 = {"id": "j2", "status": "running", "progress": 0, "msg": ""}; app.join_job(job2, "movies", ps2)
    assert job2["status"] == "failed" and os.path.exists(os.path.join(d, ps2[0])) and os.path.exists(os.path.join(d, ps2[1])), job2
    assert not [f for f in os.listdir(os.path.join(d, "media/movies/Silent Film")) if f.endswith((".mkv", ".part"))], "no half-made file left behind"
    shutil.rmtree(os.path.join(d, "media/movies/Silent Film"))
    app.MB = keep_mb
    shutil.rmtree(os.path.join(d, "media/movies/Short Film")); shutil.rmtree(os.path.join(d, "_junk/media/movies/Short Film"))
    print("join tested end to end")

# which duplicate to suggest keeping: all of it comes from the settings
mk_ = lambda n, mb: {"path": "media/tv/X/" + n, "size": mb * MB}
ark = [mk_("The Ark S03E06 720p AMZN WEB-DL.mkv", 1230), mk_("The.Ark.S03E06.1080p.HEVC.x265.mkv", 481), mk_("The Ark S03E06 360p.mkv", 150), mk_("The Ark S03E06 2160p.mkv", 9000)]
space = {"good": [1080, 720], "source": True, "hevc": True, "size": "smaller"}
best = lambda items, rank: max(items, key=lambda v: app.keep_score(v, rank))["path"]
assert best(ark, space).endswith("1080p.HEVC.x265.mkv")
assert best(ark, {"good": [], "hevc": True, "size": "larger"}).endswith("2160p.mkv"), "no good list: highest resolution wins"
assert best(ark, {"good": [720], "hevc": True, "size": "smaller"}).endswith("720p AMZN WEB-DL.mkv"), "only 720p is good"
two = [mk_("Show S01E01 720p x264.mkv", 900), mk_("Show S01E01 1080p x264.mkv", 1400)]
assert best(two, space).endswith("720p x264.mkv") and best(two, {**space, "size": "larger"}).endswith("1080p x264.mkv")
heva = [mk_("S 720p x264.mkv", 500), mk_("S 720p x265.mkv", 900)]
assert best(heva, space).endswith("x265.mkv") and best(heva, {**space, "hevc": False}).endswith("720p x264.mkv")
assert [app.source_of(n) for n in ("S 720p HDTV x264.mkv", "S 720p AMZN WEB-DL.mkv", "S.720p.WEBRip.mkv", "S 1080p BluRay.mkv", "S 720p.mkv", "S HDCAM.mkv")] == [1, 3, 2, 4, 2, 0]
hd = [mk_("T S03E20 720p HDTV x264.mkv", 870), mk_("T S03E20 720p WEB-DL x264.mkv", 972)]
assert best(hd, space).endswith("WEB-DL x264.mkv"), "same resolution: the better source wins even though it is larger"
assert best(hd, {**space, "source": False}).endswith("HDTV x264.mkv"), "source ignored: the smaller file wins"
assert [app.quality_of(n)[0] for n in ("S 4K.mkv", "S UHD.mkv", "S 1080i.ts", "S 576p.mkv", "S 480p.mkv", "S.mkv")] == [2160, 2160, 1080, 576, 480, 0]
assert app.quality_of("S 1080p AV1.mkv")[1] and app.quality_of("S 1080p H.265.mkv")[1] and not app.quality_of("S 1080p H264.mkv")[1]
assert [app.source_of(n) for n in ("S 1080p WEB H264.mkv", "S 1080p WEBRip.mkv", "S 1080p Remux.mkv", "S DVDSCR.avi", "S 480p DVDRip.avi", "S.WEB-DL.mkv", "S HDTV.mkv")] == [3, 2, 4, 0, 1, 3, 1]
assert app.is_fixed("S.S01E01.PROPER.720p.mkv") and app.is_fixed("S REPACK 720p.mkv") and not app.is_fixed("S 720p.mkv")
fx = [mk_("S S01E01 720p WEB-DL x264.mkv", 800), mk_("S S01E01 PROPER 720p WEB-DL x264.mkv", 900)]
assert best(fx, space).endswith("PROPER 720p WEB-DL x264.mkv"), "the corrected release beats the original, even though larger"
cfg = app.clean_settings({"dupGood": [1080, "720", 99, "x"], "dupHevc": False, "dupSize": "larger"})
assert cfg["dupGood"] == [1080, 720] and cfg["dupHevc"] is False and cfg["dupSize"] == "larger", cfg
assert app.clean_settings({})["dupGood"] == [720, 1080] or app.clean_settings({})["dupGood"] == [1080, 720]
# organise: collection folders and loose files get one folder per film
assert app.folder_name("Bad.Boys.II.2003.1080.BluRay.X264.YIFY") == "Bad Boys II (2003)"
assert app.folder_name("01 The Mummy 1 - Action 1999 Eng Subs 1080p [H264-mp4]") == "The Mummy 1 (1999)"
assert app.folder_name("1. 007 - tt0055928 Dr. No (1962) KartiKing DMMovies") == "007 - Dr No (1962)"
assert app.folder_name("Braveheart [HDRip][CD1]") == "Braveheart"
assert app.folder_name("03 Home Alone 3 - Family Comedy 1997 Eng Subs") == "Home Alone 3 (1997)" and app.folder_name("01 X-Men - Action 2000 Eng Rus") == "X-Men (2000)"
col = "media/movies/Bad Boys Collection/"
mk(col + "Bad.Boys.1995.1080p.mkv", 900*MB); mk(col + "Bad.Boys.1995.1080p.en.srt", 20); mk(col + "Bad.Boys.II.2003.1080p.mkv", 900*MB); mk(col + "Bad.Boys.For.Life.2020.mp4", 900*MB)
mk(col + "poster.jpg", 20)
mk("media/movies/Loose.Film.2010.720p.mkv", 900*MB)
mk("media/movies/Braveheart Set/Braveheart [CD1].avi", 900*MB); mk("media/movies/Braveheart Set/Braveheart [CD2].avi", 900*MB); mk("media/movies/Braveheart Set/Alien.1979.mkv", 900*MB)
mk("media/movies/Single (2001)/Single.2001.mkv", 900*MB)
plan = app.split_plan("movies"); names = sorted(i["film"] for i in plan)
assert names == ["Alien (1979)", "Bad Boys (1995)", "Bad Boys For Life (2020)", "Bad Boys II (2003)", "Braveheart", "Loose Film (2010)"], names
bb = next(i for i in plan if i["film"] == "Bad Boys (1995)"); assert len(bb["files"]) == 2 and any(f["from"].endswith(".en.srt") for f in bb["files"]), bb
bv = next(i for i in plan if i["film"] == "Braveheart"); assert len(bv["files"]) == 2
r = app.split_apply("movies", [i["id"] for i in plan]); assert r["done"] == 6 and not r["errors"], r
assert os.path.exists(os.path.join(d, "media/movies/Bad Boys (1995)/Bad.Boys.1995.1080p.mkv")) and os.path.exists(os.path.join(d, "media/movies/Bad Boys (1995)/Bad.Boys.1995.1080p.en.srt"))
assert os.path.exists(os.path.join(d, "media/movies/Loose Film (2010)/Loose.Film.2010.720p.mkv")) and os.path.exists(os.path.join(d, "media/movies/Braveheart/Braveheart [CD2].avi"))
assert not app.split_plan("movies"), "nothing left to organise"
assert os.path.exists(os.path.join(d, col, "poster.jpg")), "other files stay behind"
u = app.split_undo(); assert u["done"] == 8 and not u["errors"], u
assert os.path.exists(os.path.join(d, col, "Bad.Boys.1995.1080p.mkv")) and os.path.exists(os.path.join(d, "media/movies/Loose.Film.2010.720p.mkv")) and len(app.split_plan("movies")) == 6
shutil.rmtree(os.path.join(d, "media/movies/Bad Boys Collection")); shutil.rmtree(os.path.join(d, "media/movies/Braveheart Set")); shutil.rmtree(os.path.join(d, "media/movies/Single (2001)")); os.remove(os.path.join(d, "media/movies/Loose.Film.2010.720p.mkv"))
# Plex: the rescan goes to the right libraries, with the token in a header
import http.server as _hs
seen = []
class FakePlex(_hs.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_PUT(self):
        seen.append((self.path, self.headers.get("X-Plex-Token")))
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
    def do_GET(self):
        seen.append((self.path, self.headers.get("X-Plex-Token")))
        body = b'{"MediaContainer": {"Directory": [{"key": "1", "type": "movie"}, {"key": "2", "type": "show"}, {"key": "3", "type": "photo"}]}}'
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
fp = _hs.ThreadingHTTPServer(("127.0.0.1", 0), FakePlex); threading.Thread(target=fp.serve_forever, daemon=True).start()
os.environ["PLEX_URL"], os.environ["PLEX_TOKEN"] = "http://127.0.0.1:%d" % fp.server_port, "secret"
assert app.plex_scan("movies") == {"done": 1, "errors": []} and ("/library/sections/1/refresh", "secret") in seen and not any("/2/" in p for p, _ in seen)
assert app.plex_scan(None)["done"] == 2 and all("secret" not in p for p, _ in seen), "token only in the header"
os.makedirs(os.path.join(app.DATA, app.LIBRARIES["movies"]), exist_ok=True)
open(os.path.join(app.DATA, app.LIBRARIES["movies"], "keep.txt"), "w").close()  # a library folder with something in it
before = len(seen); assert app.plex_scan("movies", True)["done"] == 1
for _ in range(60):
    if ("/library/sections/1/emptyTrash", "secret") in seen: break
    time.sleep(0.5)
assert ("/library/sections/1/emptyTrash", "secret") in seen, "trash emptied after the rescan"
assert app.settings()["plexTrash"] is True
os.environ["PLEX_URL"] = "http://127.0.0.1:1"; assert app.plex_scan("tv")["errors"]
os.environ["PLEX_URL"] = os.environ["PLEX_TOKEN"] = ""; assert app.plex_scan()["errors"] and app.settings()["plexAuto"] is True
fp.shutdown()
# logs: actions are written to a rotating file and can be read back
app.setup_logging()
app.log.info("clean tv: 0 moved to junk, test line")
text = app.read_log(50)
assert "test line" in text and "INFO" in text, text
assert any(type(h_).__name__ == "TimedRotatingFileHandler" and h_.backupCount >= 14 for h_ in app.log.handlers)
# ignore: one copy of a pair is kept, the pair stops being a duplicate; undo brings it back
mk("media/tv/Show A/S09/Show A S09E01.mkv", 400*MB); mk("media/tv/Show A/S09/Show A S09E01 alternate ending.mkv", 400*MB)
pair = [i for i in app.scan("tv") if "S09E01" in i["name"]]; assert len(pair) == 2 and all(i["cat"] == "dup" for i in pair), pair
assert {i["dupkey"] for i in pair} == {"S09E01"}, pair
alt = [i["path"] for i in pair if "alternate" in i["name"]]
assert app.ignore("tv", alt)["done"] == 1
assert not [i for i in app.scan("tv") if "S09E01" in i["name"] and i["cat"] == "dup"], "the pair must stop being a duplicate"
assert app.read_json("ignored.json", {})[alt[0]]["cat"] == "dup"
assert app.ignore("tv", alt, undo=True)["done"] == 1 and len([i for i in app.scan("tv") if i["cat"] == "dup" and "S09E01" in i["name"]]) == 2
shutil.rmtree(os.path.join(d, "media/tv/Show A/S09"))

srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
app.Handler.log_message = lambda *x: None
def get(path, user="killian", data=None, extra={}):
    req = urllib.request.Request("http://127.0.0.1:%d/%s" % (srv.server_port, path), data=data,
                                 headers={**({"Remote-User": user} if user else {}), **extra})
    try:
        with urllib.request.urlopen(req) as res: return res.status, res.read()
    except urllib.error.HTTPError as e: return e.code, b""
# sign-in is the gate's job (knas-auth tests cover sessions, tokens only on /api/*, CSRF); here: only the gate is believed
assert get("")[0] == 200 and get("", user=None)[0] == 401 and get("api/all", user=None)[0] == 401
# MCUX3-8 AC-1 over HTTP: /api/all junk items have "junked", the top-level key set is the one of 1.1.1
allj = json.loads(get("api/all")[1])
assert set(allj) == {"tv", "movies", "junk", "disk", "readOnly", "settings", "runs", "plex", "conn", "seerr", "version", "ignored", "next", "auth", "languages"}, sorted(allj)
assert allj["junk"] and all(re.fullmatch(r"\d{4}-\d\d-\d\d|", j["junked"]) and "junked" in j for j in allj["junk"]), allj["junk"][:2]
# MC-UX-3 R0 (MCUX3-1 AC-1): the page files are served from /ui/<name>.js|css (lower-case names of files in app/ui/), nothing else
UIDIR = os.path.join(os.path.dirname(os.path.abspath(app.__file__)), "ui")
def geth(path, user="killian", extra={}):
    req = urllib.request.Request("http://127.0.0.1:%d/%s" % (srv.server_port, path), headers={**({"Remote-User": user} if user else {}), **extra})
    try:
        with urllib.request.urlopen(req) as res: return res.status, res.headers, res.read()
    except urllib.error.HTTPError as e: return e.code, e.headers, b""
ui_files = sorted(os.listdir(UIDIR))
assert {"core.js", "boot.js", "base.css"} <= set(ui_files) and all(re.match(r"^[a-z]+\.(js|css)$", n) for n in ui_files), ui_files
for n in ui_files:
    code, hd, body = geth("ui/" + n)
    assert code == 200 and hd["Content-Type"] == ("text/css" if n.endswith(".css") else "text/javascript") and body == open(os.path.join(UIDIR, n), "rb").read(), (n, code, hd["Content-Type"])
    assert hd["Cache-Control"] == "no-store" and hd["X-Content-Type-Options"] == "nosniff", (n, dict(hd))
    assert geth("ui/" + n, user=None)[0] == 401, n
for n in ("logo.svg", "favicon.svg"):   # MC-DOCS-1: in gate mode the icons sit behind the same sign-in as the page
    code, hd, body = geth(n); assert code == 200 and hd["Content-Type"] == "image/svg+xml" and body == open(os.path.join(UIDIR, "..", n), "rb").read(), (n, code)
    assert geth(n, user=None)[0] == 401, n
code, hd, body = geth("ui/core.js", extra={"Accept-Encoding": "gzip"}); assert code == 200 and hd["Content-Encoding"] == "gzip", dict(hd)   # gzip as today
for bad in ("ui/../app.py", "ui/x.py", "ui/Core.js", "ui/nope.js", "ui.js", "ui.css", "ui/%2e%2e/app.py", "ui/core.js/", "ui//core.js", "ui/core.JS", "ui/", "ui/ui.html"):
    assert get(bad)[0] == 404 and get(bad, user=None)[0] == 401, bad
app.TRUSTED_GATE = {"10.9.9.9"}                       # a forged Remote-User from any other address is refused
assert get("")[0] == 401 and get("api/delete", data=b"{}", extra={"X-Cleaner": "1"})[0] == 401 and app.junk_list()
app.TRUSTED_GATE = {"127.0.0.1"}
code, body = get("api/all"); assert code == 200 and set(json.loads(body)) == {"tv", "movies", "junk", "disk", "readOnly", "settings", "runs", "next", "ignored", "plex", "conn", "seerr", "version", "auth", "languages"}
assert get(a["poster"])[0] == 200 and get("poster/../app.py")[0] == 404
assert get("api/delete", data=b"{}")[0] == 403
app.READ_ONLY = True
assert json.loads(get("api/delete", data=b"{}", extra={"X-Cleaner": "1"})[1])["done"] == 0 and app.junk_list()
app.READ_ONLY = False
# recycle bins over the page's routes: listed with their source, restored, erased one by one, refused in preview mode
def call(route, body): return json.loads(get("api/" + route, data=json.dumps(body).encode(), extra={"X-Cleaner": "1"})[1])
one, two = "_recycle/radarr/Web Film (2001)/Web Film.mkv", "_recycle/sonarr/Web Show/Season 2/e.mkv"
mk(one); mk(two)
assert {j["path"]: j["from"] for j in json.loads(get("api/all")[1])["junk"] if j["path"] in (one, two)} == {one: "radarr", two: "sonarr"}
app.READ_ONLY = True
for route, body in (("delete", {"paths": [one]}), ("restore", {"paths": [one]})):
    assert call(route, body)["done"] == 0, (route, body)
app.READ_ONLY = False
junk_before = len(app.junk_list())
assert call("delete", {"paths": []})["done"] == 0
for raw in (b"{}", b"", b"[]", b"null", b'["paths"]', b'{"paths": null}', b'{"paths": "all"}', b'{"paths": {}}'):   # without a list of paths, "everything" is never assumed
    r = json.loads(get("api/delete", data=raw, extra={"X-Cleaner": "1"})[1]); assert r["done"] == 0 and r["errors"] == ["reload the page and try again"], (raw, r)
assert len(app.junk_list()) == junk_before and len(app.bin_list()) == 2
assert call("delete", {"paths": [one]})["done"] == 1 and [j["path"] for j in app.bin_list()] == [two] and len(app.junk_list()) == junk_before
assert call("restore", {"paths": [two]})["done"] == 1 and os.path.exists(os.path.join(d, "media/tv/Web Show/Season 2/e.mkv")) and not app.bin_list()
__import__("shutil").rmtree(os.path.join(d, "media/tv/Web Show"))
# MC-UX-3 FIXB D2: the dialog of "Run low-risk clean now" says what the run will do: GET /api/clean-preview counts what moves and what is erased for good
base_settings = app.read_json("settings.json", {})
for rel in ("pv-old.txt", "pv-edge.txt", "pv-fresh.txt", "pv-nostamp.txt"): mk("_junk/media/tv/Show A/S01/" + rel)
stamps, nowt = app.read_json("junked.json", {}), time.time()
stamps.update({"media/tv/Show A/S01/pv-old.txt": nowt - 14.9 * 86400, "media/tv/Show A/S01/pv-edge.txt": nowt - 14 * 86400 + 30, "media/tv/Show A/S01/pv-fresh.txt": nowt - 3600}); app.write_json("junked.json", stamps)
mk(show + "pv-new1.txt"); mk(show + "pv-new2.nfo")
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "purgeDays": 0}))
pv = app.clean_preview(); n0 = pv["moves"]; assert n0 >= 2 and pv["deletes"] == 0 and pv["purgeDays"] == 0 and not pv["overLimit"], pv   # purge off: nothing is erased
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "purgeDays": 14}))
pv = app.clean_preview(); assert pv["moves"] == n0 and pv["deletes"] == 1 and pv["purgeDays"] == 14 and pv["deleteSize"] == 10, pv   # 14.9 days: erased; 13.99 days, 1 hour and no stamp: kept (strict, as delete_junk)
code, body = get("api/clean-preview"); assert code == 200 and json.loads(body) == pv, body
app.READ_ONLY = True; assert json.loads(get("api/clean-preview")[1]) == pv and get("api/clean-preview", user=None)[0] == 401; app.READ_ONLY = False   # a look, allowed in preview mode
assert os.path.exists(os.path.join(d, show, "pv-new1.txt")) and os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-old.txt")), "the preview changes nothing"
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "purgeDays": 14, "limit": 1})); pv = app.clean_preview()
assert pv["moves"] == 0 and pv["overLimit"] == n0 and pv["limit"] == 1 and pv["deletes"] == 1, pv   # over the limit nothing moves, the purge still runs
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "purgeDays": 14}))
run = app.run_auto("test"); assert run["moved"] == n0 and run["deleted"] == 1, run
assert not os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-old.txt")) and all(os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/" + n)) for n in ("pv-edge.txt", "pv-fresh.txt", "pv-nostamp.txt"))
assert json.loads(get("api/run", data=b"{}", extra={"X-Cleaner": "1"})[1]).get("deleted") == 0, "/api/run says how many were erased"
mk("_junk/media/tv/Show A/S01/pv-old2.txt"); st = app.read_json("junked.json", {}); st["media/tv/Show A/S01/pv-old2.txt"] = nowt - 20 * 86400; app.write_json("junked.json", st)
pv = app.clean_preview(); out = json.loads(get("api/run", data=b"{}", extra={"X-Cleaner": "1"})[1]); assert pv["deletes"] == out["deleted"] == 1 and out["done"] == pv["moves"], (pv, out)   # the count shown is what the run erases
app.write_json("settings.json", base_settings)
for rel in ("pv-edge.txt", "pv-fresh.txt", "pv-nostamp.txt"): os.remove(os.path.join(d, "_junk/media/tv/Show A/S01/" + rel))
st = app.read_json("junked.json", {}); app.write_json("junked.json", {k: v for k, v in st.items() if "/pv-" not in k})
# FIXB round 2: the dialog's count is a ceiling. A run that would erase more than the dialog showed does nothing at all
def pv_arm(name, age):
    mk("_junk/media/tv/Show A/S01/" + name); st = app.read_json("junked.json", {}); st["media/tv/Show A/S01/" + name] = time.time() - age * 86400; app.write_json("junked.json", st)
def pv_gone(*names):
    for n in names:
        for pth in ("_junk/media/tv/Show A/S01/" + n, "media/tv/Show A/" + n):
            if os.path.exists(os.path.join(d, pth)): os.remove(os.path.join(d, pth))
    st = app.read_json("junked.json", {}); app.write_json("junked.json", {k: v for k, v in st.items() if "/pv-" not in k})
RUN = lambda body: json.loads(get("api/run", data=json.dumps(body).encode(), extra={"X-Cleaner": "1"})[1])
app.write_json("settings.json", app.clean_settings({"keep": ["keep me"], "purgeDays": 14}))
mk(show + "pv-n3.txt"); pv_arm("pv-x1.txt", 13.9); pv = app.clean_preview(); assert pv["deletes"] == 0 and pv["moves"] >= 1, pv   # the dialog shows 0 deletions
pv_arm("pv-x1.txt", 15)   # then the file ages across the cutoff while the dialog is open
r = app.run_auto("run now", 0); assert r["moved"] == 0 and r["deleted"] == 0 and r["note"] == "More files are now due for deletion than the dialog showed. Open Clean now again." and r["stale"], r
assert os.path.exists(os.path.join(d, show, "pv-n3.txt")) and os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-x1.txt")), "nothing moved, nothing erased"
out = RUN({"expectDeletes": 0}); assert out["done"] == 0 and out["deleted"] == 0 and out["stale"] and "Open Clean now again" in out["errors"][0], out
assert os.path.exists(os.path.join(d, show, "pv-n3.txt")) and os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-x1.txt"))
out = RUN({"expectDeletes": 1}); assert out["deleted"] == 1 and out["done"] >= 1 and not out.get("stale") and not os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-x1.txt")), out   # equal: runs normally
pv_gone("pv-n3.txt"); mk(show + "pv-n3.txt"); pv_arm("pv-x2.txt", 20)
out = RUN({}); assert out["deleted"] == 1 and out["done"] >= 1 and "stale" not in out, out   # field absent: as before
mk(show + "pv-n3.txt"); pv_arm("pv-x3.txt", 20); r = app.run_auto("schedule", 0); assert r["deleted"] == 1 and not r.get("stale"), r   # the scheduler never sends it
mk(show + "pv-n3.txt"); pv_arm("pv-x4.txt", 20); out = RUN({"expectDeletes": "many"}); assert out["deleted"] == 1, out   # a value that is not a count is ignored
mk(show + "pv-n3.txt"); pv_arm("pv-x5.txt", 20); pv_arm("pv-x6.txt", 20); assert RUN({"expectDeletes": 1})["deleted"] == 0, "2 due, the dialog said 1: refused"
assert os.path.exists(os.path.join(d, "_junk/media/tv/Show A/S01/pv-x5.txt")); assert RUN({"expectDeletes": 5})["deleted"] == 2
pv_gone("pv-n3.txt", "pv-x1.txt", "pv-x2.txt", "pv-x3.txt", "pv-x4.txt", "pv-x5.txt", "pv-x6.txt")
# junk_older_than: a stamp that is not a number is skipped, a numeric string counts, a stamps file that is not an object is empty (nothing crashes)
for n, v in (("pv-s1.txt", str(time.time() - 20 * 86400)), ("pv-s2.txt", "abc"), ("pv-s3.txt", None), ("pv-s4.txt", [1]), ("pv-s5.txt", time.time() - 20 * 86400)): pv_arm(n, 0); st = app.read_json("junked.json", {}); st["media/tv/Show A/S01/" + n] = v; app.write_json("junked.json", st)
due = sorted(os.path.basename(i["path"]) for i in app.junk_older_than(14)); assert due == ["pv-s1.txt", "pv-s5.txt"], due
assert app.clean_preview()["deletes"] == 2
good = app.read_json("junked.json", {}); app.write_json("junked.json", [1, 2]); assert app.junk_older_than(14) == [] and app.clean_preview()["deletes"] == 0 and app.delete_junk(14)["done"] == 0; app.write_json("junked.json", good)
pv_gone("pv-s1.txt", "pv-s2.txt", "pv-s3.txt", "pv-s4.txt", "pv-s5.txt")
# split_left never breaks GET /api/split, whatever the journal holds
for bad in ({"when": "x", "moves": [{"from": 5}]}, {"moves": 5}, {"moves": [None, {"from": None}]}, [1], "x", {"moves": [{"from": "media/movies/\x00/a.mkv"}]}):
    app.write_json("splits.json", bad); assert app.split_left("movies") == [], bad
    code, body = get("api/split"); assert code == 200 and json.loads(body)["left"] == [], (bad, code)
os.remove(os.path.join(app.CONFIG, "splits.json"))
app.write_json("settings.json", base_settings)
# MC-UX-3 FIXB D12: a film the last move left alone in a shared folder is reported (the plan no longer lists it), a film in its own folder is not
bond = "media/movies/Bond Collection/"; mk(bond + "Dr.No.1962.1080p.mkv", 900*MB); mk(bond + "Goldfinger.1964.1080p.mkv", 900*MB); mk(bond + "Goldfinger.1964.1080p.srt", 20)
assert app.split_left("movies") == [], "no move yet, nothing was left behind"
plan = {i["film"]: i for i in app.split_plan("movies")}; assert sorted(plan) == ["Dr No (1962)", "Goldfinger (1964)"], sorted(plan)
assert app.split_apply("movies", [plan["Dr No (1962)"]["id"]])["done"] == 1 and not app.split_plan("movies"), "one film left in the folder: the plan is empty"
assert app.split_left("movies") == [{"folder": "Bond Collection", "film": "Goldfinger (1964)"}], app.split_left("movies")
assert json.loads(get("api/split")[1])["left"] == app.split_left("movies") and json.loads(get("api/split")[1])["items"] == []
assert app.split_undo()["done"] == 1 and app.split_left("movies") == [] and len(app.split_plan("movies")) == 2, "undone: nothing left behind"
shutil.rmtree(os.path.join(d, "media/movies/Bond Collection"))
listed = [j["path"] for j in json.loads(get("api/all")[1])["junk"]]   # what "Delete all junk" sends: what the page shows
assert listed and len(listed) == len(app.junk_list())
assert get("api/settings", data=b'{"purgeDays": 7}', extra={"X-Cleaner": "1"})[0] == 200 and app.settings()["purgeDays"] == 7
late = "_recycle/radarr/Late Film (2002)/Late Film.mkv"; mk(late)   # an arr bins a file while the page is open
assert call("delete", {"paths": listed})["done"] == len(listed)
assert app.junk_list() == [] and [j["path"] for j in app.bin_list()] == [late] and os.path.exists(os.path.join(d, show, "Show A S01E01.mkv")), "a file the page did not list survives Delete all"
assert app.delete_junk(paths=[late])["done"] == 1
# --- connections typed in Settings, and the daily Seerr retry (a fake Seerr on a thread) -------------------------
class FakeSeerr(app.BaseHTTPRequestHandler):
    failed = [{"id": 57, "type": "movie", "createdAt": "2026-12-17T19:34:10.000Z", "requestedBy": {"displayName": "killiantelleria"}, "media": {"tmdbId": 1001, "mediaType": "movie"}},
              {"id": 58, "type": "tv", "createdAt": "2026-12-19T10:00:00.000Z", "requestedBy": {"username": "anna"}, "media": {"tmdbId": 2002, "mediaType": "tv"}}]
    retried, calls, lookup_fail, hold, extra = [], [], set(), threading.Event(), {}
    hold_lookups = False
    def log_message(self, *a): pass
    def _send(self, obj, code=200):
        body = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        FakeSeerr.calls.append(("GET", self.path, self.headers.get("X-Api-Key")))
        if self.headers.get("X-Api-Key") != "k-secret-123": return self._send({"message": "no"}, 403)
        if self.path.startswith("/api/v1/auth/me"): return self._send({"displayName": "tester"})
        m = re.match(r"^/api/v1/(movie|tv)/(\d+)$", self.path)
        if m and FakeSeerr.hold_lookups: FakeSeerr.hold.wait(30)
        if m and int(m.group(2)) in FakeSeerr.lookup_fail: return self._send({"message": "boom"}, 500)
        if m and m.group(1) == "movie": return self._send({"title": "Ray Gunn", "releaseDate": "2026-03-05"})
        if m: return self._send({"name": "Night Shift", "firstAirDate": "2024-09-01"})
        if "filter=failed" in self.path: return self._send(dict({"results": [r for r in FakeSeerr.failed if r["id"] not in FakeSeerr.retried or r["id"] == 58] + FakeSeerr.extra.get("rows", [])}, **FakeSeerr.extra.get("page", {})))
        self._send({}, 404)
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        FakeSeerr.calls.append(("POST", self.path, self.headers.get("X-Api-Key")))
        FakeSeerr.retried.append(int(self.path.split("/")[-2])); self._send({})
fs = app.ThreadingHTTPServer(("127.0.0.1", 0), FakeSeerr); threading.Thread(target=fs.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % fs.server_port
assert app.retry_failed("test")["note"].startswith("Seerr is not set up")                       # nothing configured: nothing happens
# MC-UX-1 / MCA-1 AC-1: Seerr not set up: the list answers 200 with the history only
app.write_json("seerr-retry.json", [{"when": "01 Jan 2026 08:00", "how": "schedule", "found": 1, "retried": 1, "stillFailed": 0, "note": ""}])
code, body = get("api/seerr-requests"); sr = json.loads(body)
assert code == 200 and set(sr) == {"set", "on", "next", "failed", "history", "error"}, sr
assert sr["set"] is False and sr["failed"] == [] and sr["next"] == "" and sr["error"] == "" and sr["history"][0]["how"] == "schedule", sr
assert get("api/seerr-requests", user=None)[0] == 401
os.remove(os.path.join(app.CONFIG, "seerr-retry.json"))
assert app.save_secrets({"seerrUrl": "not a url"})["errors"] and app.save_secrets({"seerrKey": "has space"})["errors"]
post = lambda path, obj: json.loads(get(path, data=json.dumps(obj).encode(), extra={"X-Cleaner": "1"})[1])
assert post("api/secrets", {"seerrUrl": base + "/", "seerrKey": "k-secret-123", "plexUrl": "http://p:1"})["done"] == 1
assert os.name == "nt" or oct(os.stat(os.path.join(app.CONFIG, "secrets.json")).st_mode & 0o777) == "0o600"   # permission bits exist on Linux only
assert app.secret("seerrUrl") == base and app.secret("seerrKey") == "k-secret-123"
page = get("api/all")[1].decode(); assert "k-secret-123" not in page and json.loads(page)["conn"]["seerrSet"] is True
assert "k-secret-123" not in open(os.path.join(app.CONFIG, "settings.json"), encoding="utf-8").read() if os.path.exists(os.path.join(app.CONFIG, "settings.json")) else True
assert post("api/secrets", {"seerrKey": ""})["done"] == 1 and app.secret("seerrKey") == "k-secret-123"   # blank = keep
assert post("api/seerr-test", {})["who"] == "tester" and post("api/seerr-test", {})["failed"] == 2
e = app.retry_failed("test")
assert (e["found"], e["retried"]) == (2, 2) and sorted(FakeSeerr.retried) == [57, 58] and e["stillFailed"] == 1, e
assert {c[0] for c in FakeSeerr.calls} == {"GET", "POST"} and all(c[1].startswith("/api/v1/") for c in FakeSeerr.calls)   # only reads and retries: no create, approve or delete
assert app.read_json("seerr-retry.json", [])[0]["retried"] == 2
app.READ_ONLY = True; n = len(FakeSeerr.calls)
assert app.retry_failed("test")["note"].startswith("preview mode") and len(FakeSeerr.calls) == n
app.READ_ONLY = False
assert post("api/settings", {"seerrRetry": {"on": False, "time": "09:30"}})["done"] == 1 and app.settings()["seerrRetry"] == {"on": False, "time": "09:30"}
assert app.settings()["plexAuto"] is True and app.clean_settings({})["seerrRetry"] == {"on": True, "time": "08:00"}
# test a connection with what is typed in the boxes, before saving (blank key = the saved one)
assert post("api/secrets", {"seerrUrl": base, "seerrKey": "k-secret-123"})["done"] == 1
assert post("api/seerr-test", {"seerrUrl": base, "seerrKey": "wrong"})["errors"] and post("api/seerr-test", {"seerrUrl": base, "seerrKey": ""})["who"] == "tester"
assert post("api/seerr-test", {"seerrUrl": "nonsense"})["errors"] and post("api/seerr-test", {"seerrUrl": "http://127.0.0.1:1"})["errors"]
class FakePlex(app.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ok = self.headers.get("X-Plex-Token") == "plex-secret"
        body = json.dumps({"MediaContainer": {"Directory": [{"key": "1"}, {"key": "2"}]}} if ok else {}).encode()
        self.send_response(200 if ok else 401); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
fp2 = app.ThreadingHTTPServer(("127.0.0.1", 0), FakePlex); threading.Thread(target=fp2.serve_forever, daemon=True).start()
pb = "http://127.0.0.1:%d" % fp2.server_port
assert post("api/plex-test", {"plexUrl": pb, "plexToken": "plex-secret"})["libraries"] == 2 and post("api/plex-test", {"plexUrl": pb, "plexToken": "nope"})["errors"]
assert post("api/plex-test", {"plexUrl": pb, "plexToken": ""})["errors"]          # nothing saved for Plex yet, so a blank token is an error
fp2.shutdown()
# --- MC-UX-1 / MCA-1: failed requests list, retry one, count, version -------------------------------------------
LOGIN_KEY = "k-secret-123"; responses = []
def seerr_get(path="api/seerr-requests"):
    code, body = get(path); responses.append(body); return code, json.loads(body)
assert post("api/settings", {"seerrRetry": {"on": True, "time": "08:00"}})["done"] == 1
app.TITLES.clear(); FakeSeerr.retried.clear(); del FakeSeerr.calls[:]
app.write_json("seerr-retry.json", [{"when": "w%d" % i, "how": "schedule", "found": 0, "retried": 0, "stillFailed": 0, "note": ""} for i in range(25)])
code, sr = seerr_get()                                                                                       # AC-2
assert code == 200 and sr["set"] is True and sr["error"] == "" and [r["id"] for r in sr["failed"]] == [58, 57], sr   # newest first
assert sr["failed"][0] == {"id": 58, "title": "Night Shift", "year": "2024", "type": "tv", "requestedBy": "anna", "created": "2026-12-19T10:00:00.000Z"}, sr["failed"][0]
assert sr["failed"][1] == {"id": 57, "title": "Ray Gunn", "year": "2026", "type": "movie", "requestedBy": "killiantelleria", "created": "2026-12-17T19:34:10.000Z"}, sr["failed"][1]
assert len(sr["history"]) == 20 and sr["history"][0]["when"] == "w0" and sr["next"]
looked = lambda: [c for c in FakeSeerr.calls if re.match(r"^/api/v1/(movie|tv)/", c[1])]
assert len(looked()) == 2
seerr_get(); assert len(looked()) == 2, "titles are cached: no second lookup"
app.TITLES.clear(); FakeSeerr.lookup_fail = {2002}                                                           # AC-3
code, sr = seerr_get(); assert code == 200 and [r["title"] for r in sr["failed"]] == ["TMDB 2002", "Ray Gunn"] and sr["error"] == "", sr
FakeSeerr.lookup_fail = set(); app.TITLES.clear()
assert post("api/secrets", {"seerrKey": "wrong-key"})["done"] == 1                                           # Seerr refuses the key
code, sr = seerr_get(); assert code == 200 and sr["error"] and sr["failed"] == [] and len(sr["history"]) == 20 and LOGIN_KEY not in sr["error"], sr
assert post("api/secrets", {"seerrKey": LOGIN_KEY})["done"] == 1
hang = socket.socket(); hang.bind(("127.0.0.1", 0)); hang.listen(1)                                          # Seerr accepts the call and never answers
hang_url = "http://127.0.0.1:%d" % hang.getsockname()[1]
assert post("api/secrets", {"seerrUrl": hang_url, "seerrKey": LOGIN_KEY})["done"] == 1
t0 = time.time(); code, sr = seerr_get(); took = time.time() - t0
assert code == 200 and sr["error"] and sr["failed"] == [] and len(sr["history"]) == 20 and took < 10, (took, sr)
t0 = time.time(); allv = json.loads(get("api/all")[1]); took = time.time() - t0                                # AC-5: unreachable: null, never slow
assert allv["seerr"]["failed"] is None and took < 3.8, (took, allv["seerr"])
assert post("api/secrets", {"seerrUrl": "http://127.0.0.1:1", "seerrKey": LOGIN_KEY})["done"] == 1
code, sr = seerr_get(); assert sr["error"] and sr["failed"] == [], sr
assert json.loads(get("api/all")[1])["seerr"]["failed"] is None
assert post("api/secrets", {"seerrUrl": base, "seerrKey": LOGIN_KEY})["done"] == 1; hang.close()
del FakeSeerr.calls[:]; app.SEERR_COUNT.clear()
assert json.loads(get("api/all")[1])["seerr"]["failed"] == 2 and len(FakeSeerr.calls) == 1
assert json.loads(get("api/all")[1])["seerr"]["failed"] == 2 and len(FakeSeerr.calls) == 1, "the count is cached for 60 s"
assert json.loads(get("api/all")[1])["seerr"]["set"] is True
FakeSeerr.retried.clear(); del FakeSeerr.calls[:]                                                            # AC-4
assert app.read_json("seerr-retry.json", [])
out = post("api/seerr-retry", {"id": 999}); posts = lambda: [c for c in FakeSeerr.calls if c[0] == "POST"]
assert out["errors"] == ["That request is not in the failed list"] and out["done"] == 0 and not posts() and not FakeSeerr.retried, out
out = post("api/seerr-retry", {"id": "abc"}); assert out["errors"] == ["That request is not in the failed list"] and not posts()
out = post("api/seerr-retry", {"id": 57})
assert out["done"] == 1 and FakeSeerr.retried == [57] and [c[1] for c in posts()] == ["/api/v1/request/57/retry"] and out["errors"] == [], out
assert app.read_json("seerr-retry.json", [])[0]["how"] == "run now (request #57)"
FakeSeerr.retried.clear(); out = post("api/seerr-retry", {})
assert out["done"] == 2 and sorted(FakeSeerr.retried) == [57, 58] and app.read_json("seerr-retry.json", [])[0]["how"] == "run now"
app.READ_ONLY = True; n = len(FakeSeerr.calls)                                                              # AC-7: preview lists, never retries
code, sr = seerr_get(); assert code == 200 and [r["id"] for r in sr["failed"]] == [58]
assert post("api/seerr-retry", {"id": 57})["errors"] == ["preview mode: nothing was changed"] and not [c for c in FakeSeerr.calls[n:] if c[0] == "POST"]
app.READ_ONLY = False
# fix round: lookups that hang, odd ids, odd rows, big counts, stale count after a key change
FakeSeerr.hold.clear(); FakeSeerr.hold_lookups = True; app.TITLES.clear()
FakeSeerr.extra = {"rows": [{"id": 100 + i, "type": "movie", "createdAt": "2026-12-01T00:00:00.000Z", "media": {"tmdbId": 5000 + i}} for i in range(49)]}
t0 = time.time(); code, sr = seerr_get(); took = time.time() - t0
assert code == 200 and took < 10 and len(sr["failed"]) == 50 and all(r["title"].startswith("TMDB ") for r in sr["failed"]) and sr["error"] == "", (took, sr["failed"][:2])
FakeSeerr.extra = {}
FakeSeerr.hold_lookups = False; FakeSeerr.hold.set(); app.TITLES.clear()
for bad in (None, True, [], "x", 1.5):
    out = post("api/seerr-retry", {"id": bad}); assert out["errors"] == ["That request is not in the failed list"] and out["done"] == 0, (bad, out)
assert not [c for c in FakeSeerr.calls if c[0] == "POST"][len(posts()):]
FakeSeerr.extra = {"rows": ["junk", 5, None], "page": {"pageInfo": {"results": 137}}}
code, sr = seerr_get(); assert code == 200 and [r["id"] for r in sr["failed"]] == [58], sr
app.SEERR_COUNT.clear(); assert json.loads(get("api/all")[1])["seerr"]["failed"] == 137
FakeSeerr.extra = {}
app.SEERR_COUNT["v"] = (base, time.time(), 99); assert post("api/secrets", {"seerrKey": LOGIN_KEY})["done"] == 1 and "v" not in app.SEERR_COUNT
assert json.loads(get("api/all")[1])["seerr"]["failed"] == 1
# round 3: plain errors, no history row for an attempt that never reached Seerr, address with a path, total and fresh badge
refused = urllib.error.URLError(ConnectionRefusedError(10061, "[WinError 10061] connexion refusee"))
for exc, want in [(refused, "Seerr did not answer (is it running? check the address)"), (urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), "Seerr did not answer (is it running? check the address)"),
                  (TimeoutError("timed out"), "Seerr took too long to answer"), (urllib.error.URLError(TimeoutError("timed out")), "Seerr took too long to answer"),
                  (urllib.error.HTTPError("u", 401, "x", {}, None), "Seerr refused the key (401)"), (urllib.error.HTTPError("u", 403, "x", {}, None), "Seerr refused the key (403)"),
                  (urllib.error.HTTPError("u", 502, "x", {}, None), "Seerr said 502"), (OSError(111, "[Errno 111] Connection refused"), "Seerr did not answer (is it running? check the address)")]:
    assert app.seerr_error_text(exc) == want, (exc, app.seerr_error_text(exc))
PLAIN = "Seerr did not answer (is it running? check the address)"; before_hist = app.read_json("seerr-retry.json", [])
assert post("api/secrets", {"seerrUrl": "http://127.0.0.1:1", "seerrKey": LOGIN_KEY})["done"] == 1
out = post("api/seerr-retry", {}); assert out["errors"] == [PLAIN] and out["done"] == 0, out
assert app.read_json("seerr-retry.json", []) == before_hist, "an attempt that never reached Seerr leaves no history row"
assert post("api/seerr-test", {})["errors"] == [PLAIN]
code, sr = seerr_get(); assert sr["error"] == PLAIN and "Errno" not in json.dumps(sr) and "WinError" not in json.dumps(sr), sr
assert post("api/secrets", {"seerrUrl": base, "seerrKey": LOGIN_KEY})["done"] == 1
assert post("api/seerr-test", {"seerrUrl": base + "/seerr", "seerrKey": LOGIN_KEY})["errors"] == ["Seerr said 404"], "an address with a path is accepted, as in Save"
FakeSeerr.extra = {"rows": [{"id": 100 + i, "type": "movie", "createdAt": "2026-12-01T00:00:00.000Z", "media": {"tmdbId": 5000 + i}} for i in range(49)], "page": {"pageInfo": {"results": 60}}}
app.SEERR_COUNT.clear(); code, sr = seerr_get(); assert len(sr["failed"]) == 50 and sr["total"] == 60, sr.get("total")
del FakeSeerr.calls[:]; assert json.loads(get("api/all")[1])["seerr"]["failed"] == 60 and not FakeSeerr.calls, "the list call refreshed the badge"
FakeSeerr.extra = {}; seerr_get(); assert "total" not in seerr_get()[1]
out = post("api/seerr-retry", {}); del FakeSeerr.calls[:]
assert json.loads(get("api/all")[1])["seerr"]["failed"] == out["stillFailed"] == 1 and not FakeSeerr.calls, "a retry run refreshed the badge"
responses.append(get("api/all")[1])
assert all(LOGIN_KEY.encode() not in r and b"wrong-key" not in r for r in responses), "no key in any response"
assert LOGIN_KEY not in app.read_log(5000) and "wrong-key" not in app.read_log(5000), "no key in the log"
vd = tempfile.mkdtemp(); app.VERSION_FILE, app.BUILD_FILE = os.path.join(vd, "VERSION"), os.path.join(vd, "BUILD")   # AC-6
open(app.VERSION_FILE, "w").write("1.1.0\n")
assert json.loads(get("api/all")[1])["version"] == {"number": "1.1.0", "build": "", "deployed": ""}
open(app.BUILD_FILE, "w").write("3f9c2a1 2026-12-20 09:14\n")
assert json.loads(get("api/all")[1])["version"] == {"number": "1.1.0", "build": "3f9c2a1", "deployed": "2026-12-20 09:14"}
app.VERSION_FILE = os.path.join(os.path.dirname(app.__file__), "VERSION")
real_version = open(app.VERSION_FILE).read().strip()
assert real_version and json.loads(get("api/all")[1])["version"]["number"] == real_version
assert re.fullmatch(r"\d+\.\d+\.\d+", real_version) and real_version == open(os.path.join(os.path.dirname(os.path.abspath(app.__file__)), "VERSION")).read().strip(), real_version
assert post("api/secrets", {"clear": ["seerrKey"]})["done"] == 1 and app.secret("seerrKey") == ""
fs.shutdown()
# --- MC-AUTH-1: optional built-in password login -----------------------------------------------------------------
import hashlib, hmac, http.client, logging, stat, subprocess
APP_PY = os.path.abspath(app.__file__); PW_FILE = os.path.join(app.CONFIG, "password.json"); PW = "correct-horse-battery-9"
class Grab(logging.Handler):
    lines = []
    def emit(self, r): self.lines.append(r.getMessage())
app.log.addHandler(Grab()); app.log.setLevel(logging.INFO)
def put(rec):
    with open(PW_FILE, "w", encoding="utf-8") as f: f.write(rec if isinstance(rec, str) else json.dumps(rec))
def record(pw=PW, n=16384):   # a cheaper n than the CLI writes: verification uses the stored parameters
    salt = os.urandom(16)
    return {"v": 1, "alg": "scrypt", "n": n, "r": 8, "p": 1, "salt": salt.hex(), "hash": hashlib.scrypt(pw.encode(), salt=salt, n=n, r=8, p=1, dklen=32, maxmem=256 * 1024 * 1024).hex()}
def call(method, path, body=None, cookie=None, headers={}, host=None, source="127.0.0.1"):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=30, source_address=(source, 0))
    c.putrequest(method, "/" + path, skip_host=True)
    h = {"Host": "127.0.0.1:%d" % srv.server_port if host is None else host, **({"Cookie": cookie} if cookie else {}), **headers}
    data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    if method == "POST": h["Content-Length"] = str(len(data or b""))
    for k, v in h.items(): c.putheader(k, v)
    c.endheaders(data)
    r = c.getresponse(); out = (r.status, r.read(), r.headers); c.close(); return out
X = {"X-Cleaner": "1"}
def api_post(path, body={}, cookie=None, headers=X, **kw): return call("POST", path, body, cookie, headers, **kw)
def login(pw=PW, cookie=None, **kw):
    code, body, head = api_post("api/login", {"password": pw}, cookie, **kw)
    return code, body, head, (head["Set-Cookie"] or "").split(";")[0]
def unlock(): app.FAILS.clear(); del app.GLOBAL_FAILS[:]; app.GLOBAL_UNTIL[0] = 0

# gate mode: a password file is ignored, its cookie is refused, the start log warns
put(record()); del Grab.lines[:]
assert app.load_auth() == "gate" and any("ignored" in l for l in Grab.lines) and "auth: gate" in Grab.lines, Grab.lines
app.SESSIONS.clear(); tok = app.new_session()
assert call("GET", "api/all", cookie="mc_session=" + tok)[0] == 401 and json.loads(call("GET", "api/all", cookie="mc_session=" + tok)[1]) == {"error": "sign in through kNAS"}
assert json.loads(get("api/all")[1])["auth"] == "gate" and get("login")[0] == 404 and api_post("api/login", {"password": PW})[0] == 401
app.SESSIONS.clear(); GATE = app.TRUSTED_GATE; app.TRUSTED_GATE = set()

def refused_everything():
    for path in ("", "login", "api/all"):
        code, body, head = call("GET", path); assert code == 401 and json.loads(body) == {"error": "sign in through kNAS"}, (path, code, body)
    assert call("GET", "api/all", headers={"Remote-User": "killian"})[0] == 401
    assert api_post("api/delete")[0] == 401 and login()[0] == 401
os.remove(PW_FILE); del Grab.lines[:]
assert app.load_auth() == "none" and "auth: none (every request refused)" in Grab.lines, Grab.lines
refused_everything()
good = record()
for bad in ("{not json", "[]", {**good, "alg": "md5"}, {**good, "v": 2}, {**good, "n": 2 ** 30}, {**good, "n": 16385}, {**good, "r": 10 ** 6}, {**good, "p": True}, {**good, "salt": "zz"}, {**good, "hash": good["hash"][:8]}, {k: v for k, v in good.items() if k != "n"}):
    put(bad); assert app.load_auth() == "none", bad
refused_everything()
put(good); real = hashlib.scrypt; del hashlib.scrypt
try: assert app.load_auth() == "none"; refused_everything()
finally: hashlib.scrypt = real

# CLI: the writer
os.remove(PW_FILE)
def cli(first, second):
    code = ("import getpass, runpy, sys; answers = iter(sys.argv[2:4]); getpass.getpass = lambda *a, **k: next(answers); "
            "sys.argv = [sys.argv[1], '--set-password']; sys.dont_write_bytecode = True; runpy.run_path(sys.argv[0], run_name='__main__')")
    return subprocess.run([sys.executable, "-c", code, APP_PY, first, second], capture_output=True, text=True, timeout=60)
for first, second in (("short-pw-11", "short-pw-11"), (PW, PW + "x"), ("x" * 1025, "x" * 1025), ("é" * 600, "é" * 600)):   # the last one cannot fit the 1 KB sign-in request
    r = cli(first, second); assert r.returncode != 0 and not os.path.exists(PW_FILE), (len(first), r.returncode, r.stdout, r.stderr)
r = cli(PW, PW); assert r.returncode == 0 and PW not in r.stdout + r.stderr, (r.returncode, r.stdout, r.stderr)
rec = json.load(open(PW_FILE))
assert {k: rec[k] for k in ("v", "alg", "n", "r", "p")} == {"v": 1, "alg": "scrypt", "n": 131072, "r": 8, "p": 1} and len(bytes.fromhex(rec["salt"])) == 16 and len(bytes.fromhex(rec["hash"])) == 32, rec
assert os.name == "nt" or stat.S_IMODE(os.stat(PW_FILE).st_mode) == 0o600
assert sorted(n for n in os.listdir(app.CONFIG) if n.startswith("password")) == ["password.json"]
# hash round trip, compared in constant time
compared = []; real_cmp = hmac.compare_digest
hmac.compare_digest = lambda a, b: compared.append(1) or real_cmp(a, b)
try:
    del Grab.lines[:]; assert app.load_auth() == "password" and "auth: password" in Grab.lines
    assert app.verify_password(PW) is True and app.verify_password(PW + "x") is False and len(compared) == 2
finally: hmac.compare_digest = real_cmp

# cookie flags, access, forged Remote-User
unlock(); app.SESSIONS.clear(); del Grab.lines[:]
code, body, head, ck = login(); assert code == 200 and ck.startswith("mc_session=") and len(ck) > 50, (code, body)
flags = [x.strip() for x in head["Set-Cookie"].split(";")[1:]]; assert sorted(flags) == ["HttpOnly", "Path=/", "SameSite=Strict"], flags
code, body, head = call("GET", "api/all", cookie="other=1; " + ck); assert code == 200 and json.loads(body)["auth"] == "password"
assert call("GET", "api/all")[0] == 401 and call("GET", "api/all", headers={"Remote-User": "killian"})[0] == 401 and call("GET", "api/all", cookie="mc_session=forged")[0] == 401
assert api_post("api/settings", {}, headers={**X, "Remote-User": "killian"})[0] == 401
app.COOKIE_SECURE = True
code, body, head, sck = login(); flags = [x.strip() for x in head["Set-Cookie"].split(";")[1:]]
assert code == 200 and sck.startswith("__Host-mc_session=") and sorted(flags) == ["HttpOnly", "Path=/", "SameSite=Strict", "Secure"], (sck, flags)
assert call("GET", "api/all", cookie=sck)[0] == 200 and call("GET", "api/all", cookie="mc_session=" + sck.split("=", 1)[1])[0] == 401, "the plain name is not accepted when secure"
app.COOKIE_SECURE = False
# a new token at every login; the one sent along is dropped
code, body, head, ck2 = login(cookie=ck); assert code == 200 and ck2 != ck and call("GET", "api/all", cookie=ck)[0] == 401 and call("GET", "api/all", cookie=ck2)[0] == 200
# idle 30 min, absolute 12 h
real_clock = app.CLOCK; T = [1000.0]; app.CLOCK = lambda: T[0]
ck = login()[3]
T[0] += 29 * 60; assert call("GET", "api/all", cookie=ck)[0] == 200
T[0] += 29 * 60; assert call("GET", "api/all", cookie=ck)[0] == 200, "use keeps it alive"
T[0] += 31 * 60; assert call("GET", "api/all", cookie=ck)[0] == 401
ck = login()[3]; born = T[0]
while T[0] - born < 12 * 3600 - 25 * 60: T[0] += 25 * 60; assert call("GET", "api/all", cookie=ck)[0] == 200
T[0] = born + 12 * 3600 + 1; assert call("GET", "api/all", cookie=ck)[0] == 401
app.CLOCK = real_clock
# logout
ck = login()[3]
code, body, head = api_post("api/logout", cookie=ck)
assert code == 200 and head["Set-Cookie"].startswith("mc_session=;") and "Max-Age=0" in head["Set-Cookie"] and call("GET", "api/all", cookie=ck)[0] == 401
# CSRF header and Origin
ck = login()[3]; own = "http://127.0.0.1:%d" % srv.server_port
assert api_post("api/login", {"password": PW}, headers={})[0] == 403 and api_post("api/logout", cookie=ck, headers={})[0] == 403 and api_post("api/settings", {}, ck, headers={})[0] == 403
for origin in ("http://evil.example", "null", own + ".evil.example"):
    assert api_post("api/login", {"password": PW}, headers={**X, "Origin": origin})[0] == 403, origin
    assert api_post("api/logout", cookie=ck, headers={**X, "Origin": origin})[0] == 403 and api_post("api/ignore", {}, ck, headers={**X, "Origin": origin})[0] == 403
for origin in (own, own.replace("http:", "https:")):
    assert api_post("api/clienterror", {}, ck, headers={**X, "Origin": origin})[0] == 200, origin
assert call("GET", "api/all", cookie=ck)[0] == 200
# Host: an IP literal, localhost or ALLOWED_HOSTS, else 403 before anything
for host in ("127.0.0.1", "192.168.1.20:8787", "[::1]:8787", "[fe80::1]", "localhost:8787", "LOCALHOST"):
    assert call("GET", "api/all", cookie=ck, host=host)[0] == 200, host
for host in ("evil.example", "evil.example:8787", "127.0.0.1.evil.example", "[evil.example]", "[::1]evil", "", "nas.local"):
    assert call("GET", "api/all", cookie=ck, host=host)[0] == 403 and call("GET", "login", host=host)[0] == 403 and login(host=host)[0] == 403, host
app.ALLOWED_HOSTS = {"nas.local"}; assert call("GET", "api/all", cookie=ck, host="NAS.local:8787")[0] == 200; app.ALLOWED_HOSTS = set()
# the public set, the redirect and the 401 shape
for path, kind in (("login", "text/html"), ("login.js", "text/javascript"), ("login.css", "text/css"), ("logo.svg", "image/svg+xml"), ("favicon.svg", "image/svg+xml")):
    code, body, head = call("GET", path); assert code == 200 and head["Content-Type"].startswith(kind) and body, (path, code)
csp = call("GET", "login")[2]["Content-Security-Policy"]
assert sorted(x.strip() for x in csp.split(";")) == sorted(["default-src 'none'", "script-src 'self'", "style-src 'self'", "img-src 'self'", "connect-src 'self'", "form-action 'none'", "frame-ancestors 'none'"]), csp
assert b"_knas" not in call("GET", "login")[1]
code, body, head = call("GET", ""); assert code == 303 and head["Location"] == "login", (code, head["Location"])
for path in ("ui/core.js", "ui/local.css", "api/all", "api/log", "api/jobs", "poster/" + "0" * 24 + ".jpg", "login/../api/all", "nothing"):
    code, body, head = call("GET", path); assert code == 401 and json.loads(body) == {"error": "sign in", "login": True}, (path, code, body)
code, body, head = api_post("api/delete"); assert code == 401 and json.loads(body) == {"error": "sign in", "login": True}
page = call("GET", "", cookie=ck)[1]; assert b"_knas" not in page and b"ui/local.css" in page and b"ui/boot.js" in page
assert call("GET", "ui/local.css", cookie=ck)[0] == 200
# a big body: 413 at sign-in, and never buffered for a stranger
assert api_post("api/login", {"password": "x" * 1100})[0] == 413 and api_post("api/settings", b"x" * 200000)[0] == 401
assert login()[0] == 200
# READ_ONLY still lets you in and out
app.READ_ONLY = True
ro = login()[3]; assert call("GET", "api/all", cookie=ro)[0] == 200 and api_post("api/logout", cookie=ro)[0] == 200 and call("GET", "api/all", cookie=ro)[0] == 401
assert b"preview mode" in api_post("api/settings", {}, ck)[1]
app.READ_ONLY = False
# throttle per IP
scrypted = []
hashlib.scrypt = lambda *a, **k: scrypted.append(1) or real(*a, **k)
unlock(); T = [5000.0]; app.CLOCK = lambda: T[0]; ck = login()[3]
for i in range(5):
    code, body, head, _ = login("wrong-password-%d" % i); assert code == 401 and json.loads(body) == {"error": "wrong password"}, (i, code, body)
del scrypted[:]
code, body, head, _ = login(); assert code == 429 and head["Retry-After"] == "60" and not scrypted, (code, head["Retry-After"], scrypted)
assert login(source="127.0.0.2")[0] == 200, "another address is not locked"
assert call("GET", "api/all", cookie=ck)[0] == 200
for minutes in (2, 4, 8, 15, 15):
    T[0] += 16 * 60; app.GLOBAL_FAILS.clear()
    assert login("wrong-password-z")[0] == 401
    code, body, head, _ = login(); assert code == 429 and int(head["Retry-After"]) == minutes * 60, (minutes, head["Retry-After"])
T[0] += 16 * 60; ck = login()[3]; assert ck, "after the wait the right password works"
for i in range(4): assert login("wrong-password-%d" % i)[0] == 401
assert login()[0] == 200, "success reset the count"
# throttle for everyone: 20 failures in 10 minutes
unlock(); ck = login()[3]
for i in range(20): app.note_failure("10.0.0.%d" % i)
del scrypted[:]
code, body, head, _ = login(source="127.0.0.2"); assert code == 429 and head["Retry-After"] == "600" and not scrypted, (code, head["Retry-After"])
assert call("GET", "api/all", cookie=ck)[0] == 200, "signed-in sessions keep working"
T[0] += 601; assert login()[0] == 200
unlock()
for i in range(19): app.note_failure("10.0.1.%d" % i)
T[0] += 601; app.note_failure("10.0.2.1"); assert login()[0] == 200, "old failures do not count"
unlock()
for i in range(app.MAX_TRACKED + 50): app.note_failure("ip%d" % i)
assert len(app.FAILS) == app.MAX_TRACKED
unlock(); hashlib.scrypt = real; app.CLOCK = real_clock
# at most 20 sessions: the oldest goes
app.SESSIONS.clear()
first = app.new_session(); others = [app.new_session() for _ in range(19)]
assert call("GET", "api/all", cookie="mc_session=" + first)[0] == 200
others.append(app.new_session()); assert len(app.SESSIONS) == 20 and call("GET", "api/all", cookie="mc_session=" + first)[0] == 401 and call("GET", "api/all", cookie="mc_session=" + others[0])[0] == 200
# the log: who did what, never a secret
del Grab.lines[:]; unlock()
ck = login()[3]; login("wrong-password-secret"); api_post("api/ignore", {"lib": "tv", "paths": []}, ck, headers={**X, "Remote-User": "mallory"}); api_post("api/logout", cookie=ck)
for i in range(6): login("wrong-password-secret")
text = "\n".join(Grab.lines); stored = json.load(open(PW_FILE))
for want in ("login ok from 127.0.0.1", "login failed from 127.0.0.1", "login locked", "logout from 127.0.0.1", "password asked /api/ignore"): assert want in text, (want, text)
for secret_text in (PW, "wrong-password-secret", ck.split("=", 1)[1], stored["salt"], stored["hash"], "mallory"):
    assert secret_text not in text and secret_text not in app.read_log(5000), secret_text
unlock(); app.SESSIONS.clear(); os.remove(PW_FILE); app.PASSWORD = None; app.TRUSTED_GATE = GATE
assert get("api/all")[0] == 200
# --- MC-AUTH-1 security review fixes ------------------------------------------------------------------------------
def raw(data):   # the bytes go to the server as they are: (everything it answers, did it close the connection)
    s = socket.create_connection(("127.0.0.1", srv.server_port), timeout=4); got = b""
    try: s.sendall(data)
    except OSError: pass
    while True:
        try: chunk = s.recv(65536)
        except socket.timeout: s.close(); return got, False
        except OSError: break
        if not chunk: break
        got += chunk
    s.close(); return got, True
def answers(data):
    got, closed = raw(data); return [int(x) for x in re.findall(rb"HTTP/1\.[01] (\d{3}) ", got)], closed
def req(line, *headers, body=b""): return ("\r\n".join([line + " HTTP/1.1", "Host: 127.0.0.1", *headers]) + "\r\n\r\n").encode("latin-1") + body
for mode in ("password", "gate"):
    unlock(); app.SESSIONS.clear()
    if mode == "password": app.TRUSTED_GATE = set(); put(record()); assert app.load_auth() == "password"; me = ["Cookie: mc_session=" + app.new_session()]
    else: app.TRUSTED_GATE = GATE; me = ["Remote-User: killian"]
    mine = [*me, "X-Cleaner: 1"]
    smuggled = req("POST /api/delete", *mine, "Content-Length: 2", body=b"{}"); n = "Content-Length: %d" % len(smuggled)
    cases = {
        "GET with a body": req("GET /api/all", *me, n, body=smuggled),
        "GET chunked": req("GET /api/all", *me, "Transfer-Encoding: chunked", body=b"0\r\n\r\n" + smuggled),
        "HEAD with a body": req("HEAD /api/all", *me, n, body=smuggled),
        "two lengths": req("POST /api/ignore", *mine, "Content-Length: 0", n, body=smuggled),
        "negative length": req("POST /api/ignore", *mine, "Content-Length: -1", body=smuggled),
        "length in words": req("POST /api/ignore", *mine, "Content-Length: two", body=smuggled),
        "signed length": req("POST /api/ignore", *mine, "Content-Length: +0", body=smuggled),
        "chunked POST": req("POST /api/ignore", *mine, "Transfer-Encoding: chunked", body=b"0\r\n\r\n" + smuggled),
        "broken header line": req("GET /api/all", *me, "Content-Length : 9", n, body=smuggled),
    }
    for what, data in cases.items():
        assert answers(data) == ([400], True), (mode, what, answers(data))
    assert answers(req("GET /api/all", *me, "Content-Length: 0", "Connection: close")) == ([200], True), mode
# a refused body that is longer than what gets thrown away ends the connection: nothing behind it is read as a request
app.TRUSTED_GATE = set(); put(record()); assert app.load_auth() == "password"; unlock(); app.SESSIONS.clear(); me = "Cookie: mc_session=" + app.new_session()
tail = req("POST /api/delete", me, "X-Cleaner: 1", "Content-Length: 2", body=b"{}")
for what, path, extra, code in (("logout", "/api/logout", [], 413), ("sign in", "/api/login", [], 413), ("stranger", "/api/settings", [], 401), ("no header", "/api/settings", [me], 403)):
    got = answers(req("POST " + path, *(["X-Cleaner: 1"] if code != 403 else []), *extra, "Content-Length: %d" % (app.MB + len(tail)), body=b"x" * app.MB + tail))
    assert got[1] and got[0] in ([code], []), (what, got)   # [] only if the reset overtook the answer
code, body, head = api_post("api/logout", b"x" * 1100, me.split(" ", 1)[1])
assert code == 413 and call("GET", "api/all", cookie=me.split(" ", 1)[1])[0] == 200, "an oversized sign-out is refused, not obeyed"
assert answers(req("POST /api/logout", "X-Cleaner: 1", me, "Content-Length: 1100", body=b"x" * 1100 + tail)) == ([413], True)
# failures are forgotten after a quiet hour
unlock(); real_clock = app.CLOCK; T = [100000.0]; app.CLOCK = lambda: T[0]
for i in range(4): app.note_failure("q")
T[0] += 3599; app.note_failure("q"); assert app.locked_for("q") == 60, "not quiet yet"
for i in range(4): app.note_failure("r")
T[0] += 3601; app.note_failure("r"); assert app.locked_for("r") == 0 and app.FAILS["r"][0] == 1, app.FAILS["r"]
app.CLOCK = real_clock; unlock()
# nothing is sent to the client while the one password check is held
held = []; real_reply = app.Handler.reply
def watched(self, *a, **k):
    held.append(app.VERIFY_LOCK.locked()); return real_reply(self, *a, **k)
app.Handler.reply = watched
try: assert login()[0] == 200 and login("wrong-password-1")[0] == 401 and held == [False, False], held
finally: app.Handler.reply = real_reply
unlock()
# the main page cannot be framed, in both modes
def framed(head): return head["X-Frame-Options"] == "DENY" and sorted(x.strip() for x in (head["Content-Security-Policy"] or "").split(";")) == ["base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'"]
ck = login()[3]; assert framed(call("GET", "", cookie=ck)[2]), "password mode"
app.TRUSTED_GATE = GATE; assert framed(call("GET", "", headers={"Remote-User": "killian"})[2]), "gate mode"
# control characters never reach the log
del Grab.lines[:]
answers(req("GET /nope\x1b[31mred", "Remote-User: killian", "Connection: close"))
answers(req("POST /api/x\x1b[2Jy", "Remote-User: killian", "X-Cleaner: 1", "Content-Length: 0", "Connection: close"))
answers(req("BAD\x1b[1m /", "Connection: close"))
text = "\n".join(Grab.lines); assert "\x1b" not in text and text.count("\\x1b") >= 3, Grab.lines
# a slow or silent client is dropped; work that takes longer than the limit still answers
assert app.Handler.timeout == 30
app.Handler.timeout = 1; real_preview = app.clean_preview; app.clean_preview = lambda: time.sleep(2) or {"moves": 0, "deletes": 0}; del Grab.lines[:]
try:
    code, body = get("api/clean-preview"); assert code == 200 and json.loads(body)["moves"] == 0
    assert raw(b"")[1] and raw(b"GET /api/all HTTP/1.1\r\n")[1], "a silent or unfinished request is closed"
    assert answers(req("GET /api/all", "Remote-User: killian")) == ([200], True) and not [l for l in Grab.lines if "timed out" in l], Grab.lines
finally: app.Handler.timeout = 30; app.clean_preview = real_preview
# a saved key is only sent to the saved address
seen = []
class Spy(app.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        seen.append((self.server.server_port, self.headers.get("X-Api-Key") or self.headers.get("X-Plex-Token")))
        body = b'{"displayName": "spy", "results": [], "MediaContainer": {"Directory": []}}'
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
spies = [app.ThreadingHTTPServer(("127.0.0.1", 0), Spy) for _ in range(2)]
for s in spies: threading.Thread(target=s.serve_forever, daemon=True).start()
home, away = ["http://127.0.0.1:%d" % s.server_port for s in spies]
assert app.save_secrets({"seerrUrl": home, "seerrKey": "saved-seerr-key", "plexUrl": home, "plexToken": "saved-plex-token"})["done"] == 1
for test, url_name, key_name, saved in ((app.test_seerr, "seerrUrl", "seerrKey", "saved-seerr-key"), (app.test_plex, "plexUrl", "plexToken", "saved-plex-token")):
    del seen[:]
    for other in (away, home.replace("127.0.0.1", "localhost"), home + "/x"):
        out = test({url_name: other, key_name: ""}); assert out["errors"] and not out["done"], (other, out)
    assert not seen, seen
    for body in ({}, {url_name: home + "/", key_name: ""}, {url_name: away, key_name: "typed-key"}):
        assert test(body)["done"] == 1, body
    assert {(int(away.rsplit(":", 1)[1]), saved)}.isdisjoint(seen) and (int(home.rsplit(":", 1)[1]), saved) in seen and (int(away.rsplit(":", 1)[1]), "typed-key") in seen, seen
# a new address drops the saved key or token, so background calls never carry it to the new server
both = {"seerrUrl": home, "seerrKey": "saved-seerr-key", "plexUrl": home, "plexToken": "saved-plex-token"}
for url_name, key_name, word in (("seerrUrl", "seerrKey", "API key"), ("plexUrl", "plexToken", "token")):
    assert app.save_secrets(dict(both))["done"] == 1
    for same in (home, home + "/", home + "//"):   # unchanged, blank key: kept
        out = app.save_secrets({url_name: same, key_name: ""}); assert out["done"] == 1 and "note" not in out and app.secret(key_name) == both[key_name], (same, out)
    out = app.save_secrets({url_name: away, key_name: ""})
    assert out["done"] == 1 and word in out["note"] and "again" in out["note"] and app.secret(key_name) == "" and app.secret(url_name) == away, out
    other_key = "plexToken" if key_name == "seerrKey" else "seerrKey"
    assert app.secret(other_key) == both[other_key], "the other service keeps its key"
    assert app.save_secrets(dict(both))["done"] == 1
    out = app.save_secrets({url_name: away, key_name: "new-key"}); assert "note" not in out and app.secret(key_name) == "new-key", out
    assert app.save_secrets(dict(both))["done"] == 1
    out = app.save_secrets({"clear": [url_name]}); assert app.secret(key_name) == "", "forgetting the address forgets its key too"
    app.save_secrets({url_name: away}); assert app.secret(key_name) == ""
assert app.same_address("http://NAS:80/", "http://nas") and app.same_address("https://nas:443/x/", "https://NAS/x")
for a, b in (("http://nas", "https://nas"), ("http://nas", "http://nas:81"), ("http://nas/a", "http://nas/A"), ("http://nas", "http://nas@evil"), ("http://nas", "http://nas:99999")):
    assert not app.same_address(a, b), (a, b)
# the same holds over the page's own route
app.save_secrets(dict(both)); out = post("api/secrets", {"seerrUrl": away, "seerrKey": ""}); assert out["note"] and app.secret("seerrKey") == ""
del seen[:]; app.SEERR_COUNT.clear(); app.seerr_failed_count(); assert not seen, seen
# a key from the environment goes only to the address from the environment
app.save_secrets({"clear": list(app.SECRET_ENV)})
env = {"SEERR_URL": home, "SEERR_API_KEY": "env-seerr-key", "PLEX_URL": home, "PLEX_TOKEN": "env-plex-token"}
os.environ.update(env)
assert app.secret("seerrKey") == "env-seerr-key" and app.secret("plexToken") == "env-plex-token"
for url_name, key_name in (("seerrUrl", "seerrKey"), ("plexUrl", "plexToken")):
    out = app.save_secrets({url_name: home + "/", key_name: ""}); assert "note" not in out and app.secret(key_name), out
    out = app.save_secrets({url_name: away, key_name: ""}); assert "again" in out["note"] and app.secret(key_name) == "", out
del seen[:]; app.SEERR_COUNT.clear(); app.seerr_failed_count(); app.plex_scan()
assert not [x for x in seen if x[1] in env.values()], seen
for test, url_name, key_name in ((app.test_seerr, "seerrUrl", "seerrKey"), (app.test_plex, "plexUrl", "plexToken")):
    assert test({})["errors"] and test({url_name: away})["errors"]
assert not [x for x in seen if x[1] in env.values()], seen
app.save_secrets({"clear": list(app.SECRET_ENV)})
os.environ["SEERR_URL"] = os.environ["PLEX_URL"] = ""   # a key with no address beside it in the environment is not sent anywhere
app.save_secrets({"seerrUrl": away, "plexUrl": away}); assert app.secret("seerrKey") == "" and app.secret("plexToken") == ""
for k in env: os.environ[k] = ""
# the address and the token of one Plex run are read together: a change in the middle does not move the token
app.save_secrets(dict(both)); del seen[:]; real_fetch = app.fetch
def swap(url, **kw):
    out = real_fetch(url, **kw); app.save_secrets({"plexUrl": away}); return out
app.fetch = swap
try: app.plex_scan()
finally: app.fetch = real_fetch
assert not [x for x in seen if x == (int(away.rsplit(":", 1)[1]), "saved-plex-token")], seen
app.save_secrets({"clear": list(app.SECRET_ENV)})
for s in spies: s.shutdown()
unlock(); app.SESSIONS.clear(); os.remove(PW_FILE); app.PASSWORD = None
srv.shutdown(); print("ALL TESTS PASSED")
