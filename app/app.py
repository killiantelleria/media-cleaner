#!/usr/bin/env python3
"""Media cleaner: find junk in movies/ and tv/, move it to a quarantine, restore or delete it.

Nothing is removed by a scan. "Move to junk" only renames files into JUNK (same disk,
instant, restorable). Only "Delete for good" and the purge by age erase, and only inside JUNK and the two
recycle bins of Radarr and Sonarr (ARR_BINS).
Standard library only.
"""
import datetime, gzip, logging, logging.handlers, traceback, hashlib, hmac, http.cookiejar, json, os, re, shutil, subprocess, threading, time, urllib.error, urllib.parse, urllib.request
import getpass, ipaddress, secrets, sys, tempfile
from concurrent.futures import ThreadPoolExecutor, wait
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.path.realpath(os.environ.get("DATA_DIR", "/data"))
JUNK = os.path.join(DATA, "_junk")
LIBRARIES = {"tv": os.environ.get("TV_DIR", "media/tv"), "movies": os.environ.get("MOVIES_DIR", "media/movies")}
# Radarr and Sonarr can move what they delete or replace into DATA/_recycle/<app> (their "Recycling Bin" setting).
# They keep the folder inside the library, set the file's time to the moment it was binned, and erase it themselves.
ARR_BINS = {"radarr": "movies", "sonarr": "tv"}
CONFIG = os.environ.get("CONFIG_DIR", "/config")          # settings, run log, poster cache
TMDB_KEY = os.environ.get("TMDB_API_KEY", "")            # optional: your own free TMDB key
# Seerr, Plex, Sonarr and Radarr are optional. Their address and key are typed in Settings > Connections (kept in CONFIG/secrets.json,
# readable by the cleaner only, never sent back to the page); the SEERR_URL, SEERR_API_KEY, PLEX_URL, PLEX_TOKEN,
# SONARR_URL, SONARR_API_KEY, RADARR_URL and RADARR_API_KEY environment variables still work as a fallback.
SECRET_ENV = {"seerrUrl": "SEERR_URL", "seerrKey": "SEERR_API_KEY", "plexUrl": "PLEX_URL", "plexToken": "PLEX_TOKEN",
              "sonarrUrl": "SONARR_URL", "sonarrKey": "SONARR_API_KEY", "radarrUrl": "RADARR_URL", "radarrKey": "RADARR_API_KEY",
              "qbitUrl": "QBIT_URL", "qbitUser": "QBIT_USER", "qbitPassword": "QBIT_PASSWORD"}   # qBittorrent, for the Downloads page
KEY_URL = {"seerrKey": "seerrUrl", "plexToken": "plexUrl", "sonarrKey": "sonarrUrl", "radarrKey": "radarrUrl", "qbitPassword": "qbitUrl"}  # each key belongs to one address
SERVICE = {"seerrUrl": "Seerr", "plexUrl": "Plex", "sonarrUrl": "Sonarr", "radarrUrl": "Radarr", "qbitUrl": "qBittorrent"}
ONLINE = os.environ.get("POSTERS_ONLINE", "1") == "1"    # 0 = never contact the internet
READ_ONLY = os.environ.get("READ_ONLY", "0") == "1"      # 1 = look only, refuse every change
HOST = os.environ.get("HOST", "0.0.0.0")
UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui.html")
# Sign-in is done by the kNAS gate (Caddy + knas-auth) in front of this app: the gate checks the browser session or the
# script token and passes the user in Remote-User. Only requests from the gate's address are believed; this container
# publishes no port, so nothing else can reach it. With TRUSTED_GATE empty the optional password login below applies;
# without that either, every request is refused.
TRUSTED_GATE = {x.strip() for x in os.environ.get("TRUSTED_GATE", "").split(",") if x.strip()}
PORT = int(os.environ.get("PORT", "8787"))
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"   # password login behind HTTPS
ALLOWED_HOSTS = {x.strip().lower() for x in os.environ.get("ALLOWED_HOSTS", "").split(",") if x.strip()}   # password login: names the page may be opened as
VERSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")   # committed: "1.1.0"
BUILD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BUILD")       # written by the deploy step, never committed: "<sha> <YYYY-MM-DD HH:MM>"

VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".ts", ".mpg", ".m2ts", ".iso"}
SUBS = {".srt", ".sub", ".idx", ".ass", ".ssa", ".smi", ".vtt"}
IMAGES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tbn"}
JUNK_EXT = {".txt", ".nfo", ".url", ".website", ".torrent", ".db", ".ico", ".exe", ".lnk", ".scr", ".bat"}
JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
PLEX_ART = re.compile(r"^(poster|folder|cover|fanart|background|backdrop|banner|logo|thumb|art|season[ ._-]?\d*([ ._-]?(poster|banner))?|season-specials-poster)$", re.I)
SAMPLE = re.compile(r"(^|[ ._\-\[(])sample([ ._\-\])]|$)", re.I)
EPISODE = re.compile(r"(S\d{1,2}E\d{1,3}(?:-?E\d{1,3})*|(?<!\d)\d{1,2}x\d{2}(?!\d))", re.I)
MB = 1024 * 1024
TAIL = re.compile(r"[ ._\-\[(]*(S\d{1,2}(E\d{1,3})?|\d{3,4}p|(19|20)\d{2}|BluRay|WEB[- .]?(DL|Rip)|HDTV|x26[45]|HEVC)(?![A-Za-z0-9]).*$", re.I)


PART = re.compile(r"(^|[ ._\-\[(])(cd|disc|disk|part|pt)[ ._\-]?\d+([ ._\-\])]|$)", re.I)


def part_number(filename):
    m = PART.search(os.path.splitext(filename)[0])
    return int(re.search(r"\d+", m.group(0)).group(0)) if m else 0


def part_key(filename):
    """Parts of one film share a key: 'Braveheart [HDRip][CD2].avi' -> ('braveheart', '')."""
    stem = os.path.splitext(filename)[0]
    return film_key(PART.sub(" ", stem) + ".x") if PART.search(stem) else None


def quality_of(name):
    """(resolution, efficient codec) from a file name. Resolution 0 = unknown. HEVC/x265 and AV1 count as efficient."""
    m = re.search(r"(2160p|4k|uhd|1080[pi]|1080|720p|720|576p|480p|360p)", name, re.I)
    res = {"2160p": 2160, "4k": 2160, "uhd": 2160, "1080p": 1080, "1080i": 1080, "1080": 1080, "720p": 720, "720": 720, "576p": 576, "480p": 480, "360p": 360}[m.group(1).lower()] if m else 0
    return res, bool(re.search(r"x265|hevc|h\.?265|\bav1\b", name, re.I))


def source_of(name):
    """Where the video came from (Sonarr/Radarr vocabulary): 4 BluRay or remux, 3 WEB-DL (or plain WEB), 2 WEBRip or unknown,
    1 TV capture or DVD, 0 camera, telesync, screener or workprint."""
    n = name.lower().replace(".", " ").replace("_", " ").replace("-", " ")
    if re.search(r"\b(cam|camrip|hdcam|telesync|ts|hdts|telecine|tc|workprint|wp|dvdscr|screener|scr|r5)\b", n):
        return 0
    if re.search(r"\bweb ?rip\b", n):
        return 2
    if re.search(r"\b(bluray|blu ray|bdrip|brrip|bdremux|remux)\b", n):
        return 4
    if re.search(r"\b(web dl|webdl|web|amzn|nf|dsnp|atvp|hmax|max|pcok|stan|itunes)\b", n):
        return 3
    if re.search(r"\b(hdtv|pdtv|dsr|dsrip|dvbrip|sdtv|tvrip|dvdrip|hdrip|dvd)\b", n):
        return 1
    return 2


def is_fixed(name):
    """PROPER / REPACK / RERIP: a corrected release of the same thing."""
    return bool(re.search(r"\b(proper|repack|rerip)\b", name.lower().replace(".", " ").replace("_", " ").replace("-", " ")))


def keep_score(item, rank):
    """Higher = better copy to keep. rank = {"good": [resolutions equally good], "source": bool, "hevc": bool, "size": "smaller"|"larger"}.
    Order: a good resolution beats any other, then higher resolution; efficient codec (if wanted); better source (if wanted);
    a PROPER/REPACK over the original; then file size."""
    name = os.path.basename(item["path"])
    res, hevc = quality_of(name)
    tier = 10000 if res in rank["good"] else (res if res else 600)  # unknown resolution sits between 720p and 480p
    source = source_of(name) if rank.get("source") else 0
    return (tier, hevc if rank["hevc"] else 0, source, is_fixed(name), -item["size"] if rank["size"] == "smaller" else item["size"])


def film_key(filename):
    """Same film = same title and year. 'Bad.Boys.II.2003.1080p.mp4' -> ('bad boys ii', '2003'); parts (CD1, part 2) -> None."""
    stem = os.path.splitext(filename)[0]
    if PART.search(stem):
        return None
    years = list(re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", stem))
    year = years[-1].group(1) if years else ""
    head = stem[:years[-1].start()] if years else TAIL.sub("", stem)
    title = re.sub(r"[^a-z0-9]+", " ", head.lower().replace("&", " and ")).strip()
    return (title, year) if title else None


def title_of(name):
    """'Movie.Name.2019.720p.x264' -> ('Movie Name', '2019'). Folder names that are already clean stay as they are."""
    year = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", name[1:])
    clean = name[:1] + TAIL.sub("", name[1:])
    if " " not in clean:
        clean = clean.replace(".", " ").replace("_", " ")
    return clean.strip(" .-_([") or name, year.group(1) if year else ""


# --- settings (CONFIG/settings.json) ---------------------------------------
CATEGORIES = ("junk", "image", "sample", "folder", "extra", "other")  # "dup" and "parts" are never low risk
_UNUSED = ()  # "dup" is never low risk
# Downloads: each rule has its own switch and limits. Only a rule listed here can ever act on its own.
DL_RULES = {"stalled": {"on": True, "strikes": 3, "hours": 24}, "metadata": {"on": True, "strikes": 3, "hours": 24},
            "failed": {"on": True, "strikes": 3, "hours": 24}, "slow": {"on": False, "strikes": 3, "kbps": 100}, "seeding": {"on": False}}
DL_LIMITS = {"strikes": (3, 100), "hours": (1, 720), "kbps": (1, 1000000)}
DEFAULTS = {
    "low": {"junk": True, "image": True, "sample": True, "folder": True, "extra": False, "other": False},
    "extensions": sorted(JUNK_EXT),   # file types counted as junk
    "keep": [],                       # names containing any of these are never listed
    "schedule": {"on": False, "every": "weekly", "day": 6, "time": "05:00"},
    "purgeDays": 0,                   # delete from junk after N days; 0 = never
    "limit": 2000,                    # a scheduled run stops if it would move more than this
    "plexTrash": True,                # after the rescan, empty Plex's trash so replaced and removed files stop showing as Unavailable
    "plexAuto": True,                 # tell Plex to rescan after the cleaner changes files (when Plex is set up)
    "audioDefault": False,            # set the default audio track by original language, as a step of the scheduled clean
    "audioPreferred": "eng",          # the language that plays, except for titles made in a language of the next list
    "audioKeep": ["spa"],             # ... those keep their original audio
    "seerrRetry": {"on": True, "time": "08:00"},  # once a day, send again the requests Seerr marked FAILED (when Seerr is set up)
    "dupGood": [720, 1080],           # which duplicate to suggest keeping: these resolutions are equally good
    "dupSource": True,                # ... then the better source: BluRay and WEB-DL over an HDTV capture (after the encoding)
    "dupHevc": True,                  # ... then prefer the HEVC (x265) encoding
    "dupSize": "smaller",             # ... then keep the smaller or the larger file
    "dlAuto": False,                  # fix download problems without being asked
    "dlEvery": 10,                    # minutes between checks of the downloads
    "dlPrivate": False,               # the automation may also remove private torrents
    "dlRules": DL_RULES,
}
LOCK = threading.RLock()


def same_address(a, b):
    """Whether two addresses lead to the same place: case of scheme and host, a default port and trailing slashes do not count."""
    def parts(url):
        url = url.strip().rstrip("/")
        try:
            u = urllib.parse.urlsplit(url)
            port = None if u.port == {"http": 80, "https": 443}.get(u.scheme) else u.port
        except ValueError:
            return url
        return u.scheme, u.netloc.rpartition("@")[0], u.hostname, port, u.path.rstrip("/"), u.query, u.fragment
    return parts(a) == parts(b)


def saved_secrets():
    try:
        with open(os.path.join(CONFIG, "secrets.json"), encoding="utf-8") as f:
            return {k: str(v) for k, v in json.load(f).items() if k in SECRET_ENV}
    except (OSError, ValueError, AttributeError):
        return {}


def secret(name, have=None):
    """A connection value: the one saved in Settings wins, else the environment variable.
    A key or token from the environment counts only while the address in use is the environment's one."""
    have = saved_secrets() if have is None else have
    value = have.get(name) or ""
    if not value:
        value = os.environ.get(SECRET_ENV[name], "")
        if value and name in KEY_URL:
            url_name = KEY_URL[name]
            env_url = os.environ.get(SECRET_ENV[url_name], "")
            if not env_url or not same_address(secret(url_name, have), env_url):
                return ""
    return value.rstrip("/") if name.endswith("Url") else value


def address_and_key(url_name, key_name):
    """Both from one reading of the file, so a save in between never pairs an old key with a new address."""
    have = saved_secrets()
    return secret(url_name, have), secret(key_name, have)


def save_secrets(raw):
    """Keep what the page sent. A blank key means 'leave it as it is', unless the address changes: then the saved key is
    dropped. 'clear' lists the ones to forget. Nothing is logged."""
    have = saved_secrets()
    before = {name: secret(name, have) for name in SECRET_ENV}
    errors = []
    for name in SECRET_ENV:
        if name in (raw.get("clear") or []):
            have.pop(name, None)
            continue
        value = str(raw.get(name) or "")
        if name != "qbitPassword":   # a password may start or end with a space
            value = value.strip()
        if not value.strip():
            continue
        if name.endswith("Url") and not re.match(r"^https?://[^\s/]+(:\d{1,5})?(/\S*)?$", value):
            errors.append("%s address must look like http://192.168.1.20:5055" % SERVICE[name])
        elif not name.endswith("Url") and (len(value) > 300 or (not name.startswith("qbit") and re.search(r"\s", value))):
            errors.append("That key has spaces or is too long")
        else:
            have[name] = value.rstrip("/") if name.endswith("Url") else value
    if errors:
        return {"done": 0, "errors": errors[:1]}
    notes = []
    for key_name, url_name in KEY_URL.items():
        typed = str(raw.get(key_name) or "").strip() and key_name not in (raw.get("clear") or [])
        moved = before[url_name] and not same_address(before[url_name], secret(url_name, have))
        if typed or not moved:
            continue
        have.pop(key_name, None)
        if before[key_name] and not secret(key_name, have) and key_name not in (raw.get("clear") or []):
            notes.append("The %s address changed: enter the %s again" % (SERVICE[url_name], {"plexToken": "token", "qbitPassword": "password"}.get(key_name, "API key")))
    os.makedirs(CONFIG, exist_ok=True)
    path = os.path.join(CONFIG, "secrets.json")
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(have, f)
    os.replace(path + ".tmp", path)
    os.chmod(path, 0o600)
    SEERR_COUNT.clear()
    log.info("connection settings saved (%s)", ", ".join(sorted(have)) or "none")
    return {"done": 1, "errors": [], **({"note": ". ".join(notes)} if notes else {})}


def connections():
    """What the page may know: addresses and whether a key exists, never the keys."""
    return {"seerrUrl": secret("seerrUrl"), "seerrSet": bool(secret("seerrUrl") and secret("seerrKey")),
            "plexUrl": secret("plexUrl"), "plexSet": bool(secret("plexUrl") and secret("plexToken")),
            "sonarrUrl": secret("sonarrUrl"), "sonarrSet": bool(secret("sonarrUrl") and secret("sonarrKey")),
            "radarrUrl": secret("radarrUrl"), "radarrSet": bool(secret("radarrUrl") and secret("radarrKey")),
            "qbitUrl": secret("qbitUrl"), "qbitSet": bool(secret("qbitUrl") and secret("qbitPassword")), "qbitUserSet": bool(secret("qbitUser"))}


def read_json(name, default):
    try:
        with open(os.path.join(CONFIG, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(name, value):
    os.makedirs(CONFIG, exist_ok=True)
    path = os.path.join(CONFIG, name)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1)
    os.replace(path + ".tmp", path)


def clean_settings(raw):
    """Accept only well-formed values. Videos and subtitles can never become a junk type."""
    s = json.loads(json.dumps(DEFAULTS))
    for key in CATEGORIES:
        s["low"][key] = bool(raw.get("low", {}).get(key, s["low"][key]))
    if isinstance(raw.get("extensions"), list):
        found = set()
        for e in raw["extensions"]:
            e = "." + str(e).strip().lower().lstrip(".*")
            if re.match(r"^\.[a-z0-9_]{1,10}$", e) and e not in VIDEO and e not in SUBS:
                found.add(e)
        s["extensions"] = sorted(found)
    if isinstance(raw.get("keep"), list):
        s["keep"] = [str(k).strip() for k in raw["keep"] if str(k).strip()][:50]
    plan = raw.get("schedule", {})
    s["schedule"]["on"] = bool(plan.get("on"))
    if plan.get("every") in ("daily", "weekly"):
        s["schedule"]["every"] = plan["every"]
    if str(plan.get("day")) in [str(d) for d in range(7)]:
        s["schedule"]["day"] = int(plan["day"])
    if re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(plan.get("time"))):
        s["schedule"]["time"] = plan["time"]
    for key, top in (("purgeDays", 3650), ("limit", 100000)):
        try:
            s[key] = max(0, min(top, int(raw.get(key, s[key]))))
        except (TypeError, ValueError):
            pass
    if isinstance(raw.get("dupGood"), list):
        s["dupGood"] = sorted({int(r) for r in raw["dupGood"] if str(r).isdigit() and int(r) in (2160, 1080, 720, 480, 360)}, reverse=True)
    if "plexTrash" in raw:
        s["plexTrash"] = bool(raw["plexTrash"])
    if "plexAuto" in raw:
        s["plexAuto"] = bool(raw["plexAuto"])
    if "audioDefault" in raw:
        s["audioDefault"] = bool(raw["audioDefault"])
    if isinstance(raw.get("audioPreferred"), str) and raw["audioPreferred"] in LANGUAGES:
        s["audioPreferred"] = raw["audioPreferred"]
    if isinstance(raw.get("audioKeep"), list):
        s["audioKeep"] = list(dict.fromkeys(c for c in raw["audioKeep"] if isinstance(c, str) and c in LANGUAGES))
    retry = raw.get("seerrRetry")
    if isinstance(retry, dict):
        s["seerrRetry"]["on"] = bool(retry.get("on"))
        if re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(retry.get("time"))):
            s["seerrRetry"]["time"] = retry["time"]
    if "dupSource" in raw:
        s["dupSource"] = bool(raw["dupSource"])
    if "dupHevc" in raw:
        s["dupHevc"] = bool(raw["dupHevc"])
    if raw.get("dupSize") in ("smaller", "larger"):
        s["dupSize"] = raw["dupSize"]
    def whole(value, low, top, other):
        try:
            return max(low, min(top, int(value)))
        except (TypeError, ValueError, OverflowError):
            return other
    for key in ("dlAuto", "dlPrivate"):   # only a real true switches on something that removes
        if key in raw:
            s[key] = raw[key] is True
    s["dlEvery"] = whole(raw.get("dlEvery"), 5, 1440, s["dlEvery"])
    typed = raw.get("dlRules") if isinstance(raw.get("dlRules"), dict) else {}
    for name, rule in s["dlRules"].items():
        given = typed.get(name) if isinstance(typed.get(name), dict) else {}
        if "on" in given:
            rule["on"] = given["on"] is True
        for field, (low, top) in DL_LIMITS.items():
            if field in rule:
                rule[field] = whole(given.get(field), low, top, rule[field])
    return s


def settings():
    return clean_settings(read_json("settings.json", DEFAULTS))


def next_run(plan, after):
    """First scheduled moment strictly later than 'after' (a datetime)."""
    hour, minute = map(int, plan["time"].split(":"))
    moment = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    while moment <= after or (plan["every"] == "weekly" and moment.weekday() != plan["day"]):
        moment += datetime.timedelta(days=1)
    return moment


def low_risk_plan(s):
    """What a clean run would move to junk: {library: [paths]}, from the saved settings 's'."""
    plan = {}
    for library in LIBRARIES:
        items = scan(library)
        dups = {i["path"] for i in items if i["cat"] == "dup"}
        plan[library] = [i["path"] for i in items if s["low"].get(i["cat"]) and i["path"] not in dups]
    return plan


def clean_preview():
    """Read-only: what 'Run low-risk clean now' would do with the saved settings. 'moves' go to junk and can be restored; 'deletes' are files
    already in junk for longer than the purge days, which the same run erases for good (the test is the one delete_junk uses)."""
    with LOCK:
        s = settings()
        total = sum(map(len, low_risk_plan(s).values()))
        over = total > s["limit"]
        gone = junk_older_than(s["purgeDays"]) if s["purgeDays"] else []
        return {"moves": 0 if over else total, "overLimit": total if over else 0, "limit": s["limit"], "purgeDays": s["purgeDays"],
                "deletes": len(gone), "deleteSize": sum(i["size"] for i in gone)}


STALE_NOTE = "More files are now due for deletion than the dialog showed. Open Clean now again."


def run_auto(how, expect_deletes=None):
    """Move everything low risk to junk, then purge old junk if asked. Returns the log entry.
    expect_deletes: what the Clean now dialog said it would erase. If more is due now, the whole run is skipped (stale)."""
    with LOCK:
        s = settings()
        entry = {"when": datetime.datetime.now().strftime("%d %b %Y %H:%M"), "how": how, "moved": 0, "deleted": 0, "note": ""}
        if READ_ONLY:
            entry["note"] = "preview mode: nothing was changed"
            return entry
        try:
            ignored_book()
        except DlError as e:   # what is kept is not known: nothing is moved or deleted
            entry["note"] = "stopped: %s" % e
            write_json("runs.json", [entry] + read_json("runs.json", [])[:19])
            return entry
        now = time.time()  # one cutoff for the check and the purge
        if how == "run now" and expect_deletes is not None and s["purgeDays"] and len(junk_older_than(s["purgeDays"], now)) > expect_deletes:
            entry["note"], entry["stale"] = STALE_NOTE, True
            log.info("clean now refused: more files due for deletion than the dialog showed (%d)", expect_deletes)
            return entry
        plan = low_risk_plan(s)
        total = sum(map(len, plan.values()))
        if total > s["limit"]:
            entry["note"] = "stopped: %d files is over the limit of %d. Check the list by hand." % (total, s["limit"])
        else:
            for library, paths in plan.items():
                if paths:
                    result = quarantine(library, paths)
                    entry["moved"] += result["done"]
                    entry["note"] = entry["note"] or "; ".join(result["errors"][:2])
        if s["purgeDays"]:
            entry["deleted"] = delete_junk(s["purgeDays"], now)["done"]
        write_json("runs.json", [entry] + read_json("runs.json", [])[:19])
        return entry


def daily_purge(done):
    """Once a day, with the scheduled clean on or off: erase what has been in Junk longer than the purge days.
    'done' is the day of the last look; returns today."""
    today = datetime.date.today()
    if done != today:
        done = today  # recorded first: a failure waits for tomorrow, and never holds up the scheduled clean
        try:
            days = settings()["purgeDays"]
            if days and not READ_ONLY:
                with LOCK:
                    delete_junk(days)
        except Exception:
            log.exception("daily purge problem")
    return done


def scheduler():
    due, seen, purged = None, None, None
    while True:
        try:
            purged = daily_purge(purged)
            plan = settings()["schedule"]
            if plan != seen:  # new or changed: wait for the next occurrence, do not run at once
                seen, due = plan, next_run(plan, datetime.datetime.now())
            if plan["on"] and datetime.datetime.now() >= due:
                due = next_run(plan, datetime.datetime.now())
                log.info("scheduled run: %s", json.dumps(run_auto("schedule")))
                if settings()["audioDefault"]:  # one more step of the same run, in its own thread (a first pass takes hours)
                    log.info("scheduled audio tracks: %s", json.dumps(start_audio("run", "schedule")))
        except Exception as e:  # keep the scheduler alive whatever happens
            log.exception("scheduler problem")
        time.sleep(30)


# --- Seerr: send failed requests again (optional) ---------------------------------
RETRY_LOCK = threading.Lock()


def seerr_api(method, path, url=None, key=None, timeout=90):
    if not url:
        url, key = address_and_key("seerrUrl", "seerrKey")
    request = urllib.request.Request(url + "/api/v1" + path, method=method, data=b"{}" if method == "POST" else None,
                                     headers={"X-Api-Key": key, "Accept": "application/json",
                                              "Content-Type": "application/json", "User-Agent": "media-cleaner/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(5 * MB) or b"{}")


def seerr_error_text(e, who="Seerr"):
    """Plain English for a failed call to Seerr (or Sonarr, Radarr): never the raw operating-system or Python text."""
    if isinstance(e, urllib.error.HTTPError):
        return "%s refused the key (%s)" % (who, e.code) if e.code in (401, 403) else "%s said %s" % (who, e.code)
    reason = getattr(e, "reason", e)
    if isinstance(e, TimeoutError) or isinstance(reason, TimeoutError) or "timed out" in str(reason):
        return "%s took too long to answer" % who
    return "%s did not answer (is it running? check the address)" % who


def typed_or_saved(body, url_name, key_name, label, word="key"):
    """The address and key to test: what is typed in the boxes, else what is saved. Returns (url, key, error)."""
    url = str(body.get(url_name) or "").strip().rstrip("/") or secret(url_name)
    key = str(body.get(key_name) or "").strip()
    if not key and same_address(url, secret(url_name)):  # a saved key is only ever sent to the address it was saved with
        key = secret(key_name)
    if not re.match(r"^https?://[^\s/]+(:\d{1,5})?(/\S*)?$", url):
        return "", "", "%s address must look like http://192.168.1.20:5055" % label
    if not key:
        return "", "", ("Type the %s %s too: the saved one is only sent to the saved address" if secret(key_name) else "%s %s is empty") % (label, word)
    return url, key, ""


def test_seerr(body):
    url, key, error = typed_or_saved(body, "seerrUrl", "seerrKey", "Seerr")
    if error:
        return {"done": 0, "errors": [error]}
    try:
        who = seerr_api("GET", "/auth/me", url, key)
        failed = len(seerr_api("GET", "/request?filter=failed&take=50", url, key).get("results", []))
        return {"done": 1, "errors": [], "who": who.get("displayName") or who.get("email") or "ok", "failed": failed}
    except Exception as e:
        return {"done": 0, "errors": [seerr_error_text(e)]}


def test_plex(body):
    url, token, error = typed_or_saved(body, "plexUrl", "plexToken", "Plex")
    if error:
        return {"done": 0, "errors": [error]}
    try:
        data = json.loads(fetch(url + "/library/sections", headers={"Accept": "application/json", "X-Plex-Token": token}))
        return {"done": 1, "errors": [], "libraries": len(data["MediaContainer"].get("Directory", []))}
    except urllib.error.HTTPError as e:
        return {"done": 0, "errors": ["Plex answered, but refused the token (%s)" % e.code if e.code in (401, 403) else "Plex answered with an error (%s)" % e.code]}
    except Exception as e:
        return {"done": 0, "errors": ["Plex did not answer: %s" % getattr(e, "reason", e)]}


def seerr_failed_page(timeout=90):
    """(rows, total): the failed requests Seerr lists (50 at most) and how many there are in all. Also refreshes the badge count."""
    data = seerr_api("GET", "/request?filter=failed&take=50&sort=added", timeout=timeout)
    rows = [r for r in data.get("results", []) if isinstance(r, dict)]
    total = (data.get("pageInfo") or {}).get("results")
    total = total if isinstance(total, int) and not isinstance(total, bool) and total >= len(rows) else len(rows)
    SEERR_COUNT["v"] = (secret("seerrUrl"), time.time(), total)
    return rows, total


def seerr_failed():
    return seerr_failed_page()[0]


def retry_failed(how, only=None):
    """Ask Seerr to send each FAILED request again (or only request `only`). It never creates, approves, declines or deletes anything."""
    entry = {"when": datetime.datetime.now().strftime("%d %b %Y %H:%M"), "how": how, "found": 0, "retried": 0, "stillFailed": 0, "note": ""}
    if not (secret("seerrUrl") and secret("seerrKey")):
        entry["note"] = "Seerr is not set up (Settings > Connections)"
        return entry
    if READ_ONLY:
        entry["note"] = "preview mode: nothing was changed"
        return entry
    if not RETRY_LOCK.acquire(blocking=False):
        entry["note"] = "a retry is already running"
        return entry
    reached = False
    try:
        failed = seerr_failed()
        reached = True
        if only is not None:
            failed = [r for r in failed if r.get("id") == only]
            if not failed:
                entry["note"] = "That request is not in the failed list"
                return entry
            entry["how"] = "%s (request #%d)" % (how, only)
        entry["found"] = len(failed)
        problems = []
        for r in failed:
            try:
                seerr_api("POST", "/request/%d/retry" % int(r["id"]))
                entry["retried"] += 1
            except Exception as e:
                problems.append("#%s: %s" % (r.get("id"), seerr_error_text(e)))
            time.sleep(1)
        if failed:
            time.sleep(5)
            entry["stillFailed"] = seerr_failed_page()[1]
        entry["note"] = "; ".join(problems[:2])
    except Exception as e:
        entry["note"] = seerr_error_text(e)
        log.warning("seerr retry: %s", entry["note"])
        SEERR_COUNT.clear()
        if not reached:
            return entry   # Seerr was never reached: no history row that reads "0 found, 0 sent again"
    finally:
        RETRY_LOCK.release()
    write_json("seerr-retry.json", [entry] + read_json("seerr-retry.json", [])[:19])
    return entry


# --- the failed requests, for the Requests page ---------------------------------------
TITLES = {}        # (type, tmdb id) -> (when, title, year): a title never changes, kept 10 minutes
SEERR_COUNT = {}   # {"v": (url, at, value)}, swapped by one assignment: how many requests are failed, kept 60 seconds


def within(seconds, fn):
    """Run fn() and give up after `seconds`: returns (done, value). A stuck Seerr must never hold a page."""
    box = []
    def run():
        try:
            box.append(fn())
        except Exception as e:
            box.append(e)
    worker = threading.Thread(target=run, daemon=True); worker.start(); worker.join(seconds)
    return (True, box[0]) if box and not isinstance(box[0], Exception) else (False, box[0] if box else None)


def seerr_title(kind, tmdb, timeout):
    """(title, year) of a movie or show from Seerr; "TMDB <id>" when it cannot be found."""
    hit = TITLES.get((kind, tmdb))
    if hit and time.time() - hit[0] < 600:
        return hit[1], hit[2]
    try:
        info = seerr_api("GET", "/%s/%s" % ("tv" if kind == "tv" else "movie", int(tmdb)), timeout=timeout)
        title = info.get("name" if kind == "tv" else "title") or ""
        year = str(info.get("firstAirDate" if kind == "tv" else "releaseDate") or "")[:4]
        if title:
            TITLES[(kind, tmdb)] = (time.time(), title, year)
            return title, year
    except Exception as e:
        log.info("seerr title lookup %s %s: %s", kind, tmdb, getattr(e, "reason", e))
    return "TMDB %s" % tmdb, ""


def seerr_requests_view():
    """What the Requests page shows: failed requests (newest first), the last runs, the next run. Always an answer."""
    plan = settings()["seerrRetry"]
    is_set = bool(secret("seerrUrl") and secret("seerrKey"))
    view = {"set": is_set, "on": plan["on"], "failed": [], "error": "", "history": read_json("seerr-retry.json", [])[:20],
            "next": next_run({"every": "daily", "day": 0, "time": plan["time"]}, datetime.datetime.now()).strftime("%a %d %b, %H:%M") if is_set and plan["on"] else ""}
    if not is_set:
        return view
    try:
        rows, total = seerr_failed_page(timeout=5)
    except Exception as e:
        view["error"] = seerr_error_text(e)
        return view
    if total > min(len(rows), 50):
        view["total"] = total
    deadline = time.time() + 8   # titles get 8 s from here, on top of the list call
    rows = [r for r in rows if isinstance(r, dict)]
    rows = sorted(rows, key=lambda r: (str(r.get("createdAt") or ""), r.get("id") or 0), reverse=True)[:50]
    kinds = [("tv" if (r.get("type") or (r.get("media") or {}).get("mediaType")) == "tv" else "movie", (r.get("media") or {}).get("tmdbId")) for r in rows]
    titles = {}
    pool = ThreadPoolExecutor(8)
    try:
        futures = {k: pool.submit(seerr_title, k[0], k[1], 4) for k in set(kinds) if k[1] is not None}
        wait(list(futures.values()), timeout=max(0, deadline - time.time()))
        for k, f in futures.items():
            if f.done() and not f.exception():
                titles[k] = f.result()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    for r, k in zip(rows, kinds):
        who = r.get("requestedBy") or {}
        title, year = titles.get(k) or ("TMDB %s" % k[1] if k[1] is not None else "Request %s" % r.get("id"), "")
        view["failed"].append({"id": r.get("id"), "title": title, "year": year, "type": k[0], "created": str(r.get("createdAt") or ""),
                               "requestedBy": who.get("displayName") or who.get("username") or who.get("plexUsername") or ""})
    return view


def seerr_failed_count():
    """How many requests Seerr marks failed, kept 60 s; None when Seerr is not set up or does not answer within 3 s."""
    url = secret("seerrUrl")
    if not (url and secret("seerrKey")):
        return None
    hit = SEERR_COUNT.get("v")   # one snapshot: a retry may clear the cache at any moment
    if hit and hit[0] == url and time.time() - hit[1] < 60:
        return hit[2]
    done, count = within(3, lambda: seerr_failed_page(timeout=3)[1])
    fresh = (url, time.time(), count if done else None)
    SEERR_COUNT["v"] = fresh
    return fresh[2]


def seerr_scheduler():
    due, seen = None, None
    while True:
        try:
            plan = settings()["seerrRetry"]
            daily = {"every": "daily", "day": 0, "time": plan["time"]}
            if plan != seen:  # new or changed: wait for the next occurrence, do not run at once
                seen, due = plan, next_run(daily, datetime.datetime.now())
            if plan["on"] and datetime.datetime.now() >= due:
                due = next_run(daily, datetime.datetime.now())
                if secret("seerrUrl") and secret("seerrKey"):
                    log.info("seerr retry: %s", json.dumps(retry_failed("schedule")))
        except Exception:
            log.exception("seerr scheduler problem")
        time.sleep(30)


# --- logs: one file per day in CONFIG/logs, kept for 14 days -------------------
log = logging.getLogger("cleaner")
LOG_DIR = os.path.join(CONFIG, "logs")
LOG_DAYS = 14


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    for handler in (logging.handlers.TimedRotatingFileHandler(os.path.join(LOG_DIR, "cleaner.log"), when="midnight", backupCount=LOG_DAYS, encoding="utf-8"),
                    logging.StreamHandler()):
        handler.setFormatter(fmt)
        log.addHandler(handler)
    log.setLevel(logging.INFO)


def read_log(lines=200):
    """The last N lines: today's log, then older days (cleaner.log.YYYY-MM-DD) when today is short."""
    try:
        names = os.listdir(LOG_DIR)
    except OSError:
        return ""
    ordered = sorted(n for n in names if n.startswith("cleaner.log.")) + (["cleaner.log"] if "cleaner.log" in names else [])  # oldest first
    out = []
    for name in reversed(ordered):
        try:
            with open(os.path.join(LOG_DIR, name), encoding="utf-8", errors="replace") as f:
                out = f.read().splitlines() + out
        except OSError:
            continue
        if len(out) >= lines:
            break
    return "\n".join(out[-lines:])


def scan(library):
    """Return the files worth looking at, each with a category. The settings decide which are low risk."""
    root = os.path.join(DATA, LIBRARIES[library])
    found, episodes, holds_files, films, parts = [], {}, set(), {}, {}
    prefs = settings()
    junk_ext, keep = set(prefs["extensions"]), [k.lower() for k in prefs["keep"]]
    ignored = read_json("ignored.json", {})
    for folder, dirs, files in os.walk(root, topdown=False):
        video_stems = {os.path.splitext(f)[0].lower() for f in files if os.path.splitext(f)[1].lower() in VIDEO}
        videos_here = []
        parts_dir = [] if folder == root else os.path.relpath(folder, root).split(os.sep)
        if files or any(os.path.join(folder, d) in holds_files or os.path.islink(os.path.join(folder, d)) for d in dirs):
            holds_files.add(folder)
        elif folder != root and os.path.relpath(folder, DATA).replace(os.sep, "/") not in ignored:
            if not dirs:  # truly empty (parents of empty folders disappear when the last one is cleaned)
                title, year = title_of(parts_dir[0])
                found.append({"path": os.path.relpath(folder, DATA).replace(os.sep, "/"), "group": title, "year": year,
                              "folder": parts_dir[0], "name": "/".join(parts_dir[1:]) or parts_dir[0], "size": 0, "cat": "folder"})
        for name in files:
            path = os.path.join(folder, name)
            if os.path.islink(path) or name.startswith(AUDIO_TMP):
                continue
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            stem, ext = os.path.splitext(name)
            ext = ext.lower()
            top = parts_dir[0] if parts_dir else stem
            title, year = title_of(top)
            item = {"path": os.path.relpath(path, DATA).replace(os.sep, "/"), "group": title, "year": year,
                    "folder": parts_dir[0] if parts_dir else "", "name": "/".join(parts_dir[1:] + [name]), "size": size}
            if item["path"] in ignored:
                continue
            cat = None
            if name.lower() in JUNK_NAMES or ext in junk_ext:
                cat = "junk"
            elif ext in IMAGES:
                base = stem.lower()
                if not (PLEX_ART.match(stem) or any(base == v or base.startswith(v + "-") for v in video_stems)):
                    cat = "image"
            elif ext in VIDEO:
                if SAMPLE.search(stem) and size < 300 * MB:
                    cat = "sample"
                elif size < 50 * MB:
                    cat = "extra"
                else:
                    videos_here.append(item)
                    hit = EPISODE.search(name)
                    if library == "tv" and hit:
                        episodes.setdefault((title.lower(), hit.group(1).upper()), []).append(item)
                    if library == "movies":
                        key = film_key(name)
                        if key:
                            films.setdefault(key, []).append(item)
                        elif part_key(name):
                            parts.setdefault((os.path.dirname(path), part_key(name)), []).append(item)
            elif ext not in SUBS:
                cat = "other"
            if cat:
                found.append(dict(item, cat=cat))
    pairs = [(k[1], v) for k, v in episodes.items()] + [("same film", v) for v in films.values()]
    for code, group_items in pairs:
        if len(group_items) > 1:
            name = min((v["group"] for v in group_items), key=len)  # copies in differently named folders still show as ONE title
            rank = {"good": prefs["dupGood"], "source": prefs["dupSource"], "hevc": prefs["dupHevc"], "size": prefs["dupSize"]}
            best = max(group_items, key=lambda v: keep_score(v, rank))
            found += [dict(v, cat="dup", group=name, dupkey=code, best=v is best) for v in group_items]
    for group_items in parts.values():
        if len(group_items) > 1:
            found += [dict(v, cat="parts") for v in group_items]
    found = [i for i in found if not any(k in i["path"].lower() for k in keep)]
    found.sort(key=lambda i: (i["group"].lower(), i["name"].lower()))
    return found


def inside(base, rel):
    """Join rel to base and refuse anything that would leave base."""
    path = os.path.realpath(os.path.join(base, rel))
    if not path.startswith(os.path.realpath(base) + os.sep):
        raise ValueError("path outside the library: %s" % rel)
    return path


def quarantine(library, paths):
    allowed = {i["path"] for i in scan(library)}  # only what a fresh scan lists
    root = os.path.realpath(os.path.join(DATA, LIBRARIES[library]))
    moved, errors, stamps = 0, [], read_json("junked.json", {})
    for rel in paths:
        if rel not in allowed:
            errors.append(rel + ": not in the current scan")
            continue
        try:
            source, target = inside(DATA, rel), inside(JUNK, rel)
            if os.path.exists(target):
                raise OSError("already in junk")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.rename(source, target)
            moved += 1
            stamps[rel] = time.time()  # for "delete from junk after N days"
            prune(os.path.dirname(source), root)
        except (OSError, ValueError) as e:
            errors.append("%s: %s" % (rel, e))
    if moved:
        try:
            write_json("junked.json", stamps)
        except OSError as e:
            errors.append("files moved, but the config folder is not writable: %s" % e)
    log.info("clean %s: %d moved to junk, %d problems %s", library, moved, len(errors), errors[:3])
    return {"done": moved, "errors": errors[:20]}


def prune(folder, stop):
    """Remove folders left empty, never the library folder itself."""
    while folder != stop and folder.startswith(stop + os.sep):
        try:
            os.rmdir(folder)
        except OSError:
            return
        folder = os.path.dirname(folder)


def junk_stamp(stamp):
    """The moment a file went to junk, from its junked.json stamp: epoch seconds as an int; 0 when there is no usable stamp (junk made by an older version, or a stamp that is not a number)."""
    try:
        t = int(float(stamp))
        if t <= 0:
            return 1  # a numeric stamp of 0 or less is the earliest moment: due now (the purge deletes it at once), never a promise of more time
        datetime.date.fromtimestamp(t)  # rejects values no date can hold
        return t
    except (TypeError, ValueError, OverflowError, OSError):
        return 0


def junk_item(path, lib, parts, size, ts, source, empty=False):
    """One row of the Junk page. 'parts' is the path inside the library; 'from' says who put it there."""
    top = parts[0] if len(parts) > 1 or empty else os.path.splitext(parts[0])[0]
    title, year = title_of(top)
    return {"path": path, "lib": lib, "group": title, "year": year, "folder": parts[0] if len(parts) > 1 else "",
            "name": "/".join(parts[1:]) or parts[0], "size": size, "cat": "junked", "from": source,
            "junked": datetime.date.fromtimestamp(ts).isoformat() if ts else "", "junkedTs": ts}   # junked: the day (shown in the drawer); junkedTs: the exact stamp, the page counts the days left from it


def junk_list():
    items, stamps = [], read_json("junked.json", {})
    if not isinstance(stamps, dict):
        stamps = {}
    for folder, dirs, files in os.walk(JUNK):
        names = files if files or dirs or folder == JUNK else [""]  # "" = an empty folder that was cleaned
        for name in names:
            path = os.path.join(folder, name) if name else folder
            rel = os.path.relpath(path, JUNK).replace(os.sep, "/")
            lib = next((k for k, v in LIBRARIES.items() if rel.startswith(v + "/")), "tv")
            parts = rel[len(LIBRARIES[lib]) + 1:].split("/")
            items.append(junk_item(rel, lib, parts, os.path.getsize(path) if name else 0, junk_stamp(stamps.get(rel)), "cleaner", not name))
    return sorted(items, key=lambda i: i["path"].lower())


def arr_bin(source):
    """The folder of one arr's recycle bin, or None when it is a link (or sits behind one): a link could lead anywhere."""
    path = os.path.join(DATA, "_recycle", source)
    return path if os.path.realpath(path) == path else None


def bin_list():
    """The files in the recycle bins of Radarr and Sonarr. Links are not listed."""
    items = []
    for source, lib in ARR_BINS.items():
        base = arr_bin(source)
        for folder, _, files in os.walk(base) if base else ():
            for name in files:
                path = os.path.join(folder, name)
                if os.path.islink(path):
                    continue
                try:
                    info = os.stat(path)
                except OSError:  # the arr erased it while we looked
                    continue
                parts = os.path.relpath(path, base).replace(os.sep, "/").split("/")
                items.append(junk_item("_recycle/%s/%s" % (source, "/".join(parts)), lib, parts, info.st_size, junk_stamp(info.st_mtime), source))
    return sorted(items, key=lambda i: i["path"].lower())


def junk_place(path):
    """For a path on the Junk page: (the folder it is held in, the folder it goes back to, its path inside both)."""
    for source, lib in ARR_BINS.items():
        prefix = "_recycle/%s/" % source
        if path.startswith(prefix):
            held = arr_bin(source)
            if not held:
                raise ValueError("the recycle folder is a link, so it is left alone")
            return held, os.path.join(DATA, LIBRARIES[lib]), path[len(prefix):]
    return JUNK, DATA, path


def ignored_book():
    """CONFIG/ignored.json: what is kept. No file = nothing is. One that cannot be read raises, so it is never written over
    and nothing is removed on its own while it lasts."""
    try:
        with open(os.path.join(CONFIG, "ignored.json"), encoding="utf-8") as f:
            book = json.load(f)
        if isinstance(book, dict) and all(isinstance(v, dict) for v in book.values()):
            return book
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        pass
    raise DlError("the list of kept items (ignored.json) cannot be read: repair it in the settings folder")


def ignore(library, paths, undo=False):
    """Keep these as they are: they vanish from every list. Stored in CONFIG/ignored.json.
    Downloads are kept by dl_ignore (same file, lib "downloads") and stopped being ignored here."""
    with LOCK:
        book = ignored_book()
        if undo:
            gone = [p for p in paths if p in book]
            for p in gone:
                del book[p]
        elif library == "remove":   # titles the Remove page never offers
            listed = {"remove:" + i["id"]: i for i in remove_items()[0]}
            gone = [p for p in paths if p in listed]
            for p in gone:
                book[p] = {"lib": library, "group": listed[p]["title"], "name": remove_label(listed[p]), "cat": "other", "when": datetime.date.today().isoformat()}
        else:
            listed = {i["path"]: i for i in (scan(library) if library in LIBRARIES else [])}
            gone = [p for p in paths if p in listed]
            for p in gone:
                i = listed[p]
                book[p] = {"lib": library, "group": i["group"], "name": i["name"], "cat": i["cat"], "when": datetime.date.today().isoformat()}
        write_json("ignored.json", book)
    if library == "downloads":
        start_dl_check()
    log.info("%s: %d files", "stop ignoring" if undo else "ignore", len(gone))
    return {"done": len(gone), "errors": [] if len(gone) == len(paths) else ["%d not found" % (len(paths) - len(gone))]}


def version_info():
    def line(path):
        try:
            with open(path, encoding="utf-8") as f:
                return f.readline().strip()
        except OSError:
            return ""
    build, _, deployed = line(BUILD_FILE).partition(" ")
    return {"number": line(VERSION_FILE), "build": build, "deployed": deployed.strip()}


def everything():
    disk = shutil.disk_usage(DATA)
    began = time.time()
    data = {"tv": scan("tv"), "movies": scan("movies"), "junk": junk_list() + bin_list(),
            "disk": {"used": disk.used, "total": disk.total}, "readOnly": READ_ONLY,
            "settings": settings(), "runs": read_json("runs.json", [])[:5],
            "plex": {"set": bool(secret("plexUrl") and secret("plexToken"))}, "conn": connections(),
            "languages": {code: name for code, (name, _, _) in LANGUAGES.items()},
            "seerr": {"set": bool(secret("seerrUrl") and secret("seerrKey")), "last": (read_json("seerr-retry.json", [])[:1] or [None])[0],
                      "next": next_run({"every": "daily", "day": 0, "time": settings()["seerrRetry"]["time"]}, datetime.datetime.now()).strftime("%a %d %b, %H:%M") if settings()["seerrRetry"]["on"] else "",
                      "failed": seerr_failed_count()},
            "version": version_info(),
            "ignored": [dict(v, path=k) for k, v in sorted(read_json("ignored.json", {}).items())],
            "next": next_run(settings()["schedule"], datetime.datetime.now()).strftime("%a %d %b, %H:%M") if settings()["schedule"]["on"] else ""}
    log.info("scan: tv %d, movies %d, junk %d files in %.1f s", len(data["tv"]), len(data["movies"]), len(data["junk"]), time.time() - began)
    return data


# --- telling Plex (optional) ---------------------------------------------------
def plex_trash(url, keys, head):
    """When Plex has finished rescanning, empty the trash of those libraries: the entries of files that are gone
    (parts that were joined, copies that were cleaned) go, and nothing that still has a file on disk is touched."""
    time.sleep(5)
    for _ in range(120):  # up to 10 minutes of scanning
        try:
            acts = json.loads(fetch(url + "/activities", headers=head))["MediaContainer"].get("Activity", [])
        except Exception:
            break
        if not any(str(a.get("type", "")).startswith("library.update") for a in acts):
            break
        time.sleep(5)
    for key in keys:
        try:
            fetch("%s/library/sections/%s/emptyTrash" % (url, key), headers=head, method="PUT")
            log.info("plex trash emptied for library %s", key)
        except Exception as e:
            log.warning("plex empty trash failed for library %s: %s", key, str(e)[:160])


def plex_scan(library=None, trash=False):
    """Ask Plex to rescan its movie and/or show libraries. The token goes in a header and is never shown."""
    url, token = address_and_key("plexUrl", "plexToken")
    if not url or not token:
        return {"done": 0, "errors": ["Plex is not set up (Settings > Connections)"]}
    head = {"Accept": "application/json", "X-Plex-Token": token}
    try:
        sections = json.loads(fetch(url + "/library/sections", headers=head))["MediaContainer"].get("Directory", [])
        wanted = {"movies": ["movie"], "tv": ["show"], None: ["movie", "show"]}[library]
        count, clear = 0, []
        for s in sections:
            if s.get("type") in wanted:
                fetch("%s/library/sections/%s/refresh" % (url, s["key"]), headers=head)
                count += 1
                folder = os.path.join(DATA, LIBRARIES["movies" if s["type"] == "movie" else "tv"])
                if os.path.isdir(folder) and os.listdir(folder):  # never empty the trash when the library folder looks unmounted
                    clear.append(s["key"])
        if trash and clear:
            threading.Thread(target=plex_trash, args=(url, clear, head), daemon=True).start()
        log.info("plex rescan asked for %d libraries", count)
        return {"done": count, "errors": []}
    except Exception as e:
        log.warning("plex rescan failed: %s", str(e)[:200])
        return {"done": 0, "errors": ["Plex did not answer: %s" % str(e)[:120]]}


def tell_plex(library):
    """After a change: rescan in the background if the user wants that."""
    if secret("plexUrl") and secret("plexToken") and settings()["plexAuto"]:
        threading.Thread(target=plex_scan, args=(library, settings()["plexTrash"]), daemon=True).start()


# --- joining the parts of one film (needs ffmpeg) ---------------------------
JOBS = {}


def probe_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, timeout=120).stdout.strip()
    return float(out)


def stream_layout(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", path],
                         capture_output=True, text=True, timeout=120).stdout
    return sorted(line.strip() for line in out.splitlines() if line.strip())


def stream_totals(path):
    """{stream index: [kind, packets, payload bytes]} (reads the whole file, but does not decode it)."""
    totals = {}
    with subprocess.Popen(["ffprobe", "-v", "error", "-show_entries", "packet=codec_type,stream_index,size", "-of", "csv=p=0", path],
                          stdout=subprocess.PIPE, text=True) as run:
        for line in run.stdout:
            cell = line.strip().split(",")
            if len(cell) >= 3 and cell[1].isdigit() and cell[2].isdigit():
                entry = totals.setdefault(int(cell[1]), [cell[0], 0, 0])
                entry[1] += 1
                entry[2] += int(cell[2])
    return totals


def same_data(parts, joined):
    """Every stream must hold exactly the parts' bytes, and video exactly their frames. Other streams may differ by one
    packet per seam: two audio chunks can be merged into one there without losing a byte."""
    if not joined or any(set(p) != set(joined) for p in parts):
        return False
    for index, (kind, count, size) in joined.items():
        want_count = sum(p[index][1] for p in parts)
        if size != sum(p[index][2] for p in parts) or abs(count - want_count) > (0 if kind == "video" else len(parts) - 1):
            return False
    return True


def stream_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, timeout=120).stdout
    found = {}
    for line in out.splitlines():
        kind, _, value = line.partition(",")
        try:
            found.setdefault(kind, float(value))
        except ValueError:
            pass
    return found


def video_decodes(path, extra, seconds=10):
    """Decode a short stretch of the PICTURE only. (Old MP3 audio in AVI files reports harmless warnings even in the untouched parts.)"""
    run = subprocess.run(["ffmpeg", "-v", "error", "-an"] + extra + ["-i", path, "-t", str(seconds), "-f", "null", "-"],
                         capture_output=True, text=True, timeout=300)
    return run.returncode == 0 and not run.stderr.strip()


def check_joined(out, sources, lengths):
    """Does the new file really work?
    1. same streams as the parts, 2. not one packet lost or added in any stream, 3. picture and sound end together,
    4. the picture decodes cleanly at the start, at every seam and at the end."""
    if stream_layout(out) != stream_layout(sources[0]):
        raise RuntimeError("the joined file has different streams from the parts (audio or video lost): parts kept")
    if not same_data([stream_totals(s) for s in sources], stream_totals(out)):
        raise RuntimeError("the joined file does not hold exactly the parts' data (something was lost or added): parts kept")
    ends = stream_seconds(out)
    if "video" in ends and "audio" in ends and abs(ends["video"] - ends["audio"]) > 2:
        raise RuntimeError("picture and sound end %.1f s apart: parts kept" % abs(ends["video"] - ends["audio"]))
    if not video_decodes(out, []):
        raise RuntimeError("the start of the joined file does not play: parts kept")
    at = 0.0
    for i, length in enumerate(lengths[:-1], 1):
        at += length
        if not video_decodes(out, ["-ss", "%.2f" % max(0, at - 5)]):
            raise RuntimeError("the join between part %d and %d does not play: parts kept" % (i, i + 1))
    if not video_decodes(out, ["-sseof", "-12"]):
        raise RuntimeError("the end of the joined file does not play: parts kept")


def join_job(job, library, paths):
    try:
        listed = {i["path"]: i for i in scan(library) if i["cat"] == "parts"}
        items = [listed[p] for p in paths if p in listed]
        folders = {os.path.dirname(i["path"]) for i in items}
        titles = {(i["group"], i["year"]) for i in items}
        if len(items) != len(paths) or len(items) < 2 or len(folders) != 1 or len(titles) != 1:
            raise ValueError("choose the parts of ONE film from the same folder")
        items.sort(key=lambda i: part_number(os.path.basename(i["path"])))
        numbers = [part_number(os.path.basename(i["path"])) for i in items]
        if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            raise ValueError("a part is missing in the sequence %s" % numbers)
        title, year = titles.pop()
        year = year or (part_key(os.path.basename(items[0]["path"])) or ("", ""))[1]  # the year is often only in the file name
        folder = inside(DATA, folders.pop())
        ext = os.path.splitext(items[0]["path"])[1].lower()
        ext, fmt = (ext, {".avi": "avi", ".mp4": "mp4", ".m4v": "mp4", ".mkv": "matroska"}[ext]) if ext in (".avi", ".mp4", ".m4v", ".mkv") else (".mkv", "matroska")
        out = os.path.join(folder, "%s%s%s" % (title, " (%s)" % year if year else "", ext))  # same container as the parts: old DivX video is refused by MKV
        if os.path.exists(out):
            raise ValueError("%s already exists" % os.path.basename(out))
        sources = [inside(DATA, i["path"]) for i in items]
        layouts = [stream_layout(s) for s in sources]
        if any(l != layouts[0] for l in layouts):
            raise RuntimeError("the parts do not have the same streams (one has different or missing audio or video): nothing was changed")
        lengths = [probe_seconds(s) for s in sources]
        total = sum(lengths)
        listfile = os.path.join(CONFIG, "join-%s.txt" % job["id"])
        with open(listfile, "w", encoding="utf-8") as f:
            f.write("".join("file '%s'\n" % s.replace("'", "'\\''") for s in sources))
        tmp = out + ".part"
        job["msg"] = "joining %d parts" % len(sources)
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", listfile, "-map", "0", "-c", "copy",
                                 "-f", fmt, "-progress", "pipe:1", tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in proc.stdout:
            if line.startswith("out_time_us=") and line.strip().split("=")[1].lstrip("-").isdigit() and total:
                job["progress"] = min(99, int(100 * int(line.strip().split("=")[1]) / 1e6 / total))
        if proc.wait() != 0:
            raise RuntimeError(proc.stderr.read()[-300:] or "ffmpeg failed")
        os.remove(listfile)
        # Only "too long" fails here. An AVI header can claim more time than its packets hold, so a shorter result is
        # judged by check_joined, which proves that no packet was lost and that picture and sound end together.
        if probe_seconds(tmp) - total > 3:
            raise RuntimeError("the joined file is %.0f s, the parts add up to %.0f s: parts kept" % (probe_seconds(tmp), total))
        job["msg"] = "checking that the new file plays"
        check_joined(tmp, sources, lengths)
        os.rename(tmp, out)
        with LOCK:
            moved = quarantine(library, [i["path"] for i in items])
        tell_plex(library)
        log.info("join done: %s", os.path.basename(out))
        job.update(status="done", progress=100, msg="joined into %s and checked (nothing lost, picture and sound in sync, %d joins play); %d parts moved to Junk" % (os.path.basename(out), len(sources) - 1, moved["done"]))
    except Exception as e:  # leave the parts exactly as they were
        for leftover in (locals().get("tmp"), locals().get("listfile")):
            if leftover and os.path.exists(leftover):
                os.remove(leftover)
        log.error("join failed (%s): %s", ", ".join(os.path.basename(x) for x in paths)[:200], str(e)[-600:])
        job.update(status="failed", msg=str(e)[-300:])


def start_join(library, paths):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return {"done": 0, "errors": ["ffmpeg is not installed in this container"]}
    if READ_ONLY:
        return {"done": 0, "errors": ["preview mode: nothing was changed"]}
    if any(j["status"] == "running" for j in JOBS.values()):
        return {"done": 0, "errors": ["another join is already running"]}
    job = {"id": str(int(time.time())), "status": "running", "progress": 0, "msg": "starting"}
    JOBS[job["id"]] = job
    threading.Thread(target=join_job, args=(job, library, list(paths)), daemon=True).start()
    return {"done": 0, "errors": [], "job": job["id"]}


# --- organise: give every film its own folder (for Radarr and Plex) --------
BAD_FOLDER_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def pretty_title(stem):
    """'01 X-Men - Action 2000 Eng Subs [H264].mp4' -> ('X-Men - Action', '2000'). Radarr renames with the official title later."""
    s = PART.sub(" ", stem)
    years = list(re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", s))
    head = s[:years[-1].start()] if years else TAIL.sub("", s)
    head = re.sub(r"\btt\d{6,9}\b", " ", head)
    head = re.sub(r"\[[^\]]*\]|\(", " ", head)
    head = head.replace(".", " ").replace("_", " ")
    head = re.sub(r"^\s*\d{1,3}[ .\-)]+(?=\D)", "", head)
    head = re.sub(r"\s*-\s*(reboot\s+)?(family\s+)?(action|comedy|drama|thriller|adventure|horror|sci-?fi|fantasy|animation|romance)\s*$", "", head, flags=re.I)  # genre left behind by some collections
    title = re.sub(r"\s+", " ", head).strip(" -_.")
    return title, (years[-1].group(1) if years else "")


def folder_name(stem):
    title, year = pretty_title(stem)
    if not title:
        return None
    return BAD_FOLDER_CHARS.sub(" ", "%s (%s)" % (title, year) if year else title).strip()


def split_plan(library="movies"):
    """Films that share a folder with other films (collections), or sit loose in the library folder, and where each would go."""
    root = os.path.join(DATA, LIBRARIES[library])
    ignored = read_json("ignored.json", {})
    plan = []
    for folder, _, files in os.walk(root):
        videos = []
        for name in files:
            path = os.path.join(folder, name)
            stem, ext = os.path.splitext(name)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if ext.lower() in VIDEO and size >= 50 * MB and not SAMPLE.search(stem) and not os.path.islink(path) and not name.startswith(AUDIO_TMP) \
                    and os.path.relpath(path, DATA).replace(os.sep, "/") not in ignored:
                videos.append((name, stem, size))
        films = {}
        for name, stem, size in videos:  # parts of one film stay together
            key = film_key(name) or part_key(name) or ("", stem.lower())
            films.setdefault(key, []).append((name, stem, size))
        loose = folder == root
        if not loose and len(films) < 2:
            continue
        label = "(loose in the library folder)" if loose else os.path.basename(folder)
        for key, parts in films.items():
            parts.sort(key=lambda x: (part_number(x[0]), x[0]))
            fname = folder_name(parts[0][1])
            if not fname:
                continue
            dest_dir = os.path.join(root, fname)
            moves, blocked = [], None
            for name, stem, size in parts:
                pairs = [(name, name)]
                for other in files:  # subtitles and pictures that belong to this file
                    o_stem, o_ext = os.path.splitext(other)
                    if other != name and o_ext.lower() in SUBS | IMAGES | {".nfo"} and other.lower().startswith(stem.lower()):
                        pairs.append((other, other))
                for src_name, dst_name in pairs:
                    src, dst = os.path.join(folder, src_name), os.path.join(dest_dir, dst_name)
                    if os.path.exists(dst):
                        blocked = "%s already exists there" % dst_name
                    moves.append({"from": os.path.relpath(src, DATA).replace(os.sep, "/"), "to": os.path.relpath(dst, DATA).replace(os.sep, "/")})
            plan.append({"id": moves[0]["from"], "collection": label, "film": fname, "size": sum(s for _, _, s in parts),
                         "files": moves, "blocked": blocked})
    plan.sort(key=lambda i: (i["collection"].lower(), i["film"].lower()))
    return plan


def split_undo_info():
    """The last move, for the Undo button: None when there is none or the journal is damaged."""
    journal = read_json("splits.json", None)
    if journal and isinstance(journal, dict) and "when" in journal and isinstance(journal.get("moves"), list):
        return {"when": journal["when"], "count": len(journal["moves"])}
    return None


def split_left(library="movies"):
    """The additive 'left' field of GET /api/split: whatever is wrong with the journal or the folders, it must never break the plan."""
    try:
        return split_left_scan(library)
    except Exception as e:
        log.warning("organise: could not look for films left behind: %s", e)
        return []


def split_left_scan(library):
    """Films the last Organise move left alone in a folder with another name (the folder held a collection): the plan no longer lists them, so the page names them."""
    journal = read_json("splits.json", None)
    if not isinstance(journal, dict):
        return []
    root, ignored, out = os.path.realpath(os.path.join(DATA, LIBRARIES[library])), read_json("ignored.json", {}), []
    for rel in sorted({os.path.dirname(m["from"]) for m in journal.get("moves", []) if isinstance(m, dict) and "from" in m}):
        try:
            folder = inside(DATA, rel)
        except ValueError:
            continue
        if not os.path.isdir(folder) or os.path.realpath(folder) == root or not os.path.realpath(folder).startswith(root + os.sep):
            continue
        films = {}
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            path, (stem, ext) = os.path.join(folder, name), os.path.splitext(name)
            try:
                big = os.path.getsize(path) >= 50 * MB
            except OSError:
                continue
            if ext.lower() in VIDEO and big and not name.startswith(AUDIO_TMP) and not SAMPLE.search(stem) and not os.path.islink(path) and os.path.relpath(path, DATA).replace(os.sep, "/") not in ignored:
                films.setdefault(film_key(name) or part_key(name) or ("", stem.lower()), []).append(stem)
        if len(films) == 1:
            name = folder_name(sorted(next(iter(films.values())))[0])
            if name and name != os.path.basename(folder):
                out.append({"folder": os.path.basename(folder), "film": name})
    return out


def split_apply(library, ids):
    """Move the chosen films into their own folders. Never overwrites. Writes a journal so the last batch can be undone."""
    with LOCK:
        wanted = {i["id"]: i for i in split_plan(library)}
        done, errors, journal = 0, [], []
        for fid in ids:
            item = wanted.get(fid)
            if not item or item["blocked"]:
                errors.append("%s: %s" % (fid.split("/")[-1], item["blocked"] if item else "not in the current plan"))
                continue
            try:
                for m in item["files"]:
                    src, dst = inside(DATA, m["from"]), inside(DATA, m["to"])
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    if os.path.exists(dst):
                        raise OSError("%s already exists" % os.path.basename(dst))
                    os.rename(src, dst)
                    journal.append(m)
                done += 1
                prune(os.path.dirname(inside(DATA, item["files"][0]["from"])), os.path.realpath(os.path.join(DATA, LIBRARIES[library])))
            except (OSError, ValueError) as e:
                errors.append("%s: %s" % (fid.split("/")[-1], e))
        if journal:
            write_json("splits.json", {"when": datetime.datetime.now().strftime("%d %b %Y %H:%M"), "moves": journal})
            tell_plex(library)
    log.info("organise: %d films moved into their own folders, %d problems %s", done, len(errors), errors[:3])
    return {"done": done, "errors": errors[:20]}


def split_undo():
    with LOCK:
        last = read_json("splits.json", None)
        if not last:
            return {"done": 0, "errors": ["nothing to undo"]}
        done, errors = 0, []
        for m in reversed(last["moves"]):
            try:
                src, dst = inside(DATA, m["to"]), inside(DATA, m["from"])
                if os.path.exists(dst):
                    raise OSError("%s is already there" % os.path.basename(dst))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                os.rename(src, dst)
                prune(os.path.dirname(src), os.path.realpath(DATA))
                done += 1
            except (OSError, ValueError) as e:
                errors.append(str(e))
        if not errors:
            os.remove(os.path.join(CONFIG, "splits.json"))
    log.info("organise undo: %d files put back, %d problems %s", done, len(errors), errors[:3])
    return {"done": done, "errors": errors[:20]}


# --- names and posters (TMDB if a key is set, else TVmaze for TV) -----------
ART_LOCK = threading.Lock()


def fetch(url, limit=5 * MB, headers={}, method=None, timeout=10):
    request = urllib.request.Request(url, headers={"User-Agent": "media-cleaner/1.0", **headers}, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(limit)


def look_up(library, title, year):
    """Return (official title, year, poster URL) or None."""
    q = urllib.parse.quote(title)
    url, key = address_and_key("seerrUrl", "seerrKey")
    if url and key:
        wanted = "tv" if library == "tv" else "movie"
        results = json.loads(fetch(url + "/api/v1/search?query=" + q, headers={"X-Api-Key": key}))["results"]
        hits = [r for r in results if r.get("mediaType") == wanted and r.get("posterPath")]
        if year and library == "movies":
            hits.sort(key=lambda r: not (r.get("releaseDate") or "").startswith(year))
        if hits:
            hit = hits[0]
            date = hit.get("firstAirDate") or hit.get("releaseDate") or ""
            return hit.get("name") or hit.get("title"), date[:4], "https://image.tmdb.org/t/p/w342" + hit["posterPath"]
    elif TMDB_KEY:
        kind, datefield = ("tv", "first_air_date") if library == "tv" else ("movie", "release_date")
        extra = ("&year=" + year) if year and library == "movies" else ""
        hits = json.loads(fetch("https://api.themoviedb.org/3/search/%s?api_key=%s&query=%s%s" % (kind, TMDB_KEY, q, extra)))["results"]
        if hits and hits[0].get("poster_path"):
            hit = hits[0]
            return hit.get("name") or hit.get("title"), (hit.get(datefield) or "")[:4], "https://image.tmdb.org/t/p/w342" + hit["poster_path"]
    elif library == "tv":
        hit = json.loads(fetch("https://api.tvmaze.com/singlesearch/shows?q=" + q))
        if hit.get("image"):
            return hit["name"], (hit.get("premiered") or "")[:4], hit["image"]["medium"]
    return None


def art(library, title, year, folder):
    """Poster for one card: the folder's own poster.jpg, else the cached or looked-up one."""
    key = hashlib.sha256(("%s|%s|%s|%d" % (library, title.lower(), year, bool(TMDB_KEY or secret("seerrKey")))).encode()).hexdigest()[:24]
    posters = os.path.join(CONFIG, "posters")
    meta, image = os.path.join(posters, key + ".json"), os.path.join(posters, key + ".jpg")
    try:
        with open(meta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    result = {"title": title, "year": year, "poster": None}
    try:
        os.makedirs(posters, exist_ok=True)
        local = None
        if folder:
            for name in ("poster.jpg", "folder.jpg"):
                path = os.path.join(DATA, LIBRARIES[library], folder, name)
                if os.path.isfile(path) and not os.path.islink(path):
                    local = path
                    break
        if local:
            shutil.copyfile(inside(DATA, os.path.relpath(local, DATA)), image)
            result["poster"] = "poster/%s.jpg" % key
        elif ONLINE:
            with ART_LOCK:  # one request at a time: kind to the free services
                hit = look_up(library, title, year)
                if hit:
                    with open(image, "wb") as f:
                        f.write(fetch(hit[2]))
                    result = {"title": hit[0], "year": hit[1], "poster": "poster/%s.jpg" % key}
        with open(meta, "w", encoding="utf-8") as f:
            json.dump(result, f)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # unknown title: remember that, do not ask again
            with open(meta, "w", encoding="utf-8") as f:
                json.dump(result, f)
    except (OSError, ValueError, KeyError):
        pass  # offline: try again next time
    return result


def restore(paths):
    done, errors = 0, []
    for rel in paths:
        try:
            held, home, inner = junk_place(rel)
            source, target = inside(held, inner), inside(home, inner)
            if os.path.exists(target):
                raise OSError("a file with that name is already there")
            if not os.path.exists(source):
                raise OSError("it is not there any more")
            made, folder = [], os.path.dirname(target)
            while not os.path.isdir(folder):  # the folders this restore creates, deepest first
                made.append(folder)
                folder = os.path.dirname(folder)
            try:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                os.rename(source, target)
            except OSError:
                for folder in made:
                    try:
                        os.rmdir(folder)
                    except OSError:
                        pass
                raise
            done += 1
            prune(os.path.dirname(source), os.path.realpath(held))
        except (OSError, ValueError) as e:
            errors.append("%s: %s" % (rel, e))
    log.info("restore: %d restored, %d problems %s", done, len(errors), errors[:3])
    return {"done": done, "errors": errors[:20]}


def stamp_number(value):
    """A junked.json stamp as a number (a numeric string counts); None when it is not one."""
    if isinstance(value, bool):
        return None
    try:
        t = float(value)
    except (TypeError, ValueError):
        return None
    return t if t - t == 0 else None  # not NaN, not infinite


def junk_older_than(days, now=None):
    """The junk items that have been there longer than N days, counted from 'now'. A file with no usable stamp is not older than anything."""
    stamps = read_json("junked.json", {})
    if not isinstance(stamps, dict):
        stamps = {}
    now = time.time() if now is None else now
    limit, out = now - days * 86400, []
    for i in junk_list():
        t = stamp_number(stamps.get(i["path"]))
        if t is not None and t < limit:
            out.append(i)
    return out


def delete_junk(older_than_days=0, now=None, paths=None):
    """Erase from Junk and the two recycle bins only: what is listed in 'paths', or everything. With days: only what the
    cleaner itself junked longer ago than that (Radarr and Sonarr empty their own bins by age)."""
    items = junk_older_than(older_than_days, now) if older_than_days else junk_list() + bin_list()
    errors = []
    if paths is not None:  # an empty choice erases nothing
        listed = {i["path"]: i for i in items}
        errors = ["%s: not in Junk" % p for p in paths if p not in listed]
        items = [listed[p] for p in paths if p in listed]
    done = 0
    for item in items:
        try:
            held, _, inner = junk_place(item["path"])
            path = inside(held, inner)
            os.rmdir(path) if os.path.isdir(path) else os.remove(path)
            done += 1
            prune(os.path.dirname(path), os.path.realpath(held))
        except (OSError, ValueError) as e:
            errors.append("%s: %s" % (item["path"], e))
    log.info("delete for good: %d files%s, %d problems %s", done, " older than %d days" % older_than_days if older_than_days else "", len(errors), errors[:3])
    return {"done": done, "errors": errors[:20]}


# --- default audio track (needs ffmpeg and mkvtoolnix) ----------------------------------
# A title made in a language of the "keep original audio" list plays in it, everything else in the preferred language (by
# default: Spanish originals in Spanish, the rest in English). Only the "default" flag changes: no track is removed or
# re-encoded, and a file without the wanted language is left alone. Sonarr and Radarr say each title's original language.
AUDIO_EXT = (".mkv", ".mp4", ".m4v")   # AVI has no default flag
# code: the name Sonarr and Radarr give the language, Plex's code for it, and the tags a track may carry
LANGUAGES = {code: (name, plex, tuple(tags.split(","))) for code, name, plex, tags in (line.split() for line in """
eng English en-US eng,en
spa Spanish es-ES spa,es,esp
fre French fr-FR fre,fra,fr
ger German de-DE ger,deu,de
ita Italian it-IT ita,it
por Portuguese pt-PT por,pt
dut Dutch nl-NL dut,nld,nl
cat Catalan ca-ES cat,ca
swe Swedish sv-SE swe,sv
nor Norwegian nb-NO nor,nob,no,nb
dan Danish da-DK dan,da
fin Finnish fi-FI fin,fi
pol Polish pl-PL pol,pl
rus Russian ru-RU rus,ru
tur Turkish tr-TR tur,tr
ara Arabic ar-SA ara,ar
hin Hindi hi-IN hin,hi
tam Tamil ta-IN tam,ta
tel Telugu te-IN tel,te
tha Thai th-TH tha,th
chi Chinese zh-CN chi,zho,zh
jpn Japanese ja-JP jpn,ja
kor Korean ko-KR kor,ko
""".strip().splitlines())}
AUDIO_CODES = {code: tags for code, (_, _, tags) in LANGUAGES.items()}
AUDIO_NAMES = {**{tag: name for name, _, tags in LANGUAGES.values() for tag in tags}, "und": "Unknown", "": "Unknown"}
AUDIO_SKIP_TITLE = re.compile(r"comment|coment|descri|director|audio ?desc", re.I)   # commentary and audio description
AUDIO_TMP = ".audiodefault-tmp"        # hidden: Plex, Sonarr and Radarr ignore it
AUDIO_SETTLE = 600                     # a file changed in the last 10 minutes may still be arriving: next run
AUDIO_SPARE = 50 * 10 ** 9             # a copy is made only with this much room to spare beyond the file itself
AUDIO = {}                             # the running or last job
AUDIO_GUARD = threading.Lock()
LANG_PAGE = 100                          # rows of the Languages page sent at a time


def arr_get(url, key, path, timeout=120):
    request = urllib.request.Request(url + "/api/v3/" + path, headers={"X-Api-Key": key, "Accept": "application/json", "User-Agent": "media-cleaner/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def test_arr(label, body):
    url, key, error = typed_or_saved(body, label.lower() + "Url", label.lower() + "Key", label)
    if error:
        return {"done": 0, "errors": [error]}
    try:
        return {"done": 1, "errors": [], "version": str(arr_get(url, key, "system/status", 15).get("version", ""))}
    except Exception as e:
        return {"done": 0, "errors": [seerr_error_text(e, label)]}


def arr_set(name):
    """(address, key) of Sonarr or Radarr, or None when it is not connected."""
    url, key = address_and_key(name + "Url", name + "Key")
    return (url, key) if url and key else None


def original_language(item):
    return (item.get("originalLanguage") or {}).get("name") or ""


def audio_want(original, s):
    """The language a title should play in: its original one when that is on the keep list, else the preferred one."""
    return next((c for c in s["audioKeep"] if LANGUAGES[c][0] == original), s["audioPreferred"])


def audio_wanted(item, s=None):
    return audio_want(original_language(item), s or settings())


def audio_tracks(info):
    return [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]


def audio_lang(stream):
    return str(stream.get("tags", {}).get("language", "")).lower().split("-")[0]


def is_default(stream):
    return bool(stream.get("disposition", {}).get("default"))


def audio_current(audio):
    """The track that plays now: the first default one, else the first."""
    return next((i for i, s in enumerate(audio) if is_default(s)), 0)


def audio_has(audio, code):
    return any(audio_lang(s) in AUDIO_CODES[code] for s in audio)


def audio_target(audio, choice, want):
    """The language chosen on the Languages page while the file has it, else the suggested one."""
    return choice if choice in LANGUAGES and audio_has(audio, choice) else want


def audio_kept(info):
    """What is remembered of a file's tracks: enough to list it, and for audio_pick to judge it without opening it."""
    return [{"codec_type": "audio", "tags": s.get("tags", {}), "disposition": dict(s.get("disposition", {}))} for s in audio_tracks(info)]


def audio_id(key):
    return hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:24]


def audio_pick(info, want):
    """Which audio track to make default, or None when nothing has to change."""
    audio = audio_tracks(info)
    if len(audio) < 2:
        return None
    if audio_lang(audio[audio_current(audio)]) in AUDIO_CODES[want] and sum(map(is_default, audio)) <= 1:
        return None
    good = [i for i, s in enumerate(audio) if audio_lang(s) in AUDIO_CODES[want]]
    plain = [i for i in good if not AUDIO_SKIP_TITLE.search(str(audio[i].get("tags", {}).get("title", "")))
             and not audio[i].get("disposition", {}).get("comment") and not audio[i].get("disposition", {}).get("visual_impaired")]
    return (plain or good or [None])[0]


def arr_local(lib, path, folder):
    """Where a file that Sonarr or Radarr names is for us. They may see the library under another path: then it is taken
    from the title's own folder on, which sits directly in the library. Anything that would leave the library is refused."""
    root = os.path.realpath(os.path.join(DATA, LIBRARIES[lib]))
    path, folder = path.replace("\\", "/"), folder.replace("\\", "/").rstrip("/")
    here = root.replace(os.sep, "/") + "/"
    if path.startswith(here):
        return inside(root, path[len(here):])
    parent = folder.rpartition("/")[0] + "/"
    if folder[len(parent):] in ("", ".", "..") or not path.startswith(folder + "/"):
        raise ValueError("not in its title's folder: %s" % path)
    return inside(root, path[len(parent):])


def audio_library(problems, prefs):
    """(files, {tvdb id: language} of the series that keep their original audio). A file: (library, their path, their
    folder, original language, title, detail)."""
    files, kept = [], {}
    sonarr, radarr = arr_set("sonarr"), arr_set("radarr")
    if sonarr:
        try:
            for s in arr_get(*sonarr, "series"):
                orig = original_language(s)
                want = audio_want(orig, prefs)
                if want in prefs["audioKeep"] and LANGUAGES[want][0] == orig and s.get("tvdbId"):
                    kept[str(s["tvdbId"])] = want
                if s.get("statistics", {}).get("episodeFileCount"):
                    for f in arr_get(*sonarr, "episodefile?seriesId=%d" % int(s["id"])):
                        name = f["path"].replace("\\", "/").rpartition("/")[2]
                        hit = EPISODE.search(name)
                        files.append(("tv", f["path"], s["path"], orig, s.get("title", ""), hit.group(1).upper() if hit else name))
        except Exception as e:
            log.warning("audio tracks: %s", str(e)[:200])
            problems.append(seerr_error_text(e, "Sonarr"))
    if radarr:
        try:
            for m in arr_get(*radarr, "movie"):
                f = m.get("movieFile")
                if f:
                    title = "%s (%s)" % (m.get("title", ""), m["year"]) if m.get("year") else m.get("title", "")
                    files.append(("movies", f.get("path") or "%s/%s" % (m["path"], f["relativePath"]), m["path"], original_language(m), title, ""))
        except Exception as e:
            log.warning("audio tracks: %s", str(e)[:200])
            problems.append(seerr_error_text(e, "Radarr"))
    return [f for f in files if f[1].lower().endswith(AUDIO_EXT)], kept


def audio_probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=index,codec_type,codec_tag_string:stream_tags=language,title:stream_disposition=default,comment,visual_impaired:format=duration",
                          "-of", "json", path], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if out.returncode:
        raise RuntimeError("cannot read the file: " + out.stderr.strip()[-150:])
    return json.loads(out.stdout)


def audio_check(target, info, index):
    """The changed file must hold the same streams (with the same codec tags), be as long, and have exactly the chosen
    track as default."""
    after = audio_probe(target)
    length = lambda i: float(i.get("format", {}).get("duration") or 0)
    tags = lambda i: [s.get("codec_tag_string") for s in i["streams"] if s.get("codec_type") in ("video", "audio")]
    if (len(after["streams"]) != len(info["streams"]) or tags(after) != tags(info) or abs(length(after) - length(info)) >= 2
            or [is_default(s) for s in audio_tracks(after)] != [i == index for i in range(len(audio_tracks(info)))]):
        raise RuntimeError("the changed file did not check out (tracks, length or default track)")


def dv_boxes(path):
    """The Dolby Vision configuration boxes (dvcC, dvvC: type, version, profile, level, layers) of an MP4. ffmpeg drops
    them unless told otherwise, so a copy is compared with its original."""
    with open(path, "rb") as f:
        while True:
            head = f.read(8)
            if len(head) < 8:
                return []
            size, used = int.from_bytes(head[:4], "big"), 8
            if size == 1:  # a 64-bit size follows
                size, used = int.from_bytes(f.read(8), "big"), 16
            if head[4:] == b"moov":
                body = f.read(size - used) if size else f.read()
                return sorted(body[m.start():m.start() + 9] for m in re.finditer(rb"dv[cv]C", body))
            if size < used:
                return []
            f.seek(size - used, 1)


def mkv_flags(target, flags):
    cmd = ["mkvpropedit", "-q", target]
    for i, on in enumerate(flags):
        cmd += ["--edit", "track:a%d" % (i + 1), "--set", "flag-default=%d" % on]
    run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    if run.returncode > 1:  # 1 = warnings only
        raise RuntimeError((run.stdout + run.stderr).strip()[-200:] or "mkvpropedit failed")


def same_file(path, before):
    """Still the file that was read: not moved, deleted, replaced, written to or newly linked."""
    now = os.stat(path) if os.path.exists(path) else None
    return bool(now) and (now.st_ino, now.st_size, now.st_mtime_ns, now.st_nlink) == (before.st_ino, before.st_size, before.st_mtime_ns, before.st_nlink)


CHANGED_MEANWHILE = "the file changed while it was being worked on: left for the next run"


def world_readable(path):
    return bool(os.stat(path).st_mode & 0o004)


def keep_owner(tmp, before):
    """The copy that replaces a file belongs to whoever owned it. Where that is not allowed, it is used only if everyone
    can read it."""
    chown = getattr(os, "chown", None)
    if chown:
        try:
            chown(tmp, before.st_uid, before.st_gid)
        except OSError:
            if not world_readable(tmp):
                raise RuntimeError("cannot keep the file's owner, and the new copy would not be readable by everyone: left as it is") from None


def sync_folder(folder):
    """Make the rename itself durable. Not every system can open a folder; the file is already safe then."""
    try:
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as e:
        if os.name != "nt":
            log.warning("audio tracks: could not flush the folder %s: %s", printable(folder), str(e)[:160])


def audio_change(path, info, index, before, note_tmp, note_edit):
    """Make audio track 'index' the default. 'before' is the file's stat from before it was read.
    An MKV of its own is edited in place (a header edit); if it does not check out, the old flags are put back. An MP4, and
    a file shared with a download (hard link), is changed as a copy that replaces it only once checked: the other name
    keeps the old bytes."""
    audio = audio_tracks(info)
    mkv = path.lower().endswith(".mkv")
    wanted = [i == index for i in range(len(audio))]
    folder = os.path.dirname(path)
    if mkv and before.st_nlink == 1:
        note_edit(path)  # written down first: a kill in the middle of the edit is reported after the restart
        if not same_file(path, before):
            raise RuntimeError(CHANGED_MEANWHILE)
        try:
            mkv_flags(path, wanted)
            audio_check(path, info, index)
        except Exception:
            try:
                mkv_flags(path, [is_default(s) for s in audio])
            except Exception as e:
                log.warning("audio tracks: could not put the flags back on %s: %s", os.path.basename(path), str(e)[:160])
            raise
        return
    if shutil.disk_usage(folder).free < before.st_size + AUDIO_SPARE:
        raise RuntimeError("not enough free disk space for a copy: the file plus %d GB must be free" % (AUDIO_SPARE // 10 ** 9))
    tmp = os.path.join(folder, AUDIO_TMP + os.path.splitext(path)[1].lower())
    note_tmp(tmp)  # a restart in the middle removes it
    try:
        if os.path.lexists(tmp):
            os.remove(tmp)
        if mkv:
            shutil.copy2(path, tmp)
            mkv_flags(tmp, wanted)
        else:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", path, "-map", "0", "-map_metadata", "0", "-c", "copy"]
            for i in range(len(audio)):
                cmd += ["-disposition:a:%d" % i, "+default" if i == index else "-default"]  # other flags stay
            # unofficial: keeps the Dolby Vision box. mp4: for .m4v too, whose own muxer takes fewer codecs
            cmd += ["-movflags", "+faststart", "-strict", "unofficial", "-f", "mp4", tmp]
            run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
            if run.returncode:
                raise RuntimeError(run.stderr.strip()[-200:] or "ffmpeg failed")
            if dv_boxes(tmp) != dv_boxes(path):
                raise RuntimeError("Dolby Vision information would be lost in the copy: left as it is")
        audio_check(tmp, info, index)
        fd = os.open(tmp, os.O_RDWR)  # opened before the mode changes
        try:
            try:
                shutil.copymode(path, tmp)
            except OSError:
                pass
            keep_owner(tmp, before)
            os.fsync(fd)
        finally:
            os.close(fd)
        with LOCK:  # no clean or restore in between
            if not same_file(path, before):  # never written back over an upgrade, or where a file was moved away
                raise RuntimeError(CHANGED_MEANWHILE)
            os.replace(tmp, path)
        sync_folder(folder)
    finally:
        if os.path.lexists(tmp):
            os.remove(tmp)


def audio_plex(kept, preview, told, note):
    """Plex applies the account's audio language over the file's default: set each show that keeps its original audio to
    that language, once each. 'told' holds the shows already set; note(title, language) is called for each one set (or, in
    a preview, to be set)."""
    url, token = address_and_key("plexUrl", "plexToken")
    if not (url and token and kept):
        return
    head = {"Accept": "application/json", "X-Plex-Token": token}
    get = lambda path: json.loads(fetch(url + path, limit=200 * MB, headers=head, timeout=120))["MediaContainer"]
    for section in get("/library/sections").get("Directory", []):
        if section.get("type") != "show":
            continue
        for show in get("/library/sections/%s/all?includeGuids=1" % section["key"]).get("Metadata", []):
            tvdb = {g.get("id", "").partition("//")[2] for g in show.get("Guid", []) if g.get("id", "").startswith("tvdb://")}
            code = next((kept[t] for t in tvdb if t in kept), None)
            if code and show["ratingKey"] not in told:
                if not preview:
                    fetch("%s/library/metadata/%s/prefs?audioLanguage=%s" % (url, urllib.parse.quote(str(show["ratingKey"])), LANGUAGES[code][1]), headers=head, method="PUT", timeout=60)
                    told.append(show["ratingKey"])
                note(show.get("title", ""), code)


def audio_job(job, mode, how, only=None):
    """One pass over everything Sonarr and Radarr know, or over the files in 'only' (ticked on the Languages page). Only new
    or changed files are read (size, date and wanted language are remembered), so a restart in the middle costs nothing
    already done. A preview changes nothing; it only remembers the tracks it read, for the Languages page."""
    preview = mode == "preview"
    state, seen = read_json("audio.json", {}), read_json("audio-seen.json", {})
    tracks, choices = read_json("audio-tracks.json", {}), read_json("audio-choices.json", {})
    prefs = settings()
    history, failures, told = state.get("history", []), state.get("failures", {}), state.get("plex", [])
    saved = [time.monotonic()]
    stamp_now = lambda: datetime.datetime.now().strftime("%d %b %Y %H:%M")

    def save(files=True):
        if files:
            write_json("audio-tracks.json", tracks)
            saved[0] = time.monotonic()
        if preview:
            return
        while len(failures) > 100:
            del failures[next(iter(failures))]
        del history[200:]
        state.update(history=history, failures=failures, plex=told)
        write_json("audio.json", state)
        if files:
            write_json("audio-seen.json", seen)

    def note(name, value):
        state[name] = value
        save(files=False)

    note_tmp = lambda path: note("tmp", os.path.relpath(path, DATA).replace(os.sep, "/"))

    def listed(entry):
        if len(job["items"]) < 500:
            job["items"].append(entry)

    def plex_note(title, code):
        entry = {"lib": "tv", "title": title, "detail": "Plex audio preference", "file": "", "from": "", "to": LANGUAGES[code][0]}
        job["changed"] += 1
        if preview:
            listed(entry)
        else:
            history.insert(0, dict(entry, when=stamp_now()))
            save(files=False)

    problems, status, changed_in = [], "done", set()
    try:
        if not preview:
            state["running"] = how
            save(files=False)
        if only is None:
            files, kept = audio_library(problems, prefs)
        else:  # as the last scan listed them; arr_local still refuses a path outside the library
            kept = {}
            files = [(r["lib"], os.path.join(DATA, k).replace(os.sep, "/"), "", r["orig"], r["title"], r["detail"])
                     for k, r in ((k, tracks[k]) for k in only if k in tracks)]
        if problems and not files:
            status = "failed"
        job.update(total=len(files), msg="")
        visited = set()
        for lib, theirs, folder, orig, title, detail in files:
            if job["stopping"] or (how == "schedule" and not settings()["audioDefault"]):  # Stop, or switched off
                status = "stopped"
                break
            entry = {"lib": lib, "title": title, "detail": detail, "file": theirs.replace("\\", "/").rpartition("/")[2]}
            key, changed = theirs, False
            try:
                path = arr_local(lib, theirs, folder)
                key = os.path.relpath(path, DATA).replace(os.sep, "/")
                try:
                    before = os.stat(path)
                except FileNotFoundError:
                    tracks.pop(key, None)
                    raise RuntimeError("not found in the library folder") from None
                choice, want = choices.get(key), audio_want(orig, prefs)
                wish = "%s/%s" % (choice, want) if choice else want   # a changed setting or choice reads the file again
                at = "%d:%d" % (before.st_size, before.st_mtime_ns)
                stamp = "%s:%s" % (at, wish)
                if key in tracks:
                    tracks[key].update(lib=lib, title=title, detail=detail, orig=orig)
                if seen.get(key) != stamp or key not in tracks:
                    # a file that was already handled, or that the cleaner itself just wrote, is not one still arriving
                    if (not preview and time.time() - before.st_mtime < AUDIO_SETTLE
                            and seen.get(key) != stamp and tracks.get(key, {}).get("ours") != at):
                        job["waiting"] += 1
                        continue
                    info = audio_probe(path)
                    tracks.setdefault(key, {}).update(lib=lib, title=title, detail=detail, orig=orig, audio=audio_kept(info))
                    index = audio_pick(info, audio_target(audio_tracks(info), choice, want))
                    if index is not None:
                        audio = audio_tracks(info)
                        old, new = (audio_lang(audio[i]) for i in (audio_current(audio), index))
                        entry.update({"from": AUDIO_NAMES.get(old, old), "to": AUDIO_NAMES.get(new, new)})
                        if preview:
                            listed(entry)
                        else:
                            try:
                                audio_change(path, info, index, before, note_tmp, lambda _: note("editing", dict(entry, path=key)))
                            finally:
                                if state.pop("editing", None):
                                    save(files=False)
                            state.pop("tmp", None)
                            history.insert(0, dict(entry, when=stamp_now()))
                            after = os.stat(path)
                            at = "%d:%d" % (after.st_size, after.st_mtime_ns)
                            stamp = "%s:%s" % (at, wish)
                            tracks[key]["ours"] = at
                            for i, s in enumerate(tracks[key]["audio"]):
                                s["disposition"]["default"] = int(i == index)
                            changed_in.add(lib)
                            changed = True
                        job["changed"] += 1
                    seen[key] = stamp
                failures.pop(key, None)
            except Exception as e:  # one bad file must not stop the rest
                job["failed"] += 1
                log.warning("audio tracks failed for %s: %s", printable(entry["file"]), printable(str(e)[-200:]))
                failures.pop(key, None)
                failures[key] = dict(entry, when=stamp_now(), error=str(e)[-200:])
                if preview:
                    listed(dict(entry, error=str(e)[-200:]))
            finally:
                visited.add(key)
                job["done"] += 1
                if changed:
                    seen_due = time.monotonic() - saved[0] > 5
                    save(files=seen_due)
                elif time.monotonic() - saved[0] > 5:
                    save()
        if only is None and not problems and status != "stopped":  # everything was listed and looked at: forget the files that are gone
            for known in (failures, tracks):
                for key in [k for k in known if k not in visited]:
                    del known[key]
        try:
            if status != "stopped":
                audio_plex(kept, preview, told, plex_note)
        except Exception as e:
            log.warning("audio tracks: Plex: %s", str(e)[:200])
            problems.append("Plex did not answer, so no show preference was set")
        if changed_in and settings()["plexAuto"] and secret("plexUrl") and secret("plexToken"):
            for lib in sorted(changed_in):
                plex_scan(lib)
    except Exception as e:
        log.exception("audio tracks problem")
        status = "failed"
        problems.append(str(e)[-200:])
    finally:
        try:
            state.pop("running", None)
            state.pop("tmp", None)
            state.pop("editing", None)
            save()
        except OSError as e:
            status = "failed"
            problems.append("the config folder is not writable: %s" % e)
        job.update(status=status, msg="; ".join(problems[:3]), finished=stamp_now())
        log.info("audio tracks %s (%s): %d of %d checked, %d %s, %d failed, %d waiting", mode, how, job["done"], job["total"], job["changed"],
                 "would change" if preview else "changed", job["failed"], job["waiting"])


def start_audio(mode, how="run now", only=None, remember=None):
    """Start a preview or a run in the background. One at a time. 'remember' is called once it is sure to start."""
    preview = mode == "preview"
    missing = [t for t in (("ffprobe",) if preview else ("ffprobe", "ffmpeg", "mkvpropedit")) if not shutil.which(t)]
    if missing:
        return {"done": 0, "errors": ["%s is not installed in this container" % ", ".join(missing)]}
    if READ_ONLY and not preview:
        return {"done": 0, "errors": ["preview mode: nothing was changed"]}
    if only is None and not (arr_set("sonarr") or arr_set("radarr")):
        return {"done": 0, "errors": ["Connect Sonarr or Radarr first (Settings > Connections): they say which language each title was made in"]}
    with AUDIO_GUARD:
        if AUDIO.get("status") == "running":
            return {"done": 0, "errors": ["an audio track check is already running"]}
        if remember:
            remember()
        AUDIO.clear()
        AUDIO.update(status="running", mode=mode, how=how, msg="Reading Sonarr and Radarr" if only is None else "Starting", done=0, total=0, changed=0, failed=0,
                     waiting=0, finished="", items=[], stopping=False)
    threading.Thread(target=audio_job, args=(AUDIO, mode, how, only), daemon=True).start()
    return {"done": 1, "errors": []}


def start_default(ids, to):
    """Make default, from the Languages page: remember the choice per file and run the audio job on just those files.
    The page sends ids only; they are looked up in what the last scan listed."""
    s = settings()
    if not isinstance(ids, list) or to not in ("suggested", s["audioPreferred"], *s["audioKeep"]):
        return {"done": 0, "errors": ["reload the page and try again"]}
    tracks = read_json("audio-tracks.json", {})
    known = {audio_id(k): k for k in tracks}
    keys = list(dict.fromkeys(known[i] for i in ids if isinstance(i, str) and i in known))
    if not keys:
        return {"done": 0, "errors": ["those files are not in the list any more: reload the page"]}
    fit = keys if to == "suggested" else [k for k in keys if audio_has(tracks[k]["audio"], to)]
    if not fit:
        return {"done": 0, "errors": ["no ticked file has a track in %s" % AUDIO_NAMES[to]]}

    def remember():
        choices = read_json("audio-choices.json", {})
        for k in fit:
            choices.pop(k, None)
            if to != "suggested":
                choices[k] = to
        write_json("audio-choices.json", choices)

    result = start_audio("run", "chosen", fit, remember)
    if result["done"]:
        result["skipped"] = len(keys) - len(fit)
    return result


def languages_view(view="fix", q="", offset=0):
    """What the Languages page lists, from what the last scan read: no film is opened and no path goes to the browser."""
    tracks, choices, s = read_json("audio-tracks.json", {}), read_json("audio-choices.json", {}), settings()
    rows = []
    for key, r in tracks.items():
        audio, choice = r["audio"], choices.get(key)
        want = audio_target(audio, choice, audio_want(r["orig"], s))
        fix = audio_pick({"streams": audio}, want) is not None
        names = [AUDIO_NAMES.get(audio_lang(t), audio_lang(t)) for t in audio]
        missing = not audio_has(audio, want)
        if not (fix or missing or len(set(names)) > 1):
            continue
        current = audio_current(audio)
        if missing:
            status = "no %s track" % AUDIO_NAMES[want]
        elif not fix:
            status = "correct"
        elif audio_lang(audio[current]) in AUDIO_CODES[want]:
            status = "two default tracks"
        else:
            status = "should be %s" % AUDIO_NAMES[want]
        rows.append({"id": audio_id(key), "lib": r["lib"], "title": r["title"], "detail": r["detail"], "file": key.rpartition("/")[2],
                     "tracks": [{"name": n, "default": i == current} for i, n in enumerate(names)],
                     "has": [c for c in LANGUAGES if audio_has(audio, c)], "want": want, "choice": choice, "status": status, "fix": fix})
    fixes = sum(r["fix"] for r in rows)
    shown = [r for r in rows if (view == "all" or r["fix"]) and q.lower() in ("%s %s %s" % (r["title"], r["detail"], r["file"])).lower()]
    shown.sort(key=lambda r: (r["title"].lower(), r["detail"], r["file"]))
    offset = max(0, min(offset, (len(shown) - 1) // LANG_PAGE * LANG_PAGE))
    return {"items": shown[offset:offset + LANG_PAGE], "fix": fixes, "all": len(rows), "total": len(shown), "offset": offset,
            "limit": LANG_PAGE, "scanned": bool(tracks)}


def stop_audio():
    """Stop after the file in hand: the job looks before each one."""
    with AUDIO_GUARD:
        if AUDIO.get("status") != "running":
            return {"done": 0, "errors": ["nothing is running"]}
        AUDIO["stopping"] = True
    return {"done": 1, "errors": []}


def resume_audio():
    """At start, after a restart in the middle of a run: remove its temp file and report a file that was being edited.
    A scheduled run goes on (files already done are not read again); one started with Run now does not."""
    state = read_json("audio.json", {})
    how, tmp, editing = state.pop("running", None), state.pop("tmp", None), state.pop("editing", None)
    if not (how or tmp or editing) or READ_ONLY:
        return
    if tmp and os.path.basename(tmp).startswith(AUDIO_TMP):
        try:
            os.remove(inside(DATA, tmp))
        except (OSError, ValueError):
            pass
    if editing:
        entry = {k: editing.get(k, "") for k in ("lib", "title", "detail", "file", "from", "to")}
        entry.update(when=datetime.datetime.now().strftime("%d %b %Y %H:%M"),
                     error="the cleaner was stopped while this file was being edited: check that it plays")
        state["history"] = [entry] + state.get("history", [])[:199]
        log.warning("audio tracks: stopped while editing %s", printable(str(editing.get("path", ""))))
        seen = read_json("audio-seen.json", {})
        if seen.pop(editing.get("path"), None) is not None:  # read it again next time
            write_json("audio-seen.json", seen)
    write_json("audio.json", state)
    if how == "schedule" and settings()["audioDefault"]:
        log.info("audio tracks: a scheduled run was stopped by a restart, going on: %s", json.dumps(start_audio("run", how)))


def audio_view():
    """What Settings > Audio language shows."""
    s, state = settings(), read_json("audio.json", {})
    return {"on": s["audioDefault"], "connected": {"sonarr": bool(arr_set("sonarr")), "radarr": bool(arr_set("radarr"))}, "readOnly": READ_ONLY,
            "next": next_run(s["schedule"], datetime.datetime.now()).strftime("%a %d %b, %H:%M") if s["schedule"]["on"] else "",
            "job": dict(AUDIO) or {"status": "idle"}, "history": state.get("history", []),
            "failures": list(state.get("failures", {}).values())[::-1]}


# --- downloads: what is stuck in qBittorrent, Sonarr and Radarr, and (only when switched on) what to do about it ----------
# A check reads everything or nothing: when qBittorrent, Sonarr, Radarr or the connection is not well, nothing is judged.
# Only a scheduled check with the automation on changes anything outside CONFIG. See docs/downloads.md.
DL_LOCK = threading.Lock()                # one check or action at a time
DL = {"queued": False, "checked": "", "error": "", "items": [], "summary": None}   # the last check, for the page and scripts
DL_ACTIVE = ("downloading", "stalledDL", "metaDL", "error")   # paused, queued, checking, moving and forced ones are never stalled or slow
DL_BAD_EXT = (".exe", ".scr", ".bat", ".cmd", ".com", ".msi", ".lnk", ".vbs", ".js", ".ps1", ".jar", ".apk", ".arj", ".zipx")
DL_MAX_REMOVE = 5                         # automatic removals in one check
DL_SLOW_HOURS = 24                        # a slow download is only removed after being slow this long
DL_LISTED_AFTER = 3600                    # a download stalled for less than this needs no attention yet
ARRS = {"sonarr": {"id": "seriesId", "title": "series", "unit": "episodeId", "queue": "includeUnknownSeriesItems=true&includeSeries=true", "history": "includeSeries=true"},
        "radarr": {"id": "movieId", "title": "movie", "unit": "movieId", "queue": "includeUnknownMovieItems=true&includeMovie=true", "history": "includeMovie=true"}}


class DlError(Exception):
    """A plain-English reason why downloads cannot be checked or a download cannot be acted on."""


def qbit_client(url, user, password):
    """call(path, data=None) on qBittorrent's Web API, signed in. 'data' makes it a POST."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(path, data=None):
        request = urllib.request.Request(url + "/api/v2/" + path, data=None if data is None else urllib.parse.urlencode(data).encode(),
                                         headers={"Referer": url, "User-Agent": "media-cleaner/1.0"})   # qBittorrent wants a matching Referer
        with opener.open(request, timeout=30) as response:
            return response.read()

    if (user or password) and call("auth/login", {"username": user, "password": password}).strip() == b"Fails.":
        raise DlError("qBittorrent refused the user name or password")
    return call


def qbit_error(e):
    if isinstance(e, DlError):
        return str(e)
    if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403):
        return "qBittorrent refused the sign-in (%s): check the user name and password; too many wrong tries block this address for a while" % e.code
    if isinstance(e, (ValueError, KeyError, TypeError, AttributeError)):
        return "qBittorrent sent an answer the cleaner cannot read (is that the address of its Web UI?)"
    return seerr_error_text(e, "qBittorrent")


def arr_error(e, name):
    if isinstance(e, (ValueError, KeyError, TypeError, AttributeError)):
        return "%s sent an answer the cleaner cannot read" % name.title()
    return seerr_error_text(e, name.title())


def test_qbit(body):
    url, password, error = typed_or_saved(body, "qbitUrl", "qbitPassword", "qBittorrent", "password")
    if error:
        return {"done": 0, "errors": [error]}
    user = str(body.get("qbitUser") or "").strip() or (secret("qbitUser") if same_address(url, secret("qbitUrl")) else "")
    try:
        call = qbit_client(url, user, password)
        return {"done": 1, "errors": [], "torrents": len(json.loads(call("torrents/info"))), "version": call("app/version").decode("utf-8", "replace")[:40]}
    except Exception as e:
        return {"done": 0, "errors": [qbit_error(e)]}


def arr_send(url, key, method, path, body=None):
    request = urllib.request.Request(url + "/api/v3/" + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-Api-Key": key, "Content-Type": "application/json", "User-Agent": "media-cleaner/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        response.read()


def arr_pages(name, conn, path):
    """Every record of a paged list, or DlError: never a part of it."""
    rows = {}
    try:
        for page in range(1, 101):
            data = arr_get(*conn, "%s&page=%d&pageSize=500" % (path, page), 60)
            batch = data["records"]
            rows.update((r["id"], r) for r in batch)
            if len(rows) >= int(data["totalRecords"]):
                return list(rows.values())
            if not batch:
                break
    except Exception as e:
        raise DlError(arr_error(e, name)) from None
    raise DlError("%s did not send its whole list" % name.title())


def dl_fetch():
    """Everything a check needs, all of it or DlError: a part answer must never make a download look stalled or unknown."""
    url = secret("qbitUrl")
    if not url:
        raise DlError("Connect qBittorrent first (Settings > Connections)")
    try:
        call = qbit_client(url, secret("qbitUser"), secret("qbitPassword"))
        listed, info = json.loads(call("torrents/info")), json.loads(call("transfer/info"))
        torrents = {t["hash"].lower(): t for t in listed}
        connection = info["connection_status"]
    except Exception as e:
        raise DlError(qbit_error(e)) from None
    if connection not in ("connected", "firewalled"):
        raise DlError("qBittorrent has no connection (is the internet or the VPN up?)")
    queue, arrs = {}, {}
    for name, a in ARRS.items():
        conn = arr_set(name)
        if not conn:
            continue
        arrs[name] = conn
        records = arr_pages(name, conn, "queue?" + a["queue"])
        if any(r.get("status") == "downloadClientUnavailable" for r in records):
            raise DlError("%s cannot reach its download client" % name.title())
        for r in records:
            if r.get("downloadId"):
                queue.setdefault(str(r["downloadId"]).lower(), []).append((name, r))
    return {"qbit": call, "torrents": torrents, "info": info, "queue": queue, "arrs": arrs}


def dl_blocked(r):
    """Downloaded, and Sonarr or Radarr will not import it on their own."""
    state, health = r.get("trackedDownloadState"), r.get("trackedDownloadStatus")
    return state == "importBlocked" or (state not in ("failed", "failedPending") and health in ("warning", "error")
                                        and (state == "importPending" or r.get("status") == "completed"))


def dl_message(recs):
    """The first thing Sonarr or Radarr say about a download."""
    for _, r in recs:
        for m in r.get("statusMessages") or []:
            for text in (m.get("messages") or [m.get("title")]):
                if text:
                    return str(text)[:300]
        if r.get("errorMessage"):
            return str(r["errorMessage"])[:300]
    return ""


def dl_titles(recs):
    return {"%s:%s" % (name, r[ARRS[name]["id"]]) for name, r in recs if r.get(ARRS[name]["id"])}


def dl_history(arrs, h):
    """For a download that left the queue: (name, title keys, whether everything that was grabbed was imported)."""
    for name, conn in arrs.items():
        a = ARRS[name]
        records = [r for r in arr_pages(name, conn, "history?downloadId=%s&%s" % (h.upper(), a["history"])) if str(r.get("downloadId", "")).lower() == h]
        if records:
            grabbed = {r.get(a["unit"]) for r in records if r.get("eventType") == "grabbed"}
            imported = {r.get(a["unit"]) for r in records if r.get("eventType") == "downloadFolderImported"}
            title = next((r[a["title"]].get("title", "") for r in records if r.get(a["title"])), "")
            return title, {"%s:%s" % (name, r[a["id"]]) for r in records if r.get(a["id"])}, bool(grabbed) and grabbed <= imported
    return "", set(), False


def dl_limit_met(t):
    """qBittorrent's own ratio or seeding-time limit (minutes) is reached; below 0 means there is none."""
    ratio, minutes = t.get("max_ratio"), t.get("max_seeding_time")
    return ((ratio is not None and ratio >= 0 and (t.get("ratio") or 0) >= ratio)
            or (minutes is not None and minutes >= 0 and (t.get("seeding_time") or 0) >= minutes * 60))


def dl_private(call, t):
    """Unknown counts as private, except for a magnet still fetching its metadata (nothing was downloaded from anyone)."""
    value = t.get("private", t.get("is_private"))   # qBittorrent 5; older ones say it in the properties
    if value is None:
        try:
            props = json.loads(call("torrents/properties?hash=" + t["hash"]))
            value = props.get("is_private", props.get("isPrivate"))
        except Exception:
            pass
    return t.get("state") != "metaDL" if value is None else bool(value)


def dl_unwanted(call, h):
    """The name of a program or script inside a download, or ''. No answer is not 'none': DlError."""
    try:
        names = [str(f["name"]) for f in json.loads(call("torrents/files?hash=" + h))]
    except Exception as e:
        raise DlError(qbit_error(e)) from None
    return next((n.rpartition("/")[2] for n in names if os.path.splitext(n)[1].lower() in DL_BAD_EXT), "")


def dl_paths(torrents):
    """hash -> where its files are. A magnet without its file list has none yet."""
    return {h: str(t["content_path"]).replace("\\", "/").rstrip("/") for h, t in torrents.items()
            if t.get("content_path") and t.get("state") not in ("metaDL", "forcedMetaDL")}


def dl_shared(paths, h):
    """Whether another download's files are at, inside or around this one's: removing this one with its data could take them."""
    mine = paths.get(h)
    return bool(mine) and any(k != h and (p == mine or p.startswith(mine + "/") or mine.startswith(p + "/")) for k, p in paths.items() if p)


def dl_restart(memory, now):
    """After a check that could not judge, or a gap between checks: nothing was watched, so strikes and both 24-hour
    counts start again."""
    for seen in memory.values():
        seen.update(strikes=0, moved=now)
        seen.pop("sample", None)
        seen.pop("slow_since", None)


def dl_kept():
    """The kept downloads and titles. An unreadable list stops the check: nothing that was kept may be removed."""
    return {k: v for k, v in ignored_book().items() if v.get("lib") == "downloads"}


def dl_keeping(book, t, titles, rule):
    """(how it is kept, whether 'rule' must leave it alone, the keys that Stop ignoring takes)."""
    tag = "keep" in [x.strip().lower() for x in str(t.get("tags", "")).split(",")]
    keys = [k for k in ["qbit:" + t["hash"].lower(), *sorted(titles)] if k in book]
    held = tag or any(not book[k].get("rules") or rule in book[k]["rules"] for k in keys)
    by = "tag" if tag else "title" if any(not k.startswith("qbit:") for k in keys) else "download" if keys else ""
    return by, held, keys


def dl_age(seconds):
    days = int(seconds // 86400)
    return "%d day%s" % (days, "" if days == 1 else "s") if days else "%d h" % (seconds // 3600) if seconds >= 3600 else "%d min" % (seconds // 60)


def dl_state_word(t):
    state, progress = str(t.get("state", "")), "%d%%" % (100 * (t.get("progress") or 0))
    for word, states in (("downloading " + progress, ("downloading",)), ("seeding", ("uploading", "stalledUP", "forcedUP", "queuedUP")),
                         ("finished", ("pausedUP", "stoppedUP")), ("paused at " + progress, ("pausedDL", "stoppedDL")), ("queued", ("queuedDL",)),
                         ("forced, " + progress, ("forcedDL", "forcedMetaDL")), ("checking", ("checkingDL", "checkingUP", "checkingResumeData")),
                         ("stalled", ("stalledDL",)), ("getting metadata", ("metaDL",))):
        if state in states:
            return word
    return state or "unknown state"


def dl_rows(snap, prefs, memory, book, now, scheduled):
    """Judge every download. 'memory' (hash -> what earlier checks saw) is brought up to date; strikes are only added by a
    scheduled check with the automation on."""
    rules, auto = prefs["dlRules"], prefs["dlAuto"] and not READ_ONLY
    call, info = snap["qbit"], snap["info"]
    busy = False   # no download is called slow while the line is full or qBittorrent is throttled
    if rules["slow"]["on"]:
        try:
            limit = info.get("dl_rate_limit") or 0
            busy = call("transfer/speedLimitsMode").strip() == b"1" or (limit > 0 and (info.get("dl_info_speed") or 0) > 0.8 * limit)
        except Exception:
            busy = True
    paths = dl_paths(snap["torrents"])
    rows = []
    for h, t in snap["torrents"].items():
        recs, state = snap["queue"].get(h, []), str(t.get("state", ""))
        done, incomplete = int(t.get("completed") or 0), float(t.get("progress") or 0) < 1
        seen, progressed = memory.get(h), False
        if seen is None:   # 'since' is what is shown (qBittorrent's last activity), 'moved' only what the cleaner watched itself
            since = max(int(t.get("added_on") or 0), int(t.get("last_activity") or 0))
            seen = memory[h] = {"done": done, "moved": now, "since": since if state in DL_ACTIVE and 0 < since <= now else now, "rule": "", "strikes": 0}
        else:
            progressed = done > seen["done"]
            if progressed or state not in DL_ACTIVE:
                seen["moved"] = seen["since"] = now
            seen["done"] = done
        age, watched = now - seen.get("since", seen["moved"]), now - seen["moved"]
        speed, sample = None, seen.get("sample")
        if rules["slow"]["on"] and state == "downloading" and sample and now > sample[0]:   # the average since the last scheduled check
            speed = max(0, done - sample[1]) / (now - sample[0])
        if scheduled:
            seen["sample"] = [now, done]

        rule = ("blocked" if any(dl_blocked(r) for _, r in recs) else
                "missing" if state == "missingFiles" else
                "error" if state == "error" else   # disk full, lost mount: not the release's fault
                "failed" if any(r.get("trackedDownloadState") in ("failed", "failedPending") or r.get("status") == "failed" for _, r in recs) else
                "stalled" if incomplete and state == "stalledDL" else
                "metadata" if incomplete and state == "metaDL" else
                "slow" if incomplete and speed is not None and not busy and speed < rules["slow"]["kbps"] * 1024 else
                "seeding" if state in ("pausedUP", "stoppedUP") and not recs and dl_limit_met(t) else "")
        titles, imported = dl_titles(recs), False
        name = next((r[ARRS[a]["title"]].get("title", "") for a, r in recs if r.get(ARRS[a]["title"])), "")
        if rule == "seeding":
            name, titles, imported = dl_history(snap["arrs"], h)
        unknown = bool(snap["arrs"]) and not titles and (bool(recs) or incomplete or rule == "seeding")
        bad = dl_unwanted(call, h) if (incomplete or recs or rule == "seeding") and state != "metaDL" else ""
        if not rule:
            rule = "unwanted" if bad else "unknown" if unknown and age >= DL_LISTED_AFTER else ""
        private = dl_private(call, t) if rule in rules else bool(t.get("private", t.get("is_private")))
        shared = dl_shared(paths, h)
        by, held, keys = dl_keeping(book, t, titles, rule)

        why = ("" if rule not in rules else
               "not in Sonarr or Radarr" if unknown else
               "unwanted files" if bad else
               "this rule is off" if not rules[rule]["on"] else
               "private torrent" if private and not prefs["dlPrivate"] else
               "another download uses the same files" if shared else
               "already downloaded" if rule == "failed" and not incomplete else
               "import not confirmed" if rule == "seeding" and not imported else
               "not in a queue" if rule != "seeding" and not recs else "")
        would = rule in rules and not why and not held

        if not auto:
            seen["strikes"] = 0
        elif scheduled:
            counts = would and rule != "seeding" and not (progressed and rule != "slow")
            seen["strikes"] = (seen["strikes"] + 1 if seen["rule"] == rule else 1) if counts else 0
            seen["rule"] = rule
        elif held or (progressed and seen["rule"] != "slow"):
            seen["strikes"] = 0
        if not auto:
            seen.pop("slow_since", None)
        elif scheduled:
            if rule == "slow":
                seen.setdefault("slow_since", now)
            else:
                seen.pop("slow_since", None)
        long_enough = rule == "seeding" or (would and seen["strikes"] >= rules[rule]["strikes"] and
                                           (now - seen.get("slow_since", now) >= DL_SLOW_HOURS * 3600 if rule == "slow" else watched >= rules[rule]["hours"] * 3600))
        due = bool(auto and scheduled and would and long_enough)

        message = dl_message(recs) if rule in ("blocked", "failed", "error") else ""
        seeds = t.get("num_complete", -1)
        seeds = seeds if seeds is not None and seeds >= 0 else t.get("num_seeds") or 0
        problem = {"stalled": "stalled %s, %d seed%s" % (dl_age(age), seeds, "" if seeds == 1 else "s"),
                   "metadata": "stuck getting metadata %s" % dl_age(age),
                   "failed": "download failed" + (": " + message if message else ""),
                   "error": "qBittorrent reports an error" + (": " + message if message else ""),
                   "slow": "slow, %d KB/s" % ((speed or 0) // 1024),
                   "blocked": "waiting to import" + (": " + message if message else ""),
                   "missing": "files are missing",
                   "seeding": "done seeding, ratio %.1f" % (t.get("ratio") or 0),
                   "unwanted": "unwanted file: " + bad,
                   "unknown": dl_state_word(t) + ", not in Sonarr or Radarr"}.get(rule) or dl_state_word(t)
        plan = ("" if not rule else "keeps trying" if held else
                ("would remove" if rule == "seeding" else "would remove, search again") if would else
                "you decide" + (" (%s)" % why if why else ""))
        rows.append({"id": h, "name": name or str(t.get("name", h)), "file": str(t.get("name", "")), "rule": rule, "problem": problem, "plan": plan,
                     "attention": bool(rule) and not held and (rule not in ("stalled", "metadata") or age >= DL_LISTED_AFTER),
                     "private": private, "kept": by if held else "", "keys": keys, "titles": sorted(titles), "shared": shared,
                     "progress": round(float(t.get("progress") or 0), 3), "size": int(t.get("size") or 0),
                     "can": {"import": rule == "blocked", "search": bool(dl_titles(recs)) and not by and not shared, "remove": not by}, "due": due})
    rows.sort(key=lambda r: (not r["attention"], r["name"].lower(), r["file"]))
    return rows


def dl_search_again(snap, h):
    """Sonarr or Radarr remove it with its data and block the release; their "Redownload Failed" setting then searches again."""
    name, record = next((n, r) for n, r in snap["queue"][h] if r.get(ARRS[n]["id"]))
    arr_send(*snap["arrs"][name], "DELETE", "queue/%d?removeFromClient=true&blocklist=true&skipRedownload=false" % int(record["id"]))


def dl_delete(snap, h, files):
    snap["qbit"]("torrents/delete", {"hashes": h, "deleteFiles": "true" if files else "false"})


def dl_reannounce(call, hashes):
    """Ask the trackers for peers again. Never fails anything."""
    if hashes:
        try:
            call("torrents/reannounce", {"hashes": "|".join(hashes)})
        except Exception as e:
            log.warning("downloads: reannounce did not work: %s", str(e)[:160])


def dl_note(store, how, what, name, why):
    store.setdefault("log", []).insert(0, {"when": datetime.datetime.now().strftime("%d %b %Y %H:%M"), "how": how, "what": what, "name": name, "why": why})
    del store["log"][100:]
    log.info("downloads (%s): %s: %s (%s)", how, what, printable(name), printable(why))


def dl_auto(snap, rows, store):
    """Act on what is due, a few at most. The switch and the kept list are read again right before each one."""
    tried = 0
    for row in [r for r in rows if r["due"]]:
        if tried >= DL_MAX_REMOVE or not settings()["dlAuto"]:
            break
        tried += 1
        h = row["id"]
        try:
            with LOCK:   # a Keep pressed meanwhile is either seen here or waits until this one is done
                if dl_keeping(dl_kept(), snap["torrents"][h], row["titles"], row["rule"])[1]:
                    continue
                if row["rule"] == "seeding":
                    dl_delete(snap, h, True)
                else:
                    dl_search_again(snap, h)
        except Exception as e:
            log.warning("downloads: could not remove %s: %s", printable(row["name"]), str(e)[:200])
            continue
        dl_note(store, "automatic", "removed" if row["rule"] == "seeding" else "removed and blocked, search again", row["file"], row["problem"])
        store["torrents"].pop(h, None)
        rows.remove(row)
    dl_reannounce(snap["qbit"], [r["id"] for r in rows if r["kept"] and r["rule"] in ("stalled", "metadata") and not r["private"]])


def dl_look(scheduled):
    prefs, now = settings(), time.time()
    book, snap = dl_kept(), dl_fetch()
    store = read_json("downloads.json", {})
    memory = store.get("torrents", {})
    if scheduled and now - store.get("last", 0) > 3 * prefs["dlEvery"] * 60:   # the app was down, or checks stopped
        dl_restart(memory, now)
    rows = dl_rows(snap, prefs, memory, book, now, scheduled)
    store["torrents"] = {h: seen for h, seen in memory.items() if h in snap["torrents"]}
    if scheduled:
        store["last"] = now
        if prefs["dlAuto"] and not READ_ONLY:
            dl_auto(snap, rows, store)
    write_json("downloads.json", store)
    stalled = [r["name"] for r in rows if r["rule"] == "stalled" and r["attention"]]
    waiting = sum(1 for h, recs in snap["queue"].items() if h in snap["torrents"]
                  and any(r.get("trackedDownloadState") in ("importPending", "importBlocked") or dl_blocked(r) for _, r in recs))
    DL.update(error="", items=rows, summary={"stalled": len(stalled), "stalledTitles": stalled, "waitingImport": waiting,
                                             "queued": sum(t.get("state") == "queuedDL" for t in snap["torrents"].values())})


def dl_check(scheduled=False):
    with DL_LOCK:
        DL["queued"] = False
        try:
            dl_look(scheduled)
        except Exception as e:
            if not isinstance(e, DlError):
                log.exception("downloads check problem")
            error = str(e) if isinstance(e, DlError) else "the check did not work: see Settings > Logs"
            if error != DL["error"]:
                log.warning("downloads: nothing judged: %s", error)
            DL.update(error=error, items=[], summary=None)
            store = read_json("downloads.json", {})
            if store.get("torrents"):
                dl_restart(store["torrents"], time.time())   # an outage must not add up to a removal
                write_json("downloads.json", store)
        DL["checked"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def start_dl_check():
    """A check in the background (never a removal). One may wait behind the running one, no more."""
    if not DL["queued"]:
        DL["queued"] = True
        threading.Thread(target=dl_check, daemon=True).start()


def downloads_scheduler():
    last = None
    while True:
        try:
            if secret("qbitUrl") and (last is None or time.monotonic() - last >= settings()["dlEvery"] * 60):
                last = time.monotonic()
                dl_check(True)
        except Exception:
            log.exception("downloads scheduler problem")
        time.sleep(30)


def downloads_view():
    """GET /api/downloads, for the page and for scripts ('summary'). The counts are null when nothing could be judged."""
    empty = {"stalled": None, "stalledTitles": [], "waitingImport": None, "queued": None}
    return {"connected": {"qbit": bool(secret("qbitUrl")), "sonarr": bool(arr_set("sonarr")), "radarr": bool(arr_set("radarr"))},
            "auto": settings()["dlAuto"], "readOnly": READ_ONLY, "running": DL["queued"] or DL_LOCK.locked(), "checked": DL["checked"], "error": DL["error"],
            "summary": {"ok": DL["summary"] is not None, "checked": DL["checked"], **(DL["summary"] or empty)},
            "items": [{k: v for k, v in r.items() if k not in ("due", "titles", "shared")} | {"titled": bool(r["titles"])} for r in DL["items"]],
            "log": read_json("downloads.json", {}).get("log", [])[:20]}


def dl_import(snap, h):
    """Sonarr or Radarr's own manual import, only when every video has one certain match."""
    recs = snap["queue"].get(h, [])
    if not any(dl_blocked(r) for _, r in recs):
        raise DlError("it is not waiting to be imported")
    name = recs[0][0]
    a, label = ARRS[name], name.title()
    wanted, units = ({r.get(a[k]) for n, r in recs if n == name} - {None, 0} for k in ("id", "unit"))
    unsure = DlError("%s cannot match every file for certain: import it there by hand" % label)
    if len(wanted) != 1 or any(n != name for n, _ in recs):
        raise unsure
    try:
        found = arr_get(*snap["arrs"][name], "manualimport?downloadId=%s&filterExistingFiles=false" % h.upper())
    except Exception as e:
        raise DlError(arr_error(e, name)) from None
    files, taken, rejected = [], set(), ""
    for f in found:
        path = str(f.get("path", ""))
        base = path.replace("\\", "/").rpartition("/")[2]
        if os.path.splitext(base)[1].lower() not in VIDEO or SAMPLE.search(base):
            continue
        if f.get("rejections"):
            rejected = rejected or str(f["rejections"][0].get("reason", ""))[:200]
            continue
        if name == "sonarr":
            title = (f.get("series") or {}).get("id")
            covers = {e.get("id") for e in f.get("episodes") or []}
        else:
            title = (f.get("movie") or {}).get("id")
            covers = {title}
        if title not in wanted or not covers or not covers <= units or covers & taken or not ((f.get("quality") or {}).get("quality") or {}).get("id"):
            raise unsure
        taken |= covers
        entry = {k: f[k] for k in ("path", "folderName", "quality", "languages", "releaseGroup", "indexerFlags", "releaseType") if f.get(k) is not None}
        entry["downloadId"] = h.upper()
        entry.update({"seriesId": title, "episodeIds": sorted(covers)} if name == "sonarr" else {"movieId": title})
        files.append(entry)
    if not files:
        raise DlError("%s offers no file to import%s" % (label, ": " + rejected if rejected else ""))
    try:
        arr_send(*snap["arrs"][name], "POST", "command", {"name": "ManualImport", "importMode": "auto", "files": files})
    except Exception as e:
        raise DlError(arr_error(e, name)) from None
    return "asked %s to import %d file%s" % (label, len(files), "" if len(files) == 1 else "s")


def dl_act(what, ids):
    """The buttons of the Downloads page. Everything is read again first: the page may be old."""
    if what not in ("import", "search", "remove", "resume") or not isinstance(ids, list):
        return {"done": 0, "errors": ["reload the page and try again"]}
    with DL_LOCK:
        try:
            book, snap = dl_kept(), dl_fetch()
        except DlError as e:
            return {"done": 0, "errors": ["Nothing was done: %s" % e]}
        rows = {r["id"]: r for r in DL["items"]}
        store = read_json("downloads.json", {})
        done, errors, gone = 0, [], set()
        for h in dict.fromkeys(i for i in ids if isinstance(i, str)):
            t = snap["torrents"].get(h)
            if not t:
                errors.append("That download is gone: press Check now")
                continue
            recs, label = snap["queue"].get(h, []), str(t.get("name", h))
            by = dl_keeping(book, t, dl_titles(recs) | set(rows.get(h, {}).get("titles", [])), "")[0]
            try:
                if what == "import":
                    said = dl_import(snap, h)
                elif what == "resume":
                    try:
                        snap["qbit"]("torrents/start", {"hashes": h})
                    except urllib.error.HTTPError as e:
                        if e.code != 404:   # qBittorrent 4 calls it resume
                            raise
                        snap["qbit"]("torrents/resume", {"hashes": h})
                    said = "resumed"
                    dl_restart({h: s for h, s in store.get("torrents", {}).items() if h == t["hash"].lower()}, time.time())
                elif by:
                    raise DlError("it has the keep tag in qBittorrent" if by == "tag" else "it is kept: press Stop ignoring first")
                elif what == "search":
                    if not dl_titles(recs):
                        raise DlError("Sonarr and Radarr do not have it in their queue: use Remove, keep files")
                    if dl_shared(dl_paths(snap["torrents"]), h):
                        raise DlError("another download uses the same files: use Remove, keep files")
                    dl_search_again(snap, h)
                    said = "removed and blocked, search again"
                else:
                    dl_delete(snap, h, False)
                    said = "removed, files kept"
            except Exception as e:
                errors.append("%s: %s" % (label, e if isinstance(e, DlError) else seerr_error_text(e, "qBittorrent, Sonarr or Radarr")))
                continue
            done += 1
            if what in ("search", "remove"):
                gone.add(h)
            dl_note(store, "you", said, label, rows.get(h, {}).get("problem", ""))
        if done:
            write_json("downloads.json", store)
            DL["items"] = [r for r in DL["items"] if r["id"] not in gone]
    if done:
        start_dl_check()
    return {"done": done, "errors": errors[:20]}


def dl_ignore(ids, title, rules):
    """Keep: the automation leaves these alone (this download, or every download of its show or film), for every rule or
    only the ones named. An id that is already a kept key only gets new rules."""
    if not isinstance(ids, list):
        return {"done": 0, "errors": ["reload the page and try again"]}
    chosen = [r for r in DL_RULES if isinstance(rules, list) and r in rules]
    if len(chosen) == len(DL_RULES):
        chosen = []   # every rule
    rows = {r["id"]: r for r in DL["items"]}
    done, errors, keys, quiet = 0, [], [], []
    said = {"rules": chosen, "cat": ", ".join(chosen) if chosen else "every rule"}
    with LOCK:
        book = ignored_book()
        for i in [i for i in ids if isinstance(i, str)]:
            if book.get(i, {}).get("lib") == "downloads":
                book[i].update(said)
                done += 1
                continue
            row = rows.get(i)
            new = (row["titles"] if title else ["qbit:" + i]) if row else []
            if not new:
                errors.append("Only this download can be kept: Sonarr and Radarr do not know it" if row else "That download is gone: press Check now")
                continue
            for k in new:
                book[k] = {"lib": "downloads", "group": row["name"], "name": "every download of this title" if title else row["file"],
                           "when": datetime.date.today().isoformat(), **said}
            keys += new
            done += 1
            if row["rule"] in ("stalled", "metadata") and not row["private"]:
                quiet.append(i)
        write_json("ignored.json", book)
    log.info("ignore: %d downloads", done)
    if quiet and not READ_ONLY:   # kept and stalled: ask the trackers once now; each scheduled check asks again
        def ask():
            try:
                dl_reannounce(qbit_client(secret("qbitUrl"), secret("qbitUser"), secret("qbitPassword")), quiet)
            except Exception as e:
                log.warning("downloads: reannounce did not work: %s", str(e)[:160])
        threading.Thread(target=ask, daemon=True).start()
    start_dl_check()
    return {"done": done, "errors": errors[:20], "keys": keys}


# --- remove: a title you did not like, deleted everywhere (only when you ask) --------------------
# The list comes from Sonarr and Radarr. Everything about a title is looked up BEFORE anything is deleted; then Sonarr or
# Radarr remove it (with their recycle bin, if one is set), and only after that the download copies, Seerr and Plex.
# See docs/remove.md.
REMOVE_LOCK = threading.Lock()
REMOVE_MAX = 20
REMOVE_WAIT = 15   # seconds for Sonarr or Radarr to finish deleting a folder
REMOVE_KINDS = {"tv": ("sonarr", "series", "tvdbId", "tvdb"), "movies": ("radarr", "movie", "tmdbId", "tmdb")}


def remove_items():
    """(every show and film Sonarr and Radarr have, newest first; what could not be read)."""
    items, errors = [], []
    for kind, (name, path, ident, _) in REMOVE_KINDS.items():
        conn = arr_set(name)
        if not conn:
            continue
        try:
            for r in arr_get(*conn, path):
                if not r.get(ident):
                    continue
                stats = r.get("statistics") or {}
                items.append({"id": "%s:%s" % (kind, int(r[ident])), "kind": kind, "arrId": int(r["id"]), "title": str(r.get("title", "")),
                              "year": r.get("year") or "", "added": str(r.get("added", "")), "path": str(r.get("path", "")),
                              "tmdb": r.get("tmdbId"), "size": int(stats.get("sizeOnDisk", r.get("sizeOnDisk", 0)) or 0),
                              "files": int(stats.get("episodeFileCount", 1 if r.get("hasFile") else 0) or 0),
                              "seasons": int(stats.get("seasonCount", 0) or 0)})
        except Exception as e:
            errors.append(arr_error(e, name))
    return sorted(items, key=lambda i: i["added"], reverse=True), errors


def remove_label(i):
    year = "(%s)" % i["year"]   # some titles carry the year already
    return "%s %s" % (i["title"], year) if i["year"] and not i["title"].endswith(year) else i["title"]


def plex_index():
    """{item id: Plex's entry}, matched by the tvdb or tmdb number only, never by name. None when Plex is not set up."""
    url, token = address_and_key("plexUrl", "plexToken")
    if not url or not token:
        return None
    head = {"Accept": "application/json", "X-Plex-Token": token}
    found = {}
    for section in json.loads(fetch(url + "/library/sections", headers=head))["MediaContainer"].get("Directory", []):
        kind = {"movie": "movies", "show": "tv"}.get(section.get("type"))
        if not kind:
            continue
        listed = json.loads(fetch("%s/library/sections/%s/all?includeGuids=1" % (url, urllib.parse.quote(str(section["key"]))),
                                  limit=50 * MB, headers=head, timeout=60))["MediaContainer"].get("Metadata", [])
        prefix = REMOVE_KINDS[kind][3] + "://"
        for m in listed:
            for guid in m.get("Guid", []):
                if str(guid.get("id", "")).startswith(prefix):
                    found.setdefault("%s:%s" % (kind, guid["id"][len(prefix):]), []).append(m)
    return found


def plex_watched(kind, entries):
    if not entries:
        return None, None
    if kind == "movies":
        return int(any(m.get("viewCount") for m in entries)), 1
    return max(int(m.get("viewedLeafCount") or 0) for m in entries), max(int(m.get("leafCount") or 0) for m in entries)


def remove_view():
    """GET /api/remove."""
    items, errors = remove_items()
    try:
        plex = plex_index() or {}
    except Exception as e:
        plex = {}
        errors.append(seerr_error_text(e, "Plex") + ": what you have watched is not shown")
    try:
        book = ignored_book()
    except DlError as e:
        book = {}
        errors.append(str(e))
    out = []
    for i in items:
        watched, episodes = plex_watched(i["kind"], plex.get(i["id"]))
        out.append({k: i[k] for k in ("id", "kind", "title", "year", "added", "size", "files", "seasons")}
                   | {"watched": watched, "episodes": episodes, "kept": "remove:" + i["id"] in book})
    return {"items": out, "errors": errors, "connected": {n: bool(arr_set(n)) for n in ARRS}, "readOnly": READ_ONLY,
            "log": read_json("remove.json", [])[:20]}


def under(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def download_copy(path, ctx):
    """A file Sonarr or Radarr imported from, if it is still there and is safe to delete: inside the download folder, and
    not in a library, in Junk or in a recycle bin (links and '..' are resolved first)."""
    if not path:
        return None
    real = os.path.realpath(path)
    if not under(real, ctx["downloads"]) or real == ctx["downloads"] or any(under(real, n) for n in ctx["never"]) or not os.path.isfile(real):
        return None
    return real


def remove_context(chosen):
    """What all the chosen titles share: the connections and every torrent with its files. Raises DlError: then nothing is deleted."""
    ctx = {"arrs": {n: arr_set(n) for n in ARRS if arr_set(n)}, "qbit": None, "torrents": {}, "files": {}, "notes": [],
           "downloads": os.path.realpath(os.path.join(DATA, os.environ.get("DOWNLOADS_DIR", "torrents")))}
    ctx["ids"] = {(REMOVE_KINDS[i["kind"]][0], i["arrId"]) for i in chosen}
    url = secret("qbitUrl")
    if url:
        try:
            ctx["qbit"] = qbit_client(url, secret("qbitUser"), secret("qbitPassword"))
            ctx["torrents"] = {t["hash"].lower(): t for t in json.loads(ctx["qbit"]("torrents/info"))}
            for h, t in ctx["torrents"].items():   # the exact files: a folder name says nothing about who else is in it
                names = [f["name"] for f in json.loads(ctx["qbit"]("torrents/files?hash=" + h))]
                ctx["files"][h] = {os.path.realpath(os.path.join(base, n)) for base in (t.get("save_path"), t.get("download_path")) if base for n in names}
        except Exception as e:
            raise DlError(qbit_error(e)) from None
    else:
        ctx["notes"].append("qBittorrent is not connected: torrents and download copies are left where they are")
    never = [os.path.join(DATA, folder) for folder in LIBRARIES.values()] + [JUNK]
    ctx["recycle"] = {}
    for name, conn in ctx["arrs"].items():
        try:
            media = arr_get(*conn, "config/mediamanagement", 30)
        except Exception as e:
            raise DlError(arr_error(e, name)) from None
        folder = str(media.get("recycleBin") or "")
        ctx["recycle"][name] = int(media.get("recycleBinCleanupDays") or 0) or -1 if folder else 0   # -1: kept until emptied
        if folder:
            never.append(folder)
    ctx["never"] = [os.path.realpath(n) for n in never]
    try:
        ctx["plex"] = plex_index()
    except Exception as e:
        ctx["plex"] = None
        ctx["notes"].append(seerr_error_text(e, "Plex") + ": what you have watched is not known")
    return ctx


VIDEO_EXT = (".mkv", ".mp4", ".avi", ".m4v", ".ts", ".mov", ".wmv", ".mpg", ".iso", ".m2ts")


def remove_plan(i, ctx):
    """Everything known about one title, before anything is touched. Raises when Sonarr or Radarr cannot say."""
    name, path, _, _ = REMOVE_KINDS[i["kind"]]
    conn, key = ctx["arrs"][name], ARRS[name]["id"]
    try:
        history = arr_get(*conn, "history/%s?%s=%d" % (path, key, i["arrId"]))
        queue = arr_pages(name, conn, "queue?" + ARRS[name]["queue"])
    except DlError:
        raise
    except Exception as e:
        raise DlError(arr_error(e, name)) from None
    linked = {str(r.get("downloadId") or "").lower() for r in history + [q for q in queue if q.get(key) == i["arrId"]]}
    imported = {os.path.realpath(x) for x in ((r.get("data") or {}).get("droppedPath") for r in history) if x}
    copies = {c for c in (download_copy(x, ctx) for x in imported) if c} if ctx["qbit"] else set()
    torrents, notes = [], []
    for h in sorted(ctx["torrents"]):
        files = ctx["files"].get(h, set())
        if h not in linked and not files & copies:
            continue
        label = str(ctx["torrents"][h].get("name", h))
        owners = {(name, i["arrId"])}
        for other, other_conn in ctx["arrs"].items():
            records = arr_pages(other, other_conn, "history?downloadId=%s" % h.upper())
            owners |= {(other, r.get(ARRS[other]["id"])) for r in records if str(r.get("downloadId", "")).lower() == h}
        why = ""
        if not owners <= ctx["ids"]:
            why = "also holds another title"
        elif h not in linked and any(f.lower().endswith(VIDEO_EXT) and f not in imported for f in files):
            why = "holds videos that did not come from this title"
        elif any(under(f, n) for f in files for n in ctx["never"]):
            why = "has files inside a library or a recycle bin"
        if why:
            notes.append("the torrent %s %s: it stays" % (printable(label), why))
        else:
            torrents.append({"hash": h, "name": label, "owners": owners, "size": int(ctx["torrents"][h].get("total_size") or ctx["torrents"][h].get("size") or 0)})
    in_a_torrent = set().union(*ctx["files"].values()) if ctx["files"] else set()
    copies = sorted(copies - in_a_torrent)   # a torrent's files go with the torrent, or stay with it
    seerr = None
    if secret("seerrUrl") and secret("seerrKey") and i["tmdb"]:
        try:
            info = seerr_api("GET", "/%s/%d" % ("tv" if i["kind"] == "tv" else "movie", int(i["tmdb"])), timeout=20).get("mediaInfo")
            seerr = info.get("id") if info else None
        except urllib.error.HTTPError as e:
            if e.code != 404:
                notes.append(seerr_error_text(e) + ": its entry stays")
        except Exception as e:
            notes.append(seerr_error_text(e) + ": its entry stays")
    return {"item": i, "torrents": torrents, "copies": copies, "seerr": seerr, "plex": (ctx["plex"] or {}).get(i["id"], []),
            "recycleDays": ctx["recycle"][name], "errors": notes}


def remove_untied(going, ctx):
    """Of these torrents, the ones that share no file with a torrent that stays."""
    while True:
        tied = {h for h in going if any(ctx["files"].get(h, set()) & ctx["files"].get(o, set()) for o in ctx["torrents"] if o not in going)}
        if not tied:
            return going
        going = going - tied


def remove_plans(chosen, ctx):
    """(a plan per title, their fingerprint). A torrent that shares a file with a torrent that stays, stays too."""
    plans = [remove_plan(i, ctx) for i in chosen]
    going = remove_untied({t["hash"] for p in plans for t in p["torrents"]}, ctx)
    for p in plans:
        p["errors"] += ["the torrent %s shares files with a torrent that stays: it stays" % printable(t["name"]) for t in p["torrents"] if t["hash"] not in going]
        p["torrents"] = [t for t in p["torrents"] if t["hash"] in going]
    seen = [[p["item"]["id"], p["item"]["path"], p["item"]["files"], p["item"]["size"], p["recycleDays"], p["copies"], [[t["hash"], sorted(ctx["files"].get(t["hash"], ()))] for t in p["torrents"]]] for p in plans]
    return plans, hashlib.sha256(json.dumps(seen).encode()).hexdigest()


def remove_chosen(ids):
    """(the chosen items, why not). Ids are the ones GET /api/remove gave."""
    if not isinstance(ids, list) or not ids or len(ids) > REMOVE_MAX or not all(isinstance(x, str) for x in ids):
        return [], "tick between 1 and %d titles" % REMOVE_MAX
    items, errors = remove_items()
    if errors:
        return [], errors[0]
    listed = {i["id"]: i for i in items}
    if any(x not in listed for x in ids):
        return [], "that title is not in Sonarr or Radarr any more: reload the page"
    book = ignored_book()
    if any("remove:" + x in book for x in ids):
        return [], "one of these is kept: stop keeping it first"
    return [listed[x] for x in dict.fromkeys(ids)], ""


def remove_preview(ids):
    """POST /api/remove-preview: what deleting would touch. Changes nothing."""
    try:
        chosen, why = remove_chosen(ids)
        if why:
            return {"done": 0, "errors": [why], "plans": []}
        ctx = remove_context(chosen)
        planned, token = remove_plans(chosen, ctx)
        plans = []
        for p in planned:
            i = p["item"]
            watched, episodes = plex_watched(i["kind"], p["plex"])
            plans.append({"id": i["id"], "name": remove_label(i), "files": i["files"], "size": i["size"], "recycleDays": p["recycleDays"],
                          "torrents": [{"name": t["name"], "size": t["size"]} for t in p["torrents"]],
                          "copies": [os.path.relpath(c, DATA).replace(os.sep, "/") for c in p["copies"]],
                          "copySize": sum(os.path.getsize(c) for c in p["copies"] if os.path.isfile(c)),
                          "plex": {"watched": watched, "trash": bool(settings()["plexTrash"])} if p["plex"] else None,
                          "episodes": episodes, "seerr": p["seerr"] is not None, "errors": p["errors"]})
        return {"done": len(plans), "errors": ctx["notes"], "plans": plans, "token": token}
    except DlError as e:
        return {"done": 0, "errors": [str(e)], "plans": []}


def remove_from_library(p, ctx):
    """(did the title leave Sonarr or Radarr?, what to say). Asks again afterwards: an error answer can follow a delete
    that happened, and the files can take a moment to go."""
    i = p["item"]
    name, path, _, _ = REMOVE_KINDS[i["kind"]]
    failed = ""
    try:
        arr_send(*ctx["arrs"][name], "DELETE", "%s/%d?deleteFiles=true" % (path, i["arrId"]))
    except Exception as e:
        failed = arr_error(e, name)
    try:
        arr_get(*ctx["arrs"][name], "%s/%d" % (path, i["arrId"]), 30)
        return False, "nothing was removed: " + (failed or "%s still lists it" % name.title())
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False, "could not check %s: look there before trying again" % name.title()
    except Exception:
        return False, "could not check %s: look there before trying again" % name.title()
    folder = i["path"].replace("\\", "/").rstrip("/").rpartition("/")[2]
    if folder in ("", ".", ".."):
        return True, ""
    local = os.path.realpath(i["path"])   # Sonarr and Radarr see the same data folder, whichever root folder it is in
    if not under(local, DATA):
        local = os.path.join(DATA, LIBRARIES[i["kind"]], folder)
    until = time.monotonic() + REMOVE_WAIT
    while os.path.exists(local) and time.monotonic() < until:
        time.sleep(0.1)
    return True, "removed from %s, but its folder is still on disk" % name.title() if os.path.exists(local) else ""


def remove_delete(ids, token):
    """POST /api/remove. 'token' is the one the preview gave: if what would be deleted has changed since, nothing is."""
    if READ_ONLY:
        return {"done": 0, "errors": ["preview mode: nothing was changed"]}
    if not REMOVE_LOCK.acquire(blocking=False):
        return {"done": 0, "errors": ["a removal is already running"]}
    try:
        chosen, why = remove_chosen(ids)
        if why:
            return {"done": 0, "errors": [why]}
        ctx = remove_context(chosen)
        plans, now = remove_plans(chosen, ctx)
        if token != now:
            return {"done": 0, "errors": ["something changed since you looked: nothing was deleted, check again"]}
        errors, gone, left = list(ctx["notes"]), [], {}
        for p in plans:   # every library entry first: a torrent two titles share goes only when both have gone
            removed, note = remove_from_library(p, ctx)
            left[p["item"]["id"]] = p["errors"] + ([note] if note else [])
            if removed:
                gone.append(p)
        owners_gone = {(REMOVE_KINDS[p["item"]["kind"]][0], p["item"]["arrId"]) for p in gone}
        handled = set()
        asked = {t["hash"] for p in plans for t in p["torrents"] if t["owners"] <= owners_gone and p in gone}
        allowed = remove_untied(asked, ctx)   # again: a torrent that now stays protects the files it shares
        for p in gone:
            problems = left[p["item"]["id"]]
            for t in p["torrents"]:
                if t["hash"] in handled:
                    continue
                if not t["owners"] <= owners_gone:
                    problems.append("the torrent %s stays: it also holds a title that was not removed" % printable(t["name"]))
                    continue
                if t["hash"] not in allowed:
                    problems.append("the torrent %s stays: it shares files with a torrent that stays" % printable(t["name"]))
                    continue
                handled.add(t["hash"])
                try:
                    ctx["qbit"]("torrents/delete", {"hashes": t["hash"], "deleteFiles": "true"})
                except Exception as e:
                    problems.append("the torrent %s stays: %s" % (printable(t["name"]), qbit_error(e)))
            for c in p["copies"]:
                try:
                    if download_copy(c, ctx) == c:   # looked at again, right before it goes
                        os.remove(c)
                        parent = os.path.dirname(c)
                        if parent != ctx["downloads"] and not os.listdir(parent):
                            os.rmdir(parent)
                except OSError as e:
                    problems.append("%s stays: %s" % (printable(os.path.basename(c)), e.strerror or "could not be deleted"))
            if p["seerr"] is not None:
                try:
                    seerr_api("DELETE", "/media/%d" % int(p["seerr"]), timeout=30)
                except Exception as e:
                    problems.append("Seerr entry stays: " + seerr_error_text(e))
        for kind in sorted({p["item"]["kind"] for p in gone if p["plex"]}):   # only asked to rescan: Plex never deletes a file for us
            errors += plex_scan(kind, settings()["plexTrash"])["errors"]
        for p in plans:
            errors += ["%s: %s" % (remove_label(p["item"]), x) for x in left[p["item"]["id"]]]
        if gone:
            now_text = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            entries = [{"when": now_text, "name": remove_label(p["item"]), "size": p["item"]["size"], "left": left[p["item"]["id"]]} for p in gone]
            for e in entries:
                log.info("remove: %s", printable(e["name"]))
            try:
                write_json("remove.json", (entries + read_json("remove.json", []))[:50])
            except OSError:
                errors.append("removed, but the list of what was removed could not be saved")
        return {"done": len(gone), "errors": errors}
    except DlError as e:
        return {"done": 0, "errors": [str(e)]}
    finally:
        REMOVE_LOCK.release()


# --- optional built-in password login (only when no gate is set) ---------------
# Precedence: TRUSTED_GATE, then CONFIG/password.json (written by --set-password, read once at start), else refuse all.
CLOCK = time.monotonic
PASSWORD = None                       # the loaded record, or None
PASSWORD_LEN = (12, 1024)
LOGIN_BODY = 1024                     # bytes
SCRYPT = {"n": 2 ** 17, "r": 8, "p": 1}
SCRYPT_MEM = 256 * MB
IDLE, LIFETIME, MAX_SESSIONS = 30 * 60, 12 * 3600, 20
MAX_TRACKED = 1000                    # addresses with failed sign-ins that are remembered
QUIET = 3600                          # an address with no failure for this long starts again from zero
AUTH_LOCK = threading.Lock()          # guards the four tables below
VERIFY_LOCK = threading.Lock()        # one password check at a time (each takes 128 MB)
SESSIONS = {}                         # sha256(token) -> [created, last used], oldest first
FAILS = {}                            # address -> [failures, locked until, last failure], least recently failed first
GLOBAL_FAILS = []                     # when the last failures happened, from any address
GLOBAL_UNTIL = [0]


def scrypt_hash(password, salt, n, r, p):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=SCRYPT_MEM)


def read_password():
    """The stored record if every field is sane and this Python can check it, else None."""
    if not hasattr(hashlib, "scrypt"):
        return None
    try:
        rec = read_json("password.json", None)
        n, r, p = rec["n"], rec["r"], rec["p"]
        if rec["v"] != 1 or rec["alg"] != "scrypt" or any(type(x) is not int for x in (n, r, p)):
            return None
        if not (2 ** 14 <= n <= 2 ** 20 and n & (n - 1) == 0 and 1 <= r <= 32 and 1 <= p <= 4 and 128 * r * (n + p + 2) <= SCRYPT_MEM):
            return None
        salt, digest = bytes.fromhex(rec["salt"]), bytes.fromhex(rec["hash"])
    except (KeyError, TypeError, ValueError, RecursionError):
        return None
    return {"n": n, "r": r, "p": p, "salt": salt, "hash": digest} if len(salt) == 16 and len(digest) == 32 else None


def auth_mode():
    return "gate" if TRUSTED_GATE else "password" if PASSWORD else "none"


def load_auth():
    """Once, at start: pick the sign-in method and say which one in the log."""
    global PASSWORD
    PASSWORD = None
    present = os.path.exists(os.path.join(CONFIG, "password.json"))
    if TRUSTED_GATE:
        if present:
            log.warning("TRUSTED_GATE is set, so password.json is ignored: the gate does the sign-in")
    else:
        PASSWORD = read_password()
        if present and not PASSWORD:
            log.warning("password.json cannot be used (damaged, unknown format, or no scrypt in this Python): run --set-password again")
    mode = auth_mode()
    log.info("auth: %s", "none (every request refused)" if mode == "none" else mode)
    return mode


def set_password(ask=None):
    """python app.py --set-password: ask twice, store only a salted scrypt hash. Returns the exit code."""
    ask = ask or getpass.getpass
    if not hasattr(hashlib, "scrypt"):
        print("This Python has no scrypt: password sign-in cannot be used.")
        return 1
    try:
        first, second = ask("New password: "), ask("Again: ")
        request = json.dumps({"password": first}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")  # what the sign-in page sends
    except (EOFError, KeyboardInterrupt, UnicodeError):
        print("Nothing was changed.")
        return 1
    low, high = PASSWORD_LEN
    if first != second:
        print("The two passwords differ. Nothing was changed.")
        return 1
    if not low <= len(first) <= high or len(request) > LOGIN_BODY:
        print("Use %d to %d characters, and no more than about 1000 bytes (accented letters count double). Nothing was changed." % (low, high))
        return 1
    salt = os.urandom(16)
    record = {"v": 1, "alg": "scrypt", **SCRYPT, "salt": salt.hex(), "hash": scrypt_hash(first, salt, **SCRYPT).hex()}
    os.makedirs(CONFIG, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="password.", suffix=".tmp", dir=CONFIG)  # created with mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, os.path.join(CONFIG, "password.json"))
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    print("Password saved. Restart the cleaner to use it." + (" (TRUSTED_GATE is set, so it is ignored until you remove it.)" if TRUSTED_GATE else ""))
    return 0


def verify_password(password):
    rec = PASSWORD
    try:
        return hmac.compare_digest(scrypt_hash(password, rec["salt"], rec["n"], rec["r"], rec["p"]), rec["hash"])
    except (ValueError, TypeError, MemoryError, OSError):  # never logged: the error text can quote the password
        return False


def token_key(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def new_session():
    token, now = secrets.token_urlsafe(32), CLOCK()
    with AUTH_LOCK:
        for key, (born, used) in list(SESSIONS.items()):
            if now - used > IDLE or now - born > LIFETIME:
                del SESSIONS[key]
        while len(SESSIONS) >= MAX_SESSIONS:
            del SESSIONS[next(iter(SESSIONS))]
        SESSIONS[token_key(token)] = [now, now]
    return token


def session_ok(tokens):
    now = CLOCK()
    with AUTH_LOCK:
        for token in tokens:
            key = token_key(token)
            born, used = SESSIONS.get(key, (None, None))
            if born is None:
                continue
            if now - used > IDLE or now - born > LIFETIME:
                del SESSIONS[key]
                continue
            SESSIONS[key][1] = now
            return True
    return False


def drop_sessions(tokens):
    with AUTH_LOCK:
        for token in tokens:
            SESSIONS.pop(token_key(token), None)


def locked_for(ip):
    """Seconds this address still has to wait (0 = it may try)."""
    with AUTH_LOCK:
        return max(0, GLOBAL_UNTIL[0] - CLOCK(), FAILS.get(ip, (0, 0))[1] - CLOCK())


def note_failure(ip):
    """5 failures from one address: wait 1, 2, 4, 8, then 15 minutes. 20 from anywhere in 10 minutes: nobody signs in for 10."""
    now = CLOCK()
    with AUTH_LOCK:
        rec = FAILS.pop(ip, None)
        if not rec or now - rec[2] > QUIET:
            rec = [0, 0, now]
        rec[0], rec[2] = rec[0] + 1, now
        if rec[0] >= 5:
            rec[1] = now + 60 * min(15, 2 ** min(rec[0] - 5, 4))
            log.warning("login locked for %s after %d failures", ip, rec[0])
        FAILS[ip] = rec
        while len(FAILS) > MAX_TRACKED:
            del FAILS[next(iter(FAILS))]
        GLOBAL_FAILS[:] = [t for t in GLOBAL_FAILS if now - t < 600] + [now]
        if len(GLOBAL_FAILS) >= 20:
            GLOBAL_UNTIL[0] = now + 600
            del GLOBAL_FAILS[:]
            log.warning("login locked for everyone for 10 minutes: too many failures")


def host_allowed(header):
    """Against DNS rebinding: only an IP address, localhost or a name listed in ALLOWED_HOSTS."""
    m = re.fullmatch(r"\[([^\]]*)\](?::\d{1,5})?|([^:\[\]]+)(?::\d{1,5})?", header or "")
    if not m:
        return False
    try:
        if m.group(1) is not None:
            ipaddress.IPv6Address(m.group(1))
        else:
            name = m.group(2).lower()
            if name != "localhost" and name not in ALLOWED_HOSTS:
                ipaddress.IPv4Address(name)
    except ValueError:
        return False
    return True


def cookie_name():
    return "__Host-mc_session" if COOKIE_SECURE else "mc_session"


def session_cookie(value, extra=""):
    return "%s=%s; HttpOnly; SameSite=Strict; Path=/%s%s" % (cookie_name(), value, "; Secure" if COOKIE_SECURE else "", extra)


# what a stranger may fetch in password mode
PUBLIC = {"/login": ("login.html", "text/html"), "/login.js": ("login.js", "text/javascript"),
          "/login.css": ("login.css", "text/css"), "/logo.svg": ("logo.svg", "image/svg+xml"),
          "/favicon.svg": ("favicon.svg", "image/svg+xml")}
LOGIN_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'"

# the main page: never inside a frame (no script-src here, a gate may add its own scripts)
PAGE_HEADERS = [("X-Frame-Options", "DENY"), ("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")]


def printable(text):
    """For the log: control characters are written out, so a request cannot forge lines or drive a terminal."""
    return text.encode("unicode_escape").decode("ascii")


def without_knas(page):
    """The page for password mode: there is no kNAS in front, so its files are left out and ui/local.css gives the colours."""
    page = re.sub(rb'<script src="/_knas/[a-z]+\.js"></script>\r?\n?', b"", page)
    page = re.sub(rb'<link rel="stylesheet" href="/_knas/[a-z]+\.css">', b"", page)
    page = page.replace("Media Cleaner · kNAS".encode(), b"Media Cleaner")
    return page.replace(b'<link rel="stylesheet" href="ui/base.css">', b'<link rel="stylesheet" href="ui/local.css"><link rel="stylesheet" href="ui/base.css">')


CLIENT_ERRORS = [0, 0]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # one request per connection: an unread body must not become the next request
    timeout = 30  # seconds a socket read or write may stall; the work between them (scan, clean) is not limited

    def parse_request(self):
        """Before any handler: how long the body is must be beyond doubt, or a proxy in front and this server could disagree
        about where the next request starts (request smuggling). Anything doubtful gets 400 and the connection closes."""
        if not super().parse_request():
            return False
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.defects or self.headers.get("Transfer-Encoding") is not None or len(lengths) > 1
                or any(not re.fullmatch(r"[0-9]{1,12}", v.strip(" \t")) for v in lengths)
                or (self.command in ("GET", "HEAD") and any(int(v) for v in lengths))):
            self.close_connection = True
            self.reply(400, "bad request", "text/plain")
            return False
        return True

    def log_request(self, code="-", size="-"):  # successful requests are not logged; problems are
        if not str(code).startswith("2") and str(code) != "303":  # 303 = off to the sign-in page
            log.warning("http %s %s from %s", code, printable(self.requestline[:120]), self.client_address[0])

    def log_error(self, fmt, *args):
        if not fmt.startswith("Request timed out"):  # an idle connection a browser kept open: normal
            log.warning("http problem: %s from %s", printable((fmt % args)[:160]), self.client_address[0])

    def log_message(self, fmt, *args):
        pass

    def reply(self, code, body, kind="application/json", headers=()):
        data = body if isinstance(body, bytes) else body.encode("utf-8", "replace")
        squeeze = len(data) > 2000 and not kind.startswith("image/j") and "gzip" in self.headers.get("Accept-Encoding", "")
        if squeeze:
            data = gzip.compress(data, 5)
        self.send_response(code)
        if squeeze:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", kind if isinstance(body, bytes) else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")  # the page and the data are always fetched fresh (a phone kept showing an old copy)
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers:
            self.send_header(name, value)
        if code in (401, 413) or self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def allowed(self):
        """Only the kNAS gate may call (it has checked the sign-in); anything else gets 401."""
        if self.client_address[0] in TRUSTED_GATE and self.headers.get("Remote-User"):
            return True
        self.reply(401, json.dumps({"error": "sign in through kNAS"}))
        return False

    def tokens(self):
        pairs = (part.strip().partition("=") for header in self.headers.get_all("Cookie", []) for part in header.split(";"))
        return [value for name, _, value in pairs if name == cookie_name()]

    def ask_sign_in(self):
        self.reply(401, json.dumps({"error": "sign in", "login": True}))

    def refuse_host(self):
        self.reply(403, "refused: unknown host name (see ALLOWED_HOSTS)", "text/plain", [("Connection", "close")])

    def do_GET(self):
        mode = auth_mode()
        if mode == "password":
            if not host_allowed(self.headers.get("Host")):
                return self.refuse_host()
        elif not self.allowed():
            return
        url = urllib.parse.urlsplit(self.path)
        if mode == "password":
            if url.path in PUBLIC:
                name, kind = PUBLIC[url.path]
                with open(os.path.join(os.path.dirname(UI), name), "rb") as f:
                    return self.reply(200, f.read(), kind, [("Content-Security-Policy", LOGIN_CSP)] if url.path == "/login" else ())
            if not session_ok(self.tokens()):
                return self.reply(303, "", "text/plain", [("Location", "login")]) if url.path == "/" else self.ask_sign_in()
        if url.path == "/":
            with open(UI, "rb") as f:
                page = f.read()
            return self.reply(200, without_knas(page) if mode == "password" else page, "text/html", PAGE_HEADERS)
        if url.path == "/api/split":
            return self.reply(200, json.dumps({"items": split_plan("movies"), "undo": split_undo_info(), "left": split_left("movies")}))
        if url.path == "/api/log":
            n = int(dict(urllib.parse.parse_qsl(url.query)).get("lines", "200") or 200)
            return self.reply(200, read_log(max(10, min(n, 5000))), "text/plain")
        if url.path == "/api/seerr-requests":
            return self.reply(200, json.dumps(seerr_requests_view()))
        if url.path == "/api/clean-preview":  # read-only, so it is allowed in preview mode too
            return self.reply(200, json.dumps(clean_preview()))
        if url.path == "/api/audio":
            return self.reply(200, json.dumps(audio_view()))
        if url.path == "/api/languages":
            get = dict(urllib.parse.parse_qsl(url.query))
            offset = get.get("offset", "")
            return self.reply(200, json.dumps(languages_view(get.get("view", "fix"), get.get("q", ""),
                                                             int(offset) if re.fullmatch("[0-9]{1,9}", offset) else 0)))
        if url.path == "/api/remove":
            return self.reply(200, json.dumps(remove_view()))
        if url.path == "/api/downloads":
            return self.reply(200, json.dumps(downloads_view()))
        if url.path == "/api/jobs":
            return self.reply(200, json.dumps(list(JOBS.values())[-5:]))
        if url.path == "/api/all":
            return self.reply(200, json.dumps({**everything(), "auth": mode}))
        if url.path == "/api/art":
            get = dict(urllib.parse.parse_qsl(url.query))
            if get.get("lib") in LIBRARIES and get.get("title"):
                folder = get.get("folder", "")
                if "/" in folder or "\\" in folder or folder in (".", ".."):
                    folder = ""
                return self.reply(200, json.dumps(art(get["lib"], get["title"], get.get("year", ""), folder)))
        m = re.fullmatch(r"/ui/([a-z]+)\.(js|css)", url.path)  # the page files in app/ui/: lower-case names only, so no path ever leaves the folder
        page_file = m and os.path.join(os.path.dirname(UI), "ui", m.group(1) + "." + m.group(2))
        if page_file and os.path.isfile(page_file):
            with open(page_file, "rb") as f:
                return self.reply(200, f.read(), "text/css" if m.group(2) == "css" else "text/javascript")
        if url.path in ("/logo.svg", "/favicon.svg"):
            with open(os.path.join(os.path.dirname(UI), url.path[1:]), "rb") as f:
                return self.reply(200, f.read(), "image/svg+xml")
        m = re.match(r"^/poster/([0-9a-f]{24})\.jpg$", url.path)
        if m:
            try:
                with open(os.path.join(CONFIG, "posters", m.group(1) + ".jpg"), "rb") as f:
                    return self.reply(200, f.read(), "image/jpeg")
            except OSError:
                pass
        self.reply(404, "not found", "text/plain")

    def drain(self, length):
        """Throw away a refused body in small pieces (unread data resets the connection): never held in memory, at most 1 MB."""
        left = min(max(length, 0), MB)
        while left:
            chunk = self.rfile.read(min(left, 65536))
            if not chunk:
                break
            left -= len(chunk)
        if left or length > MB:  # what stays unread must never be taken for the next request
            self.close_connection = True

    def read_body(self, length):
        data = self.rfile.read(length)
        if len(data) < length:
            self.close_connection = True
        return data

    def password_post(self):
        """The checks for a POST in password mode. Returns the body of a signed-in request, or None when already answered.
        Nothing is read into memory before the sender is known."""
        length = int(self.headers.get("Content-Length", 0))  # parse_request has checked it
        signing = self.path in ("/api/login", "/api/logout")
        host, origin = self.headers.get("Host"), self.headers.get("Origin")
        if not host_allowed(host):
            self.drain(length)
            self.refuse_host()
        elif not signing and not session_ok(self.tokens()):
            self.drain(length)
            self.ask_sign_in()
        elif self.headers.get("X-Cleaner") != "1" or (origin is not None and origin.lower() not in ("http://" + host.lower(), "https://" + host.lower())):
            self.drain(length)
            self.reply(403, "refused", "text/plain", [("Connection", "close")])
        elif signing and length > LOGIN_BODY:
            self.drain(length)
            self.reply(413, json.dumps({"error": "too large"}))
        elif self.path == "/api/login":
            self.login(length)
        elif self.path == "/api/logout":
            self.drain(length)
            drop_sessions(self.tokens())
            log.info("logout from %s", self.client_address[0])
            self.reply(200, "{}", headers=[("Set-Cookie", session_cookie("", "; Max-Age=0"))])
        else:
            return self.read_body(length)

    def login(self, length):
        ip = self.client_address[0]
        raw = self.read_body(length)
        try:
            password = json.loads(raw)["password"]
            if not isinstance(password, str):
                raise ValueError
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.reply(400, json.dumps({"error": "bad request"}))
        wait, right = locked_for(ip), False
        if not wait:
            with VERIFY_LOCK:  # the answer is sent outside it: a client that reads slowly holds nobody up
                wait = locked_for(ip)  # the requests queued before this one may have locked it
                if not wait:
                    right = verify_password(password)
                    if right:
                        with AUTH_LOCK:
                            FAILS.pop(ip, None)
                    else:
                        log.warning("login failed from %s", ip)
                        note_failure(ip)
        if right:
            drop_sessions(self.tokens())
            token = new_session()
            log.info("login ok from %s", ip)
            return self.reply(200, "{}", headers=[("Set-Cookie", session_cookie(token))])
        if not wait:
            return self.reply(401, json.dumps({"error": "wrong password"}))
        log.warning("login locked: refused %s", ip)
        self.reply(429, json.dumps({"error": "too many tries"}), headers=[("Retry-After", str(int(wait) + (wait > int(wait))))])

    def do_POST(self):
        if auth_mode() == "password":
            raw = self.password_post()
            if raw is None:
                return
            user = "password"  # Remote-User is never believed without the gate
        else:
            length = int(self.headers.get("Content-Length", 0))  # read first, or a refusal resets the connection
            if self.client_address[0] in TRUSTED_GATE and self.headers.get("Remote-User"):
                raw = self.read_body(length)
            else:
                self.drain(length)  # a stranger's body is never held in memory
            if not self.allowed():
                return
            user = self.headers.get("Remote-User", "?")
        if self.headers.get("X-Cleaner") != "1":  # another website cannot send this header
            return self.reply(403, "refused", "text/plain")
        if self.path == "/api/clienterror":  # the page reports what went wrong on the user's screen (20 a minute at most)
            if time.time() - CLIENT_ERRORS[0] > 60:
                CLIENT_ERRORS[0], CLIENT_ERRORS[1] = time.time(), 0
            if CLIENT_ERRORS[1] < 20:
                CLIENT_ERRORS[1] += 1
                try:
                    log.error("page error: %s", json.dumps(json.loads(raw or b"{}"))[:600])
                except ValueError:
                    log.error("page error (unreadable)")
            return self.reply(200, "{}")
        if self.path not in ("/api/clienterror",):
            log.info("%s asked %s", user, printable(self.path))
        looks = ("/api/ignore", "/api/unignore", "/api/secrets", "/api/seerr-test", "/api/sonarr-test", "/api/radarr-test", "/api/audio-preview", "/api/audio-stop", "/api/qbit-test", "/api/downloads-check", "/api/remove-preview")
        if READ_ONLY and self.path not in looks:  # ignoring is a setting, not a file change
            return self.reply(200, json.dumps({"done": 0, "errors": ["preview mode: nothing was changed"]}))
        try:
            self.act(json.loads(raw or b"{}"))
        except Exception as e:  # always answer, so the page can show what went wrong
            log.exception("error handling %s", printable(self.path))
            self.reply(200, json.dumps({"done": 0, "errors": [str(e)]}))

    def act(self, body):
        if self.path == "/api/settings":
            write_json("settings.json", clean_settings(body))
            log.info("settings saved")
            return self.reply(200, json.dumps({"done": 1, "errors": []}))
        if self.path == "/api/qbit-test":
            return self.reply(200, json.dumps(test_qbit(body)))
        if self.path in ("/api/remove-preview", "/api/remove"):
            body = body if isinstance(body, dict) else {}
            return self.reply(200, json.dumps(remove_preview(body.get("ids")) if self.path.endswith("preview") else remove_delete(body.get("ids"), body.get("token"))))
        if self.path == "/api/downloads-check":
            start_dl_check()
            return self.reply(200, json.dumps({"done": 1, "errors": []}))
        if self.path == "/api/downloads-act":
            body = body if isinstance(body, dict) else {}
            return self.reply(200, json.dumps(dl_act(body.get("do"), body.get("ids"))))
        if self.path == "/api/ignore" and body.get("lib") == "downloads":
            return self.reply(200, json.dumps(dl_ignore(body.get("paths"), body.get("title") is True, body.get("rules"))))
        if self.path in ("/api/ignore", "/api/unignore"):
            return self.reply(200, json.dumps(ignore(body.get("lib", ""), body.get("paths", []), self.path == "/api/unignore")))
        if self.path == "/api/split":
            return self.reply(200, json.dumps(split_apply("movies", body.get("ids", []))))
        if self.path == "/api/secrets":
            return self.reply(200, json.dumps(save_secrets(body)))
        if self.path == "/api/seerr-test":
            return self.reply(200, json.dumps(test_seerr(body)))
        if self.path == "/api/plex-test":
            return self.reply(200, json.dumps(test_plex(body)))
        if self.path in ("/api/sonarr-test", "/api/radarr-test"):
            return self.reply(200, json.dumps(test_arr("Sonarr" if "sonarr" in self.path else "Radarr", body)))
        if self.path == "/api/audio-default":
            body = body if isinstance(body, dict) else {}
            return self.reply(200, json.dumps(start_default(body.get("ids"), body.get("to"))))
        if self.path == "/api/audio-stop":
            return self.reply(200, json.dumps(stop_audio()))
        if self.path in ("/api/audio-preview", "/api/audio-run"):
            return self.reply(200, json.dumps(start_audio("preview" if self.path.endswith("preview") else "run")))
        if self.path == "/api/seerr-retry":
            only = body.get("id")
            if "id" in body:
                if isinstance(only, str) and only.isdigit():
                    only = int(only)
                if not isinstance(only, int) or isinstance(only, bool):
                    return self.reply(200, json.dumps({"done": 0, "stillFailed": 0, "errors": ["That request is not in the failed list"]}))
            entry = retry_failed("run now", only)
            return self.reply(200, json.dumps({"done": entry["retried"], "stillFailed": entry["stillFailed"], "errors": [entry["note"]] if entry["note"] else []}))
        if self.path == "/api/plex-scan":
            return self.reply(200, json.dumps(plex_scan(None, settings()["plexTrash"])))
        if self.path == "/api/split-undo":
            return self.reply(200, json.dumps(split_undo()))
        if self.path == "/api/run":
            expect = body.get("expectDeletes") if isinstance(body, dict) else None
            entry = run_auto("run now", expect if isinstance(expect, int) and not isinstance(expect, bool) and expect >= 0 else None)
            return self.reply(200, json.dumps({"done": entry["moved"], "deleted": entry["deleted"], "errors": [entry["note"]] if entry["note"] else [], **({"stale": True} if entry.get("stale") else {})}))
        if self.path == "/api/quarantine" and body.get("lib") in LIBRARIES:
            with LOCK:
                result = quarantine(body["lib"], body.get("paths", []))
            if result["done"]:
                tell_plex(body["lib"])
            return self.reply(200, json.dumps(result))
        if self.path == "/api/join" and body.get("lib") in LIBRARIES:
            return self.reply(200, json.dumps(start_join(body["lib"], body.get("paths", []))))
        if self.path == "/api/restore":
            with LOCK:
                return self.reply(200, json.dumps(restore(body.get("paths", []))))
        if self.path == "/api/delete":
            paths = body.get("paths") if isinstance(body, dict) else None
            if not isinstance(paths, list):  # never "everything" by default: a bin can fill while the page is open
                return self.reply(200, json.dumps({"done": 0, "errors": ["reload the page and try again"]}))
            with LOCK:
                return self.reply(200, json.dumps(delete_junk(paths=paths)))
        self.reply(404, "not found", "text/plain")


if __name__ == "__main__":
    if sys.argv[1:] == ["--set-password"]:
        sys.exit(set_password())
    os.umask(0o002)
    setup_logging()
    threading.Thread(target=scheduler, daemon=True).start()
    threading.Thread(target=seerr_scheduler, daemon=True).start()
    threading.Thread(target=downloads_scheduler, daemon=True).start()
    load_auth()
    resume_audio()
    log.info("start: gate %s, port %s, data %s, read-only %s, plex %s, schedule %s", ",".join(TRUSTED_GATE) or "-", PORT, DATA, READ_ONLY, bool(secret("plexUrl") and secret("plexToken")), settings()["schedule"]["on"])
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
