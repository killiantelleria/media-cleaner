"""Run: python tests/test_remove.py  (the Remove page: list, preview and delete everywhere; throwaway folder, no internet).
Sonarr, Radarr, qBittorrent, Plex and Seerr are one fake HTTP server on 127.0.0.1. Every changing call lands in WRITES,
and the fake Sonarr/Radarr really delete the title's folder, as the real ones do."""
import json, os, shutil, sys, tempfile, threading, urllib.parse
d = tempfile.mkdtemp()
os.environ.update(DATA_DIR=d, CONFIG_DIR=os.path.join(d, "cfg"), POSTERS_ONLINE="0")
for name in ("SONARR_URL", "SONARR_API_KEY", "RADARR_URL", "RADARR_API_KEY", "PLEX_URL", "PLEX_TOKEN", "QBIT_URL", "QBIT_USER", "QBIT_PASSWORD", "SEERR_URL", "SEERR_API_KEY"): os.environ.pop(name, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")); sys.dont_write_bytecode = True
import app
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

T, WRITES, F = {}, [], {}
H1, H2 = "a" * 40, "b" * 40

def put(rel, text="video"):
    path = os.path.join(app.DATA, rel.replace("/", os.sep)); os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write(text)
    return path
def there(rel): return os.path.exists(os.path.join(app.DATA, rel.replace("/", os.sep)))
def full(rel): return app.DATA.replace("\\", "/") + "/" + rel

def reset():
    for x in ("media", "torrents", "cfg"): shutil.rmtree(os.path.join(app.DATA, x), ignore_errors=True)
    T.clear(); del WRITES[:]
    show, film = "media/tv/Outmatched (2020)", "media/movies/Proxies (2026)"
    put(show + "/Season 01/e1.mkv"); put(film + "/Proxies.mkv")
    put("torrents/tv/Pack/e1.mkv"); put("torrents/tv/Old/e2.mkv"); put("torrents/movies/Proxies/p.mkv")
    F.clear()
    F.update(broken=set(), recycle="/data/_recycle", plex_extra=None,
             series=[{"id": 1, "title": "Outmatched", "year": 2020, "tvdbId": 11, "tmdbId": 111, "path": full(show), "added": "2026-12-30T10:00:00Z",
                      "statistics": {"sizeOnDisk": 500, "episodeFileCount": 1, "seasonCount": 1}},
                     {"id": 2, "title": "Old Show", "year": 1999, "tvdbId": 22, "tmdbId": 222, "path": full("media/tv/Old Show (1999)"), "added": "2026-01-01T10:00:00Z",
                      "statistics": {"sizeOnDisk": 0, "episodeFileCount": 0, "seasonCount": 2}}],
             movie=[{"id": 7, "title": "Proxies", "year": 2026, "tmdbId": 777, "path": full(film), "added": "2026-12-31T10:00:00Z", "sizeOnDisk": 300, "hasFile": True}],
             history={("sonarr", 1): [{"seriesId": 1, "downloadId": H1.upper(), "data": {"droppedPath": full("torrents/tv/Pack/e1.mkv")}},
                                      {"seriesId": 1, "data": {"droppedPath": full("torrents/tv/Old/e2.mkv")}}],
                      ("radarr", 7): [{"movieId": 7, "downloadId": H2, "data": {"droppedPath": full("torrents/movies/Proxies/p.mkv")}}]})
    torrent(H1, "Pack", "torrents/tv/Pack"); torrent(H2, "Proxies", "torrents/movies/Proxies")

def torrent(h, name, rel, save=None): T[h] = {"hash": h, "name": name, "content_path": full(rel), "save_path": full(save or rel.rpartition("/")[0]), "size": 100, "total_size": 100}
def files_of(t):
    base = F.get("files", {}).get(t["hash"])
    if base is not None: return [{"name": n} for n in base]
    top, out = t["content_path"], []
    for folder, _, names in os.walk(top):
        out += [{"name": os.path.relpath(os.path.join(folder, n), t["save_path"]).replace(os.sep, "/")} for n in names]
    return out

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, code=200, headers=()):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        for k, v in headers: self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self): self.serve()
    def do_POST(self): self.serve()
    def do_DELETE(self): self.serve()
    def serve(self):
        url = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(url.query)); p = url.path
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if p.startswith("/api/v2/"): return self.qbit(p[8:], q, dict(urllib.parse.parse_qsl(body.decode())))
        if p.startswith("/library/"): return self.plex(p)
        if p.startswith("/api/v1/"): return self.seerr(p[8:])
        name = {"sonarr-key": "sonarr", "radarr-key": "radarr"}.get(self.headers.get("X-Api-Key"))
        if not name: return self.send(b"", 401)
        what, key = p[8:], "series" if name == "sonarr" else "movie"
        if name in F["broken"]: return self.send(b"oops", 500)
        if what == "config/mediamanagement": return self.send({"recycleBin": F["recycle"], "recycleBinCleanupDays": 7})
        if what == key: return self.send(F[key])
        if self.command == "GET" and what.startswith(key + "/"):
            hit = [x for x in F[key] if x["id"] == int(what.split("/")[1])]
            return self.send(hit[0]) if hit else self.send(b"", 404)
        if what == "history/" + key: return self.send(F["history"].get((name, int(q[key + "Id"])), []))
        if what == "queue": return self.send({"page": 1, "totalRecords": 0, "records": []})
        if what == "history":   # by download
            h = q.get("downloadId", "").lower()
            rows = [r for (n, _), rs in F["history"].items() for r in rs if n == name and str(r.get("downloadId", "")).lower() == h]
            return self.send({"page": 1, "totalRecords": len(rows), "records": [dict(r, id=i) for i, r in enumerate(rows)]})
        if self.command == "DELETE" and what.startswith(key + "/"):
            WRITES.append((name, "delete", int(what.split("/")[1]), q))
            if name + "-delete" in F["broken"]: return self.send(b"oops", 500)
            for x in [x for x in F[key] if x["id"] == int(what.split("/")[1])]:
                if name + "-keepsfiles" not in F["broken"]: shutil.rmtree(x["path"], ignore_errors=True)
                F[key].remove(x)
            return self.send(b"oops", 500) if name + "-late-error" in F["broken"] else self.send(b"")
        self.send(b"", 404)
    def qbit(self, what, q, form):
        if what == "auth/login": return self.send(b"Ok.", headers=[("Set-Cookie", "SID=abc; path=/")])
        if "qbit" in F["broken"]: return self.send(b"oops", 500)
        if what == "torrents/info": return self.send(list(T.values()))
        if what == "torrents/files": return self.send(files_of(T[q["hash"]]))
        if what == "torrents/delete":
            WRITES.append(("qbit", "delete", form))
            t = T.pop(form["hashes"], None)
            if t and form.get("deleteFiles") == "true": shutil.rmtree(t["content_path"], ignore_errors=True)
            F.get("files", {}).pop(form["hashes"], None)
            return self.send(b"")
        self.send(b"", 404)
    def plex(self, p):
        def meta(rows): return self.send({"MediaContainer": {"size": len(rows), "Metadata": rows}})
        if p == "/library/sections": return self.send({"MediaContainer": {"Directory": [{"key": "1", "type": "movie"}, {"key": "2", "type": "show"}]}})
        if self.command == "DELETE": WRITES.append(("plex", "delete", p)); return self.send(b"")
        if p.endswith("/refresh"): WRITES.append(("plex", "refresh", p.split("/")[3])); return self.send(b"")
        if p == "/library/sections/1/all": return meta([{"ratingKey": "m7", "title": "Proxies", "year": 2026, "viewCount": 0, "Guid": [{"id": "tmdb://777"}]}])
        if p == "/library/sections/2/all": return meta([{"ratingKey": "s1", "title": "Outmatched", "year": 2020, "leafCount": 10, "viewedLeafCount": 2, "Guid": [{"id": "tvdb://11"}]}])
        self.send(b"", 404)
    def seerr(self, what):
        if self.command == "DELETE": WRITES.append(("seerr", "delete", what)); return self.send(b"", 204)
        if what == "tv/111": return self.send({"mediaInfo": {"id": 612}})
        if what == "movie/777": return self.send({"mediaInfo": {"id": 613}})
        self.send({"mediaInfo": None})

srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port

def connect(**only):
    want = {"sonarrUrl": BASE, "sonarrKey": "sonarr-key", "radarrUrl": BASE, "radarrKey": "radarr-key", "qbitUrl": BASE, "qbitUser": "u", "qbitPassword": "p",
            "plexUrl": BASE, "plexToken": "t", "seerrUrl": BASE, "seerrKey": "s", **only}
    app.write_json("secrets.json", {k: v for k, v in want.items() if v})

def setup(**only): reset(); connect(**only)
app.REMOVE_WAIT = 0.2
def done(*kinds): return [w for w in WRITES if w[0] in kinds and w[1] == "delete"] if kinds else [w for w in WRITES if w[1] == "delete"]
def delete(ids): return app.remove_delete(ids, app.remove_preview(ids).get("token", ""))

def test_list_newest_first_with_watched():
    setup(); v = app.remove_view()
    assert [i["id"] for i in v["items"]] == ["movies:777", "tv:11", "tv:22"], v
    show = v["items"][1]
    assert (show["watched"], show["episodes"], show["size"], show["seasons"]) == (2, 10, 500, 1), show
    assert v["items"][2]["watched"] is None and v["errors"] == [] and not done()

def test_list_without_plex_still_lists():
    setup(plexUrl="", plexToken=""); v = app.remove_view()
    assert len(v["items"]) == 3 and v["items"][1]["watched"] is None

def test_preview_names_everything_and_changes_nothing():
    setup(); r = app.remove_preview(["tv:11"])
    p = r["plans"][0]
    assert p["files"] == 1 and p["recycleDays"] == 7 and [t["name"] for t in p["torrents"]] == ["Pack"], p
    assert [os.path.basename(c) for c in p["copies"]] == ["e2.mkv"], p   # e1 belongs to the torrent
    assert p["plex"] == {"watched": 2, "trash": True} and p["seerr"] is True and p["errors"] == []
    assert not done() and there("media/tv/Outmatched (2020)/Season 01/e1.mkv") and there("torrents/tv/Old/e2.mkv")

def test_delete_everywhere():
    setup(); r = delete(["tv:11"])
    assert r["done"] == 1 and r["errors"] == [], r
    assert [w[0] for w in done()] == ["sonarr", "qbit", "seerr"] and ("plex", "refresh", "2") in WRITES, WRITES   # Plex is never told to delete   # the library first, so nothing is grabbed again
    assert done("sonarr")[0][3]["deleteFiles"] == "true" and done("qbit")[0][2] == {"hashes": H1, "deleteFiles": "true"}
    assert done("seerr")[0][2] == "media/612"
    assert not there("media/tv/Outmatched (2020)") and not there("torrents/tv/Old") and there("torrents/movies/Proxies/p.mkv")
    assert app.remove_view()["log"][0]["name"] == "Outmatched (2020)"

def test_shared_torrent_is_left_alone():
    setup()
    F["history"][("sonarr", 2)] = [{"seriesId": 2, "downloadId": H1}]
    r = delete(["tv:11"])
    assert not done("qbit") and there("torrents/tv/Pack/e1.mkv") and any("Pack" in e for e in r["errors"]), r

def test_no_recycle_bin_is_said():
    setup(); F["recycle"] = ""
    assert app.remove_preview(["tv:11"])["plans"][0]["recycleDays"] == 0

def test_failed_library_delete_touches_nothing_else():
    setup(); F["broken"] = {"sonarr-delete"}
    r = delete(["tv:11"])
    assert r["done"] == 0 and r["errors"] and [w[0] for w in done()] == ["sonarr"], (r, done())
    assert there("torrents/tv/Pack/e1.mkv") and there("torrents/tv/Old/e2.mkv")

def test_unreachable_qbittorrent_stops_before_deleting():
    setup(); F["broken"] = {"qbit"}
    r = delete(["tv:11"])
    assert r["done"] == 0 and r["errors"] and not done()

def test_copy_outside_downloads_is_never_deleted():
    setup()
    inside_library = put("media/movies/Keep Me (2000)/k.mkv")
    F["history"][("sonarr", 1)].append({"seriesId": 1, "data": {"droppedPath": inside_library.replace("\\", "/")}})
    F["history"][("sonarr", 1)].append({"seriesId": 1, "data": {"droppedPath": full("torrents/../media/movies/Keep Me (2000)/k.mkv")}})
    delete(["tv:11"])
    assert os.path.exists(inside_library)

def test_kept_titles_are_marked_and_refused():
    setup()
    assert app.ignore("remove", ["remove:tv:11"])["done"] == 1
    assert [i["kept"] for i in app.remove_view()["items"]] == [False, True, False]
    r = delete(["tv:11"])
    assert r["done"] == 0 and r["errors"] and not done()
    assert app.ignore("remove", ["remove:tv:11"], undo=True)["done"] == 1 and app.remove_view()["items"][1]["kept"] is False

def test_bad_ids_and_preview_mode():
    setup()
    for bad in (None, [], ["tv:999"], ["x"], ["tv:11"] * 21):
        r = delete(bad) if False else app.remove_delete(bad, '')
        assert r["done"] == 0 and r["errors"], (bad, r)
    app.READ_ONLY = True
    try: assert delete(["tv:11"])["done"] == 0
    finally: app.READ_ONLY = False
    assert not done()

def test_cross_seed_of_a_kept_pack_stays():
    setup()
    F["history"][("sonarr", 2)] = [{"seriesId": 2, "downloadId": H1}]
    torrent("c" * 40, "Pack again", "torrents/tv/Pack")
    delete(["tv:11"])
    assert not done("qbit") and there("torrents/tv/Pack/e1.mkv"), WRITES

def test_torrent_sharing_a_folder_is_not_taken():
    setup()
    put("torrents/tv/unrelated.mkv")
    torrent("d" * 40, "Loose", "torrents/tv", save="torrents")
    F["files"] = {"d" * 40: ["tv/unrelated.mkv"]}
    delete(["tv:11"])
    assert [w[2]["hashes"] for w in done("qbit")] == [H1] and there("torrents/tv/unrelated.mkv"), WRITES

def test_file_outside_the_download_folder_is_not_a_copy():
    setup()
    original = put("backup/master.mkv")
    F["history"][("sonarr", 1)].append({"seriesId": 1, "data": {"droppedPath": full("backup/master.mkv")}})
    assert not any("master" in c for c in app.remove_preview(["tv:11"])["plans"][0]["copies"])
    delete(["tv:11"]); assert os.path.exists(original)

def test_shared_pack_waits_for_both_titles():
    setup()
    put("media/tv/Old Show (1999)/x.mkv"); F["history"][("sonarr", 2)] = [{"seriesId": 2, "downloadId": H1}]
    real = F["series"]
    class Stubborn(list):
        def remove(self, x):
            if x["id"] != 2: list.remove(self, x)
    F["series"] = Stubborn(real)
    r = delete(["tv:11", "tv:22"])
    assert r["done"] == 1 and not done("qbit") and there("torrents/tv/Pack/e1.mkv") and r["errors"], (r, WRITES)

def test_changed_since_the_preview_is_refused():
    setup(); token = app.remove_preview(["tv:11"])["token"]
    F["recycle"] = ""
    r = app.remove_delete(["tv:11"], token)
    assert r["done"] == 0 and "changed" in r["errors"][0] and not done()

def test_delete_that_answers_late_with_an_error_still_counts():
    setup(); F["broken"] = {"sonarr-late-error"}
    r = delete(["tv:11"])
    assert r["done"] == 1 and done("qbit"), r

def test_files_left_on_disk_are_said():
    setup(); F["broken"] = {"sonarr-keepsfiles"}
    r = delete(["tv:11"])
    assert any("still on disk" in e for e in r["errors"]), r

def test_history_that_cannot_be_written_is_said():
    setup(); real = app.write_json
    def broken(name, value):
        if name == "remove.json": raise OSError("disk full")
        real(name, value)
    app.write_json = broken
    try: r = delete(["tv:11", "movies:777"])
    finally: app.write_json = real
    assert r["done"] == 2 and r["errors"], r

def test_shared_files_are_rechecked_when_a_title_stays():
    setup()
    put("media/tv/Old Show (1999)/x.mkv"); put("torrents/tv/Pack/e9.mkv")
    X = "e" * 40
    torrent(X, "Only A", "torrents/tv/Pack/e1.mkv", save="torrents/tv")
    F["files"] = {X: ["Pack/e1.mkv"]}
    F["history"][("sonarr", 1)].append({"seriesId": 1, "downloadId": X})
    F["history"][("sonarr", 2)] = [{"seriesId": 2, "downloadId": H1}]
    class Stubborn(list):
        def remove(self, x):
            if x["id"] != 2: list.remove(self, x)
    F["series"] = Stubborn(F["series"])
    r = delete(["tv:11", "tv:22"])
    assert r["done"] == 1 and not done("qbit") and there("torrents/tv/Pack/e1.mkv"), (r, WRITES)

def test_more_library_files_since_the_preview_is_refused():
    setup(); token = app.remove_preview(["tv:11"])["token"]
    F["series"][0]["statistics"]["episodeFileCount"] = 2
    r = app.remove_delete(["tv:11"], token)
    assert r["done"] == 0 and not done(), r

def test_leftover_in_another_root_folder_is_said():
    setup(); F["broken"] = {"sonarr-keepsfiles"}
    put("media/anime/X/a.mkv"); F["series"][0]["path"] = full("media/anime/X")
    r = delete(["tv:11"])
    assert any("still on disk" in e for e in r["errors"]), r


def test_year_is_not_said_twice():
    assert app.remove_label({"title": "Love (2020)", "year": 2020}) == "Love (2020)" and app.remove_label({"title": "Love", "year": 2020}) == "Love (2020)"

tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
failed = 0
for t in tests:
    try: t(); print("ok  ", t.__name__)
    except Exception as e: failed += 1; print("FAIL", t.__name__, type(e).__name__, str(e)[:600])
srv.shutdown(); shutil.rmtree(d, ignore_errors=True)
print("%d/%d passed" % (len(tests) - failed, len(tests))); sys.exit(1 if failed else 0)
