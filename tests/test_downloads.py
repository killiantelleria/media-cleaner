"""Run: python tests/test_downloads.py  (the Downloads page: checks, automation, actions; throwaway folder, no internet).
qBittorrent, Sonarr and Radarr are one fake HTTP server on 127.0.0.1, so the app's own clients are exercised. Every call that
would change something lands in WRITES."""
import json, os, shutil, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
d = tempfile.mkdtemp()
os.environ.update(DATA_DIR=d, CONFIG_DIR=os.path.join(d, "cfg"), TRUSTED_GATE="127.0.0.1", POSTERS_ONLINE="0")
for name in ("SONARR_URL", "SONARR_API_KEY", "RADARR_URL", "RADARR_API_KEY", "PLEX_URL", "PLEX_TOKEN", "QBIT_URL", "QBIT_USER", "QBIT_PASSWORD"): os.environ.pop(name, None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")); sys.dont_write_bytecode = True
import app
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

T, WRITES, F = {}, [], {}   # qBittorrent's torrents, the changing calls, what else the fakes answer

def reset_fakes():
    T.clear(); del WRITES[:]; F.clear()
    F.update(connection="connected", limit=0, speed=0, alt=b"0", queue={"sonarr": [], "radarr": []}, history={}, manual=[], files={}, props={}, broken=set(), total=None, start404=False)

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
        url = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(url.query))
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if url.path.startswith("/api/v2/"): return self.qbit(url.path[8:], q, dict(urllib.parse.parse_qsl(body.decode(), keep_blank_values=True)))
        name = {"sonarr-key": "sonarr", "radarr-key": "radarr"}.get(self.headers.get("X-Api-Key"))
        if not name: return self.send(b"", 401)
        what = url.path[8:]
        if name in F["broken"] or what.split("/")[0] in F["broken"]: return self.send(b"oops", 500)
        if self.command == "DELETE":   # the app removes it from qBittorrent too
            WRITES.append((name, "delete", what, q))
            for r in F["queue"][name]:
                if str(r["id"]) == what.split("/")[1]: T.pop(r["downloadId"].lower(), None)
            return self.send({})
        if self.command == "POST": WRITES.append((name, "command", json.loads(body))); return self.send({"id": 1})
        if what == "system/status": return self.send({"version": "4.0.1"})
        if what == "manualimport": return self.send(F["manual"])
        records = F["queue"][name] if what == "queue" else F["history"].get((name, q.get("downloadId", "").lower()), []) if what == "history" else None
        if records is None: return self.send(b"", 404)
        size = int(F.get("pagesize", q["pageSize"])); at = (int(q["page"]) - 1) * size
        total = len(records) if F["total"] is None or what != "queue" else F["total"]
        self.send({"page": int(q["page"]), "totalRecords": total, "records": records[at:at + size]})
    def qbit(self, what, q, form):
        if what == "auth/login":
            if form != {"username": "admin", "password": " pass word "}: return self.send(b"Fails.")
            return self.send(b"Ok.", headers=[("Set-Cookie", "SID=abc; path=/")])
        if "SID=abc" not in self.headers.get("Cookie", ""): return self.send(b"Forbidden", 403)
        if "qbit" in F["broken"] or what in F["broken"]: return self.send(b"oops", 500)
        if self.command == "POST":
            if what == "torrents/start" and F["start404"]: return self.send(b"", 404)
            WRITES.append(("qbit", what, form))
            if what == "torrents/delete": T.pop(form["hashes"], None)
            return self.send(b"")
        if what == "app/version": return self.send(b"v5.0.0")
        if what == "torrents/info": return self.send(F.get("info_raw", list(T.values())))
        if what == "transfer/info": return self.send({"connection_status": F["connection"], "dl_rate_limit": F["limit"], "dl_info_speed": F["speed"]})
        if what == "transfer/speedLimitsMode": return self.send(F["alt"])
        if what == "torrents/files": return self.send(F["files"].get(q["hash"], [{"name": "a/film.mkv"}]))
        if what == "torrents/properties": return self.send(F["props"].get(q["hash"], {}))
        self.send(b"", 404)

reset_fakes()
srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port
NOW = time.time(); DAY = 86400

def h(n): return ("%x" % n).rjust(40, "a")
def torrent(n, name=None, state="stalledDL", progress=0.5, idle=6 * DAY, **more):
    k = h(n)
    T[k] = {"hash": k, "name": name or "Release.%d" % n, "state": state, "progress": progress, "completed": int(1000 * progress), "size": 1000, "added_on": int(NOW - idle - DAY),
            "last_activity": int(NOW - idle), "num_complete": 1, "num_seeds": 0, "tags": "", "private": False, "content_path": "/dl/%d" % n,
            "ratio": 0, "max_ratio": -1, "max_seeding_time": -1, "seeding_time": 0, **more}
    return k
def queued(n, app_name="sonarr", title=1, unit=None, **more):
    ids = {"seriesId": title, "episodeId": unit or n, "series": {"id": title, "title": "Show %d" % title}} if app_name == "sonarr" else {"movieId": title, "movie": {"id": title, "title": "Film %d" % title}}
    F["queue"][app_name].append({"id": 100 + len(F["queue"][app_name]) + (500 if app_name == "radarr" else 0), "downloadId": h(n).upper(), "status": "downloading", "trackedDownloadStatus": "ok",
                                "trackedDownloadState": "downloading", "statusMessages": [], **ids, **more})
BLOCKED = {"status": "completed", "trackedDownloadStatus": "warning", "trackedDownloadState": "importPending", "statusMessages": [{"title": "x", "messages": ["Series title mismatch"]}]}
def history(n, events, app_name="sonarr", title=1):
    F["history"][(app_name, h(n))] = [{"id": i, "downloadId": h(n).upper(), "eventType": e, "episodeId": u, "seriesId": title, "movieId": title,
                                       "series": {"title": "Show %d" % title}, "movie": {"title": "Film %d" % title}} for i, (e, u) in enumerate(events)]
def done_seeding(n, **more):
    return torrent(n, **{"state": "stoppedUP", "progress": 1, "ratio": 2.0, "max_ratio": 2.0, **more})

def settings(**kw): app.write_json("settings.json", app.clean_settings(kw))
def clean():
    reset_fakes(); shutil.rmtree(app.CONFIG, ignore_errors=True)
    app.DL.update(queued=False, checked="", error="", items=[], summary=None)
    assert app.save_secrets({"qbitUrl": BASE, "qbitUser": "admin", "qbitPassword": " pass word ", "sonarrUrl": BASE, "sonarrKey": "sonarr-key", "radarrUrl": BASE, "radarrKey": "radarr-key"})["done"] == 1
def check(times=1, scheduled=True):
    for _ in range(times): app.dl_check(scheduled)
    assert not app.DL["error"], app.DL["error"]
def rows(): return {r["id"]: r for r in app.DL["items"]}
def removed():   # the download ids that were removed, by either road
    by_queue = {str(r["id"]): r["downloadId"].lower() for n in F["queue"] for r in F["queue"][n]}
    out = [by_queue[w[2].split("/")[1]] for w in WRITES if w[1] == "delete"]
    return out + [w[2]["hashes"] for w in WRITES if w[1] == "torrents/delete"]
def strikes(k): return app.read_json("downloads.json", {})["torrents"][k]["strikes"]
def wait_checks():
    for _ in range(1000):
        if not app.DL["queued"] and not app.DL_LOCK.locked(): return
        time.sleep(0.01)
    raise AssertionError("a check did not end")

def age(hours):   # the cleaner has been watching for this long, with its checks running, without seeing any progress
    store = app.read_json("downloads.json", {})
    for seen in store["torrents"].values():
        for k in ("moved", "slow_since"):
            if k in seen: seen[k] -= hours * 3600
    store["last"] = time.time()
    app.write_json("downloads.json", store)
def watched(hours=6 * 24):
    app.dl_check(False); age(hours)
SEED = {"seeding": {"on": True}}

# --- connections: saved like the others, the password never comes back ----------------------------
reset_fakes(); app.dl_check(True)
assert "Connect qBittorrent first" in app.DL["error"] and app.downloads_view()["summary"] == {"ok": False, "checked": app.DL["checked"], "stalled": None, "stalledTitles": [], "waitingImport": None, "queued": None}
clean(); c = app.connections(); assert c["qbitUrl"] == BASE and c["qbitSet"] and c["qbitUserSet"] and "pass word" not in json.dumps(c) and "admin" not in json.dumps(c), c
assert app.secret("qbitPassword") == " pass word ", "a password is kept as typed"
r = app.test_qbit({}); assert r == {"done": 1, "errors": [], "torrents": 0, "version": "v5.0.0"}, r
r = app.test_qbit({"qbitPassword": "wrong-one"}); assert r["done"] == 0 and "refused" in r["errors"][0] and "wrong-one" not in r["errors"][0], r
r = app.test_qbit({"qbitUrl": "http://127.0.0.1:1"}); assert r["done"] == 0 and "password" in r["errors"][0], "a saved password never goes to another address"
r = app.save_secrets({"qbitUrl": BASE + "/qb"}); assert "enter the password again" in r["note"] and not app.connections()["qbitSet"], r
os.environ.update(QBIT_URL=BASE, QBIT_USER="admin", QBIT_PASSWORD=" pass word "); os.remove(os.path.join(app.CONFIG, "secrets.json"))
assert app.connections()["qbitSet"] and app.test_qbit({})["done"] == 1, "the environment works too"
for name in ("QBIT_URL", "QBIT_USER", "QBIT_PASSWORD"): os.environ.pop(name)

# --- settings: the defaults, and only a real true switches anything on ---------------------------------
s = app.clean_settings({}); assert (s["dlAuto"], s["dlEvery"], s["dlPrivate"]) == (False, 10, False)
assert {k: v["on"] for k, v in s["dlRules"].items()} == {"stalled": True, "metadata": True, "failed": True, "slow": False, "seeding": False}
assert s["dlRules"]["stalled"] == {"on": True, "strikes": 3, "hours": 24} and s["dlRules"]["slow"]["kbps"] == 100
s = app.clean_settings({"dlAuto": "false", "dlPrivate": 1, "dlEvery": 0, "dlRules": {"stalled": {"on": "no", "strikes": 1, "hours": 0}, "slow": {"kbps": "x"}, "nope": {}}})
assert (s["dlAuto"], s["dlPrivate"], s["dlEvery"]) == (False, False, 5) and s["dlRules"]["stalled"] == {"on": False, "strikes": 3, "hours": 1} and s["dlRules"]["slow"]["kbps"] == 100 and "nope" not in s["dlRules"], s
assert all(app.clean_settings(json.loads(json.dumps(app.DEFAULTS)))[k] == app.DEFAULTS[k] for k in ("dlAuto", "dlEvery", "dlPrivate", "dlRules"))

# --- automation off: everything is judged and listed, nothing is changed -----------------------------------
def library():
    clean()
    torrent(1); queued(1)                                                    # stalled
    torrent(2, state="metaDL", progress=0); queued(2, "radarr", 7)           # stuck metadata
    torrent(3); queued(3, title=3, status="failed")                            # failed, says Sonarr
    torrent(4, state="stalledUP", progress=1); queued(4, title=4, **BLOCKED)  # waiting to import
    done_seeding(5); history(5, [("grabbed", 1), ("downloadFolderImported", 1)])
    torrent(6, state="queuedDL", progress=0); queued(6, title=6)
    torrent(7, tags="x, Keep"); queued(7, title=7)
    settings(dlRules=SEED)
library(); check(5)
assert not WRITES, WRITES
v = rows()
assert (v[h(1)]["problem"], v[h(1)]["plan"], v[h(1)]["name"]) == ("stalled 6 days, 1 seed", "would remove, search again", "Show 1"), v[h(1)]
assert v[h(2)]["rule"] == "metadata" and v[h(2)]["name"] == "Film 7" and v[h(3)]["rule"] == "failed" and v[h(5)]["plan"] == "would remove", v
assert v[h(4)]["problem"] == "waiting to import: Series title mismatch" and v[h(4)]["plan"] == "you decide" and v[h(4)]["can"]["import"], v[h(4)]
assert v[h(6)]["rule"] == "" and v[h(6)]["problem"] == "queued"
assert v[h(7)]["kept"] == "tag" and v[h(7)]["plan"] == "keeps trying" and not v[h(7)]["attention"] and not v[h(7)]["can"]["remove"]
assert all(seen["strikes"] == 0 for seen in app.read_json("downloads.json", {})["torrents"].values()), "nothing is queued up for when it is switched on"
view = app.downloads_view(); s = view["summary"]
assert s["ok"] and (s["stalled"], s["stalledTitles"], s["queued"], s["waitingImport"]) == (1, ["Show 1"], 1, 1) and s["checked"].startswith(time.strftime("%Y-")), s
assert "due" not in view["items"][0] and view["auto"] is False and "pass word" not in json.dumps(view)

# --- strikes: three scheduled checks in a row, then remove, block and search again --------------------------
clean(); torrent(1); queued(1); settings(dlAuto=True); watched()
check(2); assert not WRITES and strikes(h(1)) == 2
check(3, scheduled=False); assert not WRITES and strikes(h(1)) == 2, "Check now neither strikes nor removes"
check(); assert WRITES == [("sonarr", "delete", "queue/100", {"removeFromClient": "true", "blocklist": "true", "skipRedownload": "false"})], WRITES
assert app.downloads_view()["log"][0]["how"] == "automatic" and h(1) not in rows()
# under 24 hours without progress nothing happens, however many checks
clean(); torrent(1); queued(1); settings(dlAuto=True); watched(2); check(6); assert not WRITES and strikes(h(1)) == 6
# progress starts again from zero, also while it still looks stalled
clean(); torrent(1); queued(1); settings(dlAuto=True); watched(); check(2); T[h(1)]["completed"] += 1; check(); assert strikes(h(1)) == 0 and not WRITES
# paused, queued, checking, moving and forced are not stalled
clean(); settings(dlAuto=True)
for n, state in enumerate(("pausedDL", "stoppedDL", "queuedDL", "checkingDL", "moving", "forcedDL", "forcedMetaDL", "checkingResumeData"), 1): torrent(n, state=state, progress=0); queued(n)
watched(); check(5); assert not WRITES and not [r for r in rows().values() if r["rule"]], rows()
# an old gap between checks is not "in a row"
clean(); torrent(1); queued(1); settings(dlAuto=True); watched(); check(2); store = app.read_json("downloads.json", {}); store["last"] -= 3600; app.write_json("downloads.json", store); check(); assert strikes(h(1)) == 1 and not WRITES
# a rule that is off, and the switch turned off again
clean(); torrent(1); queued(1); settings(dlAuto=True, dlRules={"stalled": {"on": False}}); watched(); check(5); assert not WRITES and rows()[h(1)]["plan"] == "you decide (this rule is off)"
settings(dlAuto=True); check(2); settings(); check(); settings(dlAuto=True); check(2); assert not WRITES, "switching off forgets the strikes"

# --- an unhealthy or partial answer: nothing judged, nothing removed, strikes start again ------------------------
def sick(change):
    library(); settings(dlAuto=True); watched(); check(2); del WRITES[:]; change(); app.dl_check(True)
    assert app.DL["error"] and not app.DL["items"] and not WRITES and app.downloads_view()["summary"]["ok"] is False, (app.DL, WRITES)
    assert all(seen["strikes"] == 0 for seen in app.read_json("downloads.json", {})["torrents"].values())
    return app.DL["error"]
def corrupt():
    with open(os.path.join(app.CONFIG, "ignored.json"), "w") as f: f.write("{not json")
assert "no connection" in sick(lambda: F.update(connection="disconnected"))
assert "Sonarr said 500" in sick(lambda: F["broken"].add("sonarr"))
assert "Radarr" in sick(lambda: F["broken"].add("radarr"))
assert "qBittorrent" in sick(lambda: F["broken"].add("qbit"))
assert "qBittorrent" in sick(lambda: F["broken"].add("transfer/info"))
assert "cannot read" in sick(lambda: F.update(info_raw=b"<html>sign in</html>"))
assert "whole list" in sick(lambda: F.update(total=999))
assert "download client" in sick(lambda: F["queue"]["sonarr"][0].update(status="downloadClientUnavailable"))
assert "Sonarr" in sick(lambda: (F["broken"].add("history"), done_seeding(5))), "history not answered: the seeding one is not called unknown"
assert "kept items" in sick(corrupt)
# a queue of several pages is read whole
library(); F["pagesize"] = 2; check(scheduled=False); assert rows()[h(7)]["name"] == "Show 7" and rows()[h(4)]["rule"] == "blocked"

# --- what is never removed on its own ------------------------------------------------------------------
clean(); settings(dlAuto=True)
torrent(1, private=True); queued(1)                                            # private
torrent(2, private=None); queued(2, title=2)                                   # unknown privacy
torrent(3, tags="keep"); queued(3, title=3)                                    # the tag
torrent(4, state="error"); queued(4, title=4, **BLOCKED)                       # blocked, whatever qBittorrent says
torrent(5)                                                                     # not in Sonarr or Radarr
torrent(6); queued(6, title=6); F["files"][h(6)] = [{"name": "a/setup.exe"}]   # a program inside
torrent(7, content_path="/dl/same"); queued(7, title=7); torrent(8, state="stalledUP", progress=1, content_path="/dl/same")   # shares files
torrent(9, state="missingFiles"); queued(9, title=9)
torrent(10, state="stalledUP", progress=1); queued(10, title=10, status="failed")
watched(); check(6); assert not removed() and {(w[1], w[2]["hashes"]) for w in WRITES} == {("torrents/reannounce", h(3))}, WRITES   # only the kept one is asked for again
v = rows()
assert [v[h(n)]["plan"] for n in (1, 2, 5, 6, 7)] == ["you decide (private torrent)", "you decide (private torrent)", "you decide (not in Sonarr or Radarr)", "you decide (unwanted files)", "you decide (another download uses the same files)"], v
assert v[h(6)]["rule"] == "stalled" and v[h(6)]["attention"], "stalled with a program inside: listed as stalled, never removed"
assert v[h(4)]["rule"] == "blocked" and v[h(9)]["plan"] == "you decide" and v[h(10)]["plan"] == "you decide (already downloaded)"
settings(dlAuto=True, dlPrivate=True); check(3); assert sorted(removed()) == sorted([h(1), h(2)]), WRITES
# unwanted files alone: listed only
clean(); settings(dlAuto=True); torrent(1, state="downloading"); queued(1); F["files"][h(1)] = [{"name": "x.scr"}]; check(4)
assert rows()[h(1)]["problem"] == "unwanted file: x.scr" and rows()[h(1)]["plan"] == "you decide" and not WRITES
# a magnet still fetching metadata has no privacy to know: it is not called private
clean(); settings(dlAuto=True); torrent(1, state="metaDL", progress=0, private=None); queued(1); watched(); check(3); assert removed() == [h(1)]
# older qBittorrent says it in the properties
clean(); settings(dlAuto=True); torrent(1); del T[h(1)]["private"]; queued(1); F["props"][h(1)] = {"is_private": False}; watched(); check(3); assert removed() == [h(1)]
# five at most in one check
clean(); settings(dlAuto=True)
for n in range(1, 9): torrent(n); queued(n, title=n)
watched(); check(3); assert len(removed()) == 5, WRITES
del WRITES[:]; check(); assert len(removed()) == 3, WRITES
# preview mode: judged, never removed
clean(); torrent(1); queued(1); settings(dlAuto=True); watched(); app.READ_ONLY = True; check(5); assert not WRITES and rows()[h(1)]["plan"] == "would remove, search again"; app.READ_ONLY = False

# --- done seeding: the client's own limit and a confirmed import --------------------------------------
clean(); settings(dlAuto=True, dlRules=SEED)
done_seeding(1); history(1, [("grabbed", 1), ("downloadFolderImported", 1)])
done_seeding(2); history(2, [("grabbed", 1), ("grabbed", 2), ("downloadFolderImported", 1)])   # half a season imported
done_seeding(3)                                                                              # nothing remembered
done_seeding(4, max_ratio=3.0); history(4, [("grabbed", 1), ("downloadFolderImported", 1)])   # paused by hand under the limit
done_seeding(5, max_ratio=-1, max_seeding_time=60, seeding_time=3600); history(5, [("grabbed", 9), ("downloadFolderImported", 9)], "radarr")
torrent(6, state="uploading", progress=1, ratio=9, max_ratio=2.0); history(6, [("grabbed", 1), ("downloadFolderImported", 1)])
done_seeding(7); history(7, [("grabbed", 1), ("downloadFolderImported", 1)]); queued(7)        # still in the queue
done_seeding(8, private=True); history(8, [("grabbed", 1), ("downloadFolderImported", 1)])
check()
assert sorted((w[1], w[2]["hashes"], w[2]["deleteFiles"]) for w in WRITES) == [("torrents/delete", h(1), "true"), ("torrents/delete", h(5), "true")], WRITES
assert rows()[h(2)]["plan"] == "you decide (import not confirmed)" and rows()[h(3)]["plan"] == "you decide (not in Sonarr or Radarr)" and rows()[h(4)]["rule"] == ""
# a removed episode import does not count, an unrelated history record is not this download's
clean(); settings(dlAuto=True, dlRules=SEED); done_seeding(1); history(1, [("grabbed", 1), ("downloadFolderImported", 1)]); F["history"][("sonarr", h(1))][1]["downloadId"] = h(2).upper(); check(); assert not WRITES

# --- slow: off unless switched on, never while the line is full -----------------------------------------
def slow_checks(n):
    for i in range(n):
        store = app.read_json("downloads.json", {})
        for seen in store.get("torrents", {}).values():
            if seen.get("sample"): seen["sample"][0] -= 600
        app.write_json("downloads.json", store); T[h(1)]["completed"] += 1; check()
clean(); settings(dlAuto=True); torrent(1, state="downloading"); queued(1); slow_checks(6); assert not WRITES and rows()[h(1)]["rule"] == ""
SLOW = {"slow": {"on": True}}
clean(); settings(dlAuto=True, dlRules=SLOW); torrent(1, state="downloading"); queued(1); F["alt"] = b"1"; slow_checks(6); assert not WRITES
F.update(alt=b"0", limit=1000, speed=900); slow_checks(3); assert not WRITES
F.update(limit=0); slow_checks(2); assert not WRITES and rows()[h(1)]["problem"] == "slow, 0 KB/s", rows()[h(1)]
age(25); slow_checks(1); assert removed() == [h(1)], WRITES

# --- Keep: like Ignore, for a download or a whole title, for every rule or some --------------------------------
def keep(ids, title=False, rules=None):
    r = app.dl_ignore(ids, title, rules); wait_checks(); return r
clean(); settings(dlAuto=True); torrent(1); queued(1); torrent(2); queued(2); watched()
r = keep([h(1)]); assert r == {"done": 1, "errors": [], "keys": ["qbit:" + h(1)]}, r
for _ in range(100):
    if WRITES: break
    time.sleep(0.01)
assert WRITES == [("qbit", "torrents/reannounce", {"hashes": h(1)})], "asked the trackers once"
del WRITES[:]; check(3)
assert removed() == [h(2)] and ("qbit", "torrents/reannounce", {"hashes": h(1)}) in WRITES, WRITES
x = rows()[h(1)]; assert x["kept"] == "download" and x["problem"].startswith("stalled 6 days") and x["plan"] == "keeps trying" and not x["attention"] and x["keys"] == ["qbit:" + h(1)] and strikes(h(1)) == 0, x
assert app.downloads_view()["summary"]["stalled"] == 0
entry = app.everything()["ignored"][0]; assert (entry["lib"], entry["group"], entry["name"], entry["cat"], entry["path"]) == ("downloads", "Show 1", "Release.1", "every rule", "qbit:" + h(1)), entry
r = app.ignore("downloads", ["qbit:" + h(1)], True); wait_checks(); assert r["done"] == 1 and not app.everything()["ignored"]
del WRITES[:]; check(3); assert removed() == [h(1)], "Stop ignoring: the rules apply again, from three new strikes"
# a title covers its next download
clean(); settings(dlAuto=True); torrent(1); queued(1); check(scheduled=False); r = keep([h(1)], title=True); assert r["keys"] == ["sonarr:1"], r
torrent(2); queued(2); torrent(3); queued(3, title=3); watched(); del WRITES[:]; check(3)
assert removed() == [h(3)] and rows()[h(2)]["kept"] == "title", (WRITES, rows())
# done seeding, kept by title
done_seeding(4); history(4, [("grabbed", 1), ("downloadFolderImported", 1)]); settings(dlAuto=True, dlRules=SEED); del WRITES[:]; check(); assert not [w for w in WRITES if w[1] == "torrents/delete"] and rows()[h(4)]["kept"] == "title"
# rule by rule: kept for slow only, so stalled still applies; then for stalled
clean(); settings(dlAuto=True); torrent(1); queued(1); watched(); keep([h(1)], rules=["slow", "junk"])
assert app.everything()["ignored"][0]["rules"] == ["slow"] and app.everything()["ignored"][0]["cat"] == "slow"
x = rows()[h(1)]; assert x["kept"] == "" and x["attention"] and x["keys"] == ["qbit:" + h(1)] and x["plan"].startswith("would remove"), x
r = keep(["qbit:" + h(1)], rules=["stalled", "slow"]); assert r["done"] == 1 and r["keys"] == [] and rows()[h(1)]["kept"] == "download"
del WRITES[:]; check(4); assert not removed()
r = keep(["nope"]); assert r["done"] == 0 and r["errors"]
clean(); torrent(1); check(scheduled=False); r = keep([h(1)], title=True); assert r["done"] == 0 and "only this download" in r["errors"][0].lower(), r
# preview mode keeps (a setting) but asks no tracker
clean(); torrent(1); queued(1); check(scheduled=False); app.READ_ONLY = True; del WRITES[:]; assert keep([h(1)])["done"] == 1; time.sleep(0.2); assert not WRITES; app.READ_ONLY = False
# a private one is never reannounced
clean(); settings(dlAuto=True); torrent(1, private=True); queued(1); watched(); keep([h(1)]); check(3); assert not WRITES, WRITES

# --- the buttons ---------------------------------------------------------------------------------------
def act(what, *ids):
    r = app.dl_act(what, list(ids)); wait_checks(); return r
def video(path, series=4, episodes=(4,), **more):
    return {"path": path, "folderName": "F", "series": {"id": series}, "episodes": [{"id": e} for e in episodes], "quality": {"quality": {"id": 3}}, "languages": [{"id": 1}], "rejections": [], **more}
clean(); torrent(4, state="stalledUP", progress=1); queued(4, title=4, **BLOCKED)
F["manual"] = [video("/dl/4/ep.mkv"), video("/dl/4/sample.mkv"), video("/dl/4/other.mkv", rejections=[{"reason": "Not an upgrade"}]), {"path": "/dl/4/info.nfo"}]
r = act("import", h(4)); assert r == {"done": 1, "errors": []}, r
assert WRITES == [("sonarr", "command", {"name": "ManualImport", "importMode": "auto", "files": [{"path": "/dl/4/ep.mkv", "folderName": "F", "quality": {"quality": {"id": 3}}, "languages": [{"id": 1}], "downloadId": h(4).upper(), "seriesId": 4, "episodeIds": [4]}]})], WRITES
for manual, why in (([video("/a.mkv", series=5)], "for certain"), ([video("/a.mkv", episodes=(9,))], "for certain"), ([video("/a.mkv"), video("/b.mkv")], "for certain"),
                    ([video("/a.mkv", quality={"quality": {"id": 0}})], "for certain"), ([video("/a.mkv", rejections=[{"reason": "Not an upgrade"}])], "Not an upgrade"), ([], "no file")):
    del WRITES[:]; F["manual"] = manual; r = act("import", h(4)); assert r["done"] == 0 and why in r["errors"][0] and not WRITES, (manual, r)
clean(); torrent(2, state="stalledUP", progress=1); queued(2, "radarr", 7, **BLOCKED); F["manual"] = [{"path": "/f.mkv", "movie": {"id": 7}, "quality": {"quality": {"id": 3}}}]
assert act("import", h(2))["done"] == 1 and WRITES[0][2]["files"][0]["movieId"] == 7, WRITES
clean(); torrent(1); queued(1); r = act("import", h(1)); assert "not waiting" in r["errors"][0] and not WRITES
clean(); torrent(1); queued(1); torrent(2); check(scheduled=False)
r = act("search", h(1), h(2), "gone"); assert r["done"] == 1 and len(r["errors"]) == 2 and "Remove, keep files" in r["errors"][0] and "gone" in r["errors"][1], r
assert [w[1] for w in WRITES] == ["delete"] and WRITES[0][3]["blocklist"] == "true"
del WRITES[:]; assert act("remove", h(2))["done"] == 1 and WRITES == [("qbit", "torrents/delete", {"hashes": h(2), "deleteFiles": "false"})]
del WRITES[:]; torrent(3, state="stoppedDL"); assert act("resume", h(3))["done"] == 1 and WRITES == [("qbit", "torrents/start", {"hashes": h(3)})]
del WRITES[:]; F["start404"] = True; assert act("resume", h(3))["done"] == 1 and WRITES == [("qbit", "torrents/resume", {"hashes": h(3)})], "qBittorrent 4"
clean(); torrent(1, tags="keep"); queued(1); torrent(2); queued(2, title=2); check(scheduled=False); keep([h(2)]); del WRITES[:]
r = act("search", h(1), h(2)); assert r["done"] == 0 and "keep tag" in r["errors"][0] and "Stop ignoring" in r["errors"][1], r
assert act("remove", h(1), h(2))["done"] == 0 and not [w for w in WRITES if w[1] != "torrents/reannounce"], WRITES
F["connection"] = "disconnected"; r = act("remove", h(1)); assert r["done"] == 0 and "Nothing was done" in r["errors"][0]
assert app.dl_act("explode", [h(1)])["done"] == 0 and app.dl_act("remove", "x")["done"] == 0

# --- the API, as the page and a script call it ------------------------------------------------------------
clean(); torrent(1); queued(1); web = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler); threading.Thread(target=web.serve_forever, daemon=True).start()
app.Handler.log_message = lambda *x: None
def call(route, body=None, user="someone", csrf=True):
    req = urllib.request.Request("http://127.0.0.1:%d/api/%s" % (web.server_port, route), data=None if body is None else json.dumps(body).encode(),
                                 headers={**({"Remote-User": user} if user else {}), **({"X-Cleaner": "1"} if csrf else {})})
    try:
        with urllib.request.urlopen(req) as res: return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e: return e.code, None
code, v = call("downloads"); assert code == 200 and set(v) == {"connected", "auto", "readOnly", "running", "checked", "error", "summary", "items", "log"} and v["items"] == [], v
assert call("downloads", user=None)[0] == 401
for route in ("downloads-check", "downloads-act", "qbit-test"):
    assert call(route, {}, user=None)[0] == 401 and call(route, {}, csrf=False)[0] == 403
assert call("downloads-check", {})[1] == {"done": 1, "errors": []}; wait_checks(); v = call("downloads")[1]
assert v["items"][0]["id"] == h(1) and v["items"][0]["titled"] and v["summary"]["stalled"] == 1 and "content_path" not in json.dumps(v) and "/dl/" not in json.dumps(v), v
app.READ_ONLY = True
assert call("downloads-check", {})[1]["done"] == 1; wait_checks()
assert call("downloads-act", {"do": "remove", "ids": [h(1)]})[1] == {"done": 0, "errors": ["preview mode: nothing was changed"]} and not WRITES
assert call("qbit-test", {})[1]["done"] == 1 and call("ignore", {"lib": "downloads", "paths": [h(1)]})[1]["done"] == 1; wait_checks(); app.READ_ONLY = False
assert call("unignore", {"lib": "downloads", "paths": ["qbit:" + h(1)]})[1]["done"] == 1; wait_checks()
assert call("ignore", {"lib": "downloads", "paths": [h(1)], "title": True, "rules": ["stalled"]})[1]["keys"] == ["sonarr:1"]; wait_checks()
assert call("downloads-act", {"do": "resume", "ids": [h(1)]})[1] == {"done": 1, "errors": []}; wait_checks()
assert call("downloads-act", [1])[1]["done"] == 0

# --- the scheduled check runs with the automation off too --------------------------------------------------
class Stop(BaseException): pass
clean(); ran, real = [], (app.time.sleep, app.dl_check)
def stop(s): raise Stop
app.time.sleep, app.dl_check = stop, lambda scheduled=False: ran.append(scheduled)
try: app.downloads_scheduler()
except Stop: pass
finally: app.time.sleep, app.dl_check = real
assert ran == [True]

# --- review findings: each of these failed before its fix -----------------------------------------------
def auto_stalled():
    clean(); torrent(1); queued(1); settings(dlAuto=True); watched()

def outage():   # a failed check starts the 24 hours again, not only the strikes
    auto_stalled(); check(2); F["connection"] = "disconnected"; app.dl_check(True); F["connection"] = "connected"
    check(4); assert not removed(), "removed right after an outage"
    age(25); check(); assert removed() == [h(1)]
def gap():   # so does a gap between checks (the app was down)
    auto_stalled(); check(); store = app.read_json("downloads.json", {}); store["last"] -= 3 * 3600; app.write_json("downloads.json", store)
    check(4); assert not removed(), "removed after downtime"
def first_sight():   # qBittorrent's old last activity is shown, but is not 24 hours that were watched
    clean(); torrent(1); queued(1); settings(dlAuto=True); check(5)
    assert not removed() and rows()[h(1)]["problem"].startswith("stalled 6 days"), rows()
def paused_and_resumed():
    auto_stalled(); T[h(1)]["state"] = "stoppedDL"; check(); T[h(1)]["state"] = "stalledDL"; check(4); assert not removed()
    auto_stalled(); assert app.dl_act("resume", [h(1)])["done"] == 1; wait_checks(); del WRITES[:]; check(4); assert not removed(), "Resume starts the 24 hours again"
def qbit_error():   # disk full or a lost mount: only Sonarr or Radarr saying "failed" removes
    clean(); torrent(1, state="error"); queued(1); torrent(2, state="error"); queued(2, title=2, status="failed", trackedDownloadState="failedPending"); torrent(3); queued(3, title=3, status="failed"); settings(dlAuto=True); watched()
    check(4); assert removed() == [h(3)], removed()
    assert rows()[h(1)]["plan"] == rows()[h(2)]["plan"] == "you decide" and rows()[h(1)]["problem"].startswith("qBittorrent reports an error"), rows()
def files_not_answered():
    auto_stalled(); check(2); F["broken"].add("torrents/files"); app.dl_check(True)
    assert app.DL["error"] and not removed(), "a failed file list was taken for no unwanted files"
def seeding_with_a_program():
    clean(); settings(dlAuto=True, dlRules=SEED); done_seeding(1); history(1, [("grabbed", 1), ("downloadFolderImported", 1)]); F["files"][h(1)] = [{"name": "a/x.exe"}]
    check(); assert not removed() and rows()[h(1)]["plan"] == "you decide (unwanted files)", rows()
def nested_paths():   # a private cross-seed inside (or around) the download keeps its data
    for mine, other in (("/dl/pack", "/dl/pack/ep1.mkv"), ("/dl/pack/ep1.mkv", "/dl/pack/"), ("/dl/Pack", "/dl/Pack")):
        clean(); torrent(1, content_path=mine); queued(1); torrent(2, state="stalledUP", progress=1, private=True, content_path=other); settings(dlAuto=True); watched()
        check(4); assert not removed() and rows()[h(1)]["plan"] == "you decide (another download uses the same files)", (mine, other, removed())
        assert app.dl_act("search", [h(1)])["done"] == 0 and not removed(); wait_checks()
    clean(); torrent(1, content_path="/dl/pack"); queued(1); torrent(2, state="stalledUP", progress=1, content_path="/dl/pack2"); torrent(3, state="metaDL", progress=0, content_path="/dl"); settings(dlAuto=True); watched()
    check(3); assert h(1) in removed(), "a neighbour, or a magnet with no files yet, shares nothing"
def broken_kept_list():
    clean(); broken = "{not json"; path = os.path.join(app.CONFIG, "ignored.json")
    with open(path, "w") as f: f.write(broken)
    junk = os.path.join(d, "media", "tv", "Some Show", "S01", "readme.txt"); os.makedirs(os.path.dirname(junk), exist_ok=True)
    with open(junk, "w") as f: f.write("x")
    torrent(1); queued(1); app.DL["items"] = [{"id": h(1), "titles": [], "name": "Show 1", "file": "Release.1", "rule": "stalled", "private": False}]
    for attempt in (lambda: app.ignore("tv", ["media/tv/Some Show/S01/readme.txt"]), lambda: app.ignore("downloads", ["qbit:x"], True), lambda: app.dl_ignore([h(1)], False, None)):
        try: r = attempt()
        except Exception as e: r = {"done": 0, "errors": [str(e)]}
        assert r["done"] == 0 and "ignored.json" in r["errors"][0], r
        with open(path) as f: assert f.read() == broken, "a list that cannot be read was written over"
    entry = app.run_auto("schedule"); assert entry["moved"] == 0 and "ignored.json" in entry["note"] and os.path.exists(junk), entry
    shutil.rmtree(os.path.join(d, "media"))
def slow_for_a_day():
    clean(); settings(dlAuto=True, dlRules={"slow": {"on": True}}); torrent(1, state="downloading"); queued(1); watched(0)
    slow_checks(6); assert not removed(), "slow for minutes is not enough"
    age(25); T[h(1)]["completed"] += 10 ** 9; slow_checks(1); slow_checks(3); assert not removed(), "a fast check starts the day again"
    age(25); slow_checks(1); assert removed() == [h(1)]
def seeding_is_off_by_default():
    assert app.clean_settings({})["dlRules"]["seeding"]["on"] is False
    clean(); settings(dlAuto=True); done_seeding(1); history(1, [("grabbed", 1), ("downloadFolderImported", 1)]); check(3)
    assert not removed() and rows()[h(1)]["plan"] == "you decide (this rule is off)", rows()

red = []
for test in (outage, gap, first_sight, paused_and_resumed, qbit_error, files_not_answered, seeding_with_a_program, nested_paths, broken_kept_list, slow_for_a_day, seeding_is_off_by_default):
    try: test()
    except Exception as e: red.append((test.__name__, type(e).__name__, str(e)[:90]))
assert not red, "\n" + "\n".join(map(str, red))

web.shutdown(); srv.shutdown()
shutil.rmtree(d, ignore_errors=True)
print("downloads tests passed")
