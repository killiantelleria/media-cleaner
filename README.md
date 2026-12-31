<p align="center"><img src="docs/logo.svg" width="96" alt="Media Cleaner logo"></p>

Media Cleaner is a self-hosted web app that finds leftover files in the TV and movie folders used by Plex, Jellyfin, Sonarr and Radarr, moves the ones you pick to a Junk folder, and can optionally connect to Plex and Seerr.

# Media Cleaner

**See the junk inside your movie and TV folders, choose what goes, and get it back if you are wrong.**

![The TV shows screen, with invented titles](docs/screenshot.png)

![The files of one show, each with a reason](docs/panel.png)

![Settings: what is low risk](docs/settings.png)

## Does it work with Plex, Jellyfin, Sonarr, Radarr and Seerr?

It reads your folders directly, so none of these apps is required.

| App | What Media Cleaner does with it | Needed? |
|---|---|---|
| Plex | Asks Plex to rescan after changes and, by default, empties Plex's trash afterwards | Optional (address and token) |
| Seerr | Posters, and once a day or on demand sends failed requests again | Optional (address and API key) |
| Jellyfin | Folders only: there is no Jellyfin connection, so Jellyfin picks up changes on its own library scan | No connection |
| Sonarr, Radarr | Cleaning uses the folders only. Shows their [recycle bins](#radarr-and-sonarr-recycle-bin) on the Junk page. The duplicate ranking borrows their quality terms, and Organise gives loose films their own folder. For [Audio language](#default-audio-language) it reads each title's original language from them. For [Downloads](#stuck-downloads) it reads their queue, and imports or removes what you ask | Optional (address and API key) |
| qBittorrent | Shows stuck downloads, and removes or resumes what you ask | Optional (address, user and password) |

**Check this before you clean, especially with Jellyfin.** `.nfo` files count as junk by default. If Jellyfin, Sonarr or Radarr writes metadata you want to keep in `.nfo` files, remove `.nfo` from the junk types in Settings first. Images also count as junk unless their name is a common poster or fanart name or matches the video's name, so some artwork (for example `landscape` or `clearlogo`, or Jellyfin trickplay images saved next to the media) is listed too. Add such names to "Never touch names containing".

## How do I find and delete junk files in my media library?

- Poster grid of shows and films; open one to see each file with the reason it is listed.
- Nothing is ticked for you. "Select all safe" picks the low-risk files; Filters selects by kind.
- **Cleaning deletes nothing.** Files move to a Junk folder, with an Undo, and can be restored.
- Finds duplicate episodes and films, and lets you choose which copy stays.
- Organise: gives each loose film its own folder. It can also join a film split into parts (ffmpeg is in the image).
- Settings: which file types count as junk, which cases are low risk, names never to touch.
- Optional schedule that cleans low-risk files, daily or weekly.
- Optional: sets the default audio track. By default Spanish originals play in Spanish and everything else in English; both are settings. The Languages page shows what needs fixing and lets you choose per file.
- Optional: shows downloads that are stalled, failed or waiting to import, and can fix them.

## Why does this exist?

I moved a media library from an old NAS to a new home server. Years of downloads had left it full of things no player needs: `.txt` and `.nfo` files, torrent leftovers, adverts, screenshots, sample clips, empty folders and a few episodes stored twice. They take little space but make the library messy.

The tools I looked at did something else: they find duplicates, or delete by what you have watched, or need a media server connection. I wanted to *see* what is junk, pick it, and never lose a file by mistake.

## What counts as junk?

| Case | Picked by "Select all safe" | On a schedule |
|---|---|---|
| Junk file types (txt, nfo, url, torrent, db, ico, exe, lnk ...) | yes | yes |
| Images that are not posters, fanart or episode thumbnails | yes | yes |
| Samples (`sample` in the name, under 300 MB) | yes | yes |
| Empty folders | yes | yes |
| Extras (videos under 50 MB) | **no** | only if you turn it on |
| Other unknown files (mp3, docx ...) | **no** | only if you turn it on |
| Duplicates | **no** | **never** |

Subtitles and videos of 50 MB or more are never junk.

## Can I get a file back?

- A scan changes nothing.
- Cleaning renames files into `_junk` on the same disk. Only **Delete for good** erases, after you type `DELETE`, or the optional "delete from Junk after N days" (off by default; checked once a day, also when the schedule is off).
- A scheduled run stops if it would move more files than your limit (2000 by default).
- It only acts on files listed by a fresh scan, and no path can leave the library.
- `READ_ONLY=1` refuses every change. Good for a first look.

It is young software. Keep a backup or snapshots of anything you cannot replace.

## Radarr and Sonarr recycle bin

Radarr and Sonarr can keep what they delete or replace (an upgrade, for example) instead of erasing it. The Junk page then lists those files, with Restore and Delete for good. In each app: **Settings > Media Management** (show advanced) **> File Management**:

| Setting | Radarr | Sonarr |
|---|---|---|
| Recycling Bin | `<data>/_recycle/radarr` | `<data>/_recycle/sonarr` |
| Recycling Bin Cleanup | `7` (days) | `7` (days) |

`<data>` is the folder that is `/data` in the cleaner, written as **that app** sees it. The bin must be that same folder on disk, the cleaner's user must be able to write there, and it should be on the same disk as your libraries.

- Restore puts a file back in `TV_DIR` or `MOVIES_DIR`, in the same film or series folder. This assumes your film and series folders sit directly in those folders. Radarr and Sonarr notice it on their next library scan.
- If the app binned two files of the same name, the later one is renamed (`Film_2.mkv`) and is restored under that name.
- The apps erase old files themselves; the cleaner's "delete from Junk after N days" never touches their bins.
- Files deleted from inside Plex do not go to a bin.

## Default audio language

The cleaner can make the right audio track the one that plays. **Settings > Audio language** holds the switch and two choices: the **Preferred language** (English unless you change it) and **Keep original audio for** (Spanish unless you change it). A title made in a language on that list plays in it; everything else plays in the preferred one. A change applies from the next scan. Connect Sonarr, Radarr or both first (Settings > Connections): they say which language each title was made in (Sonarr 4 or newer).

- Only the "default" flag changes. No track is removed or re-encoded, and a file with no track in the wanted language is left as it is. A commentary or audio description track is not chosen while there is another one.
- MKV files are edited in place (`mkvpropedit`). MP4 and M4V files are copied without re-encoding (`ffmpeg`), checked (same tracks and codec tags, same length, right default, Dolby Vision kept) and only then put in place. Other formats are skipped.
- A copy is made only when the disk has the file's size plus 50 GB free. It keeps the file's owner; where that is not allowed, it is used only if everyone can read it.
- A file shared with a download (hard link) is copied first: the download keeps the old bytes and goes on seeding, and the library copy now takes its own space.
- On the **Languages** page (left menu), **Preview** lists what would change and touches nothing, and **Run now** does it. The switch in Settings (off by default) adds it to the scheduled clean, so turn the schedule on too.
- **Stop** ends a run after the file in hand. Switching the setting off also stops a scheduled run.
- The first pass reads the whole library and can take hours. After that only new or changed files are read. A restart does not lose what is done: a scheduled run goes on, one started with Run now waits for you. A file changed in the last 10 minutes waits for the next run.
- With Plex connected, shows that keep their original audio also get their audio language preference set to that language (once each; `es-ES` for Spanish), because Plex applies your account's language over the file's default. Taking a language off the list does not undo this in Plex.
- Sonarr and Radarr must either see the libraries under the same paths as the cleaner, or keep each film and series folder directly in `TV_DIR` and `MOVIES_DIR`.
- `READ_ONLY=1` allows Preview only.

**The Languages page** also shows the progress and **Stop**, what was changed or failed, and lists what a Preview or a run has read, without opening any file:

- **Needs fixing** is what a run would change. **All with 2+ languages** also shows the files that are already right, and those without the wanted language ("no English track"), even with one track. `*` marks the track that plays by default.
- Tick files and press **Make default**: Suggested, the preferred language or one of the kept ones. Only a language the file has can be chosen. The choice is remembered for that file and the automatic run keeps it; Suggested forgets it. If the file is later replaced by one without that language, the suggested one applies again.
- It is the same job as Run now, with the same checks, one at a time, with progress and Stop.
- The list is empty until the first Preview or Run now, also after an upgrade from 1.5.0: that pass reads each file once more.
- A choice does not change Plex's own audio language preference. A Spanish-original show that you set to English may still play Spanish in Plex until you change it there.
- The page offers the languages of your settings only; a choice made earlier for another language is kept until you pick Suggested.

## Stuck downloads

With qBittorrent connected, the **Downloads** page lists what is stalled, stuck getting metadata, failed, waiting to import or done seeding, and says what automation would do about each. From there you can import, remove and search again, remove keeping the files, keep, or resume.

Fixing things on its own is **off** until you switch it on in Settings > Downloads. It waits for 3 checks in a row and 24 hours watched without progress, removes at most 5 per check, leaves private torrents and everything you keep, never removes a download waiting to be imported, and judges nothing while qBittorrent, Sonarr, Radarr or the connection is unwell. See [docs/downloads.md](docs/downloads.md).

## Which duplicate copy should I keep?

When the same film or episode exists twice, the page marks one copy as "suggested to keep". The rules are in **Settings**, and the defaults come from how Sonarr and Radarr describe quality (resolution, source, codec):

1. **Resolution:** the ones you tick as "good enough" (default 720p and 1080p) rank equally and beat everything else. Then higher resolution. With nothing ticked, the highest wins.
2. **Efficient codec:** HEVC / x265 / H.265 or AV1 first (smaller files at the same quality), or ignored.
3. **Source:** BluRay or remux, then WEB-DL (a plain "WEB" tag too), then WEBRip, then HDTV, DVD and TV captures, then camera, telesync and screeners. Names that say nothing count as WEBRip.
4. **PROPER / REPACK / RERIP** over the original release.
5. **File size:** the smaller one (default) or the larger one.

Names can lie, and some say nothing: look before you press Clean. Nothing moves until you say so.

## How do I delete a show I did not like from everything at once?

With Sonarr or Radarr connected, the **Remove** page lists your shows and films, newest first, with what you have watched. Tick some and press **Delete everywhere**: it shows what it found in Sonarr or Radarr, qBittorrent, the download folder, Seerr and Plex, says what cannot be undone, and asks you to type DELETE. See [docs/remove.md](docs/remove.md).

## How do I install it with Docker Compose?

The cleaner can delete files, so it answers nobody until there is a sign-in. Pick one:

- **[Built-in password](#built-in-password)**: the shortest way, for a home network.
- **[Sign-in gate](#sign-in-gate)**: a reverse proxy in front checks who you are.

### Built-in password

```bash
git clone https://github.com/killiantelleria/media-cleaner
cd media-cleaner
cp .env.example .env                              # set DATA_DIR (and PUID, PGID, TZ)
mkdir -p config && sudo chown 99:100 config       # use your PUID:PGID
docker compose -f docker-compose.yml -f docker-compose.password.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.password.yml exec media-cleaner python /app/app.py --set-password
docker compose -f docker-compose.yml -f docker-compose.password.yml restart media-cleaner
```

Then open `http://SERVER_IP:8787`. Without Docker: run `python app/app.py --set-password` once, then `python app/app.py`, with `DATA_DIR` and `CONFIG_DIR` set both times.

- **Password:** 12 characters or more. Only a salted scrypt hash is stored, in `password.json` in the settings folder. To change it, set it again and restart. To turn the login off, delete the file and restart: every request is then refused.
- **Names:** the page opens by IP address or `localhost`. To use a name (`nas.local`, a domain), list it in `ALLOWED_HOSTS` in `.env` and run the `up -d` command again.
- **HTTPS:** over plain http the password travels unencrypted. To reach it from anywhere else, put an HTTPS reverse proxy in front, add its public name to `ALLOWED_HOSTS` and set `COOKIE_SECURE=1` (sign-in then works over HTTPS only). The proxy must pass the original `Host` header on (nginx: `proxy_set_header Host $http_host;`), and only it should be able to reach the published port.
- **Sessions** end after 30 idle minutes or 12 hours, and on every restart.
- **Wrong passwords:** after 5 an address waits 1, 2, 4, 8, then 15 minutes; its count starts again after a quiet hour. 20 wrong tries from anywhere within 10 minutes lock sign-in for everyone for 10 minutes. Behind a proxy (and with some Docker network setups) all users share one address, so one person's wrong tries lock the others out too. `X-Forwarded-For` is not trusted.

### Sign-in gate

With a gate the built-in password is ignored. The page then also loads four small files (`/_knas/...`) that the gate has to serve; without them it stays blank. The example in [docs/example-gate](docs/example-gate) does both with Caddy: a password over HTTPS, and only the gate publishes a port.

```bash
git clone https://github.com/killiantelleria/media-cleaner
cd media-cleaner
cp .env.example .env
docker run --rm -it caddy:2-alpine caddy hash-password   # type a long password, copy the result
```

Edit `.env`: set `DATA_DIR`, keep `TRUSTED_GATE=172.30.77.10`, and fill in these three lines. Keep the single quotes around the hash, because it contains `$` signs.

```ini
GATE_HOST=192.168.1.10          # the name or address you will type in the browser
GATE_USER=me
GATE_HASH='paste the hash here'
```

Then start it, and open `https://GATE_HOST:8787`:

```bash
mkdir -p config && sudo chown 99:100 config     # use your PUID:PGID
docker compose -f docker-compose.yml -f docs/example-gate/compose.gate.yml up -d --build
```

The browser warns about the certificate the first time, because Caddy signs it itself. Your media files must be writable by `PUID:PGID`. For a first look, set `READ_ONLY=1`.

### Using your own gate

Any reverse proxy with authentication works if it follows these rules:

- It checks the user, then **sets** the `Remote-User` header itself (overwriting whatever the browser sent).
- Its address is listed in `TRUSTED_GATE` (comma separated). The cleaner answers 401 to every other caller.
- Publish no port for the cleaner itself. Only the gate may reach it, or someone on the network could send a fake `Remote-User`.
- Changes need the header `X-Cleaner: 1`, which the page sends. It should also check the request's origin and a CSRF token.
- It serves `/_knas/knas.js`, `theme.js`, `tokens.css` and `kbar.css`; copy them from [docs/example-gate/knas](docs/example-gate/knas).
- **Do not expose it to the internet.** Never set up a gate that adds `Remote-User` without checking a password.

The example gate has no login rate limit and no sign-out button. It is meant for a home network.

### Unraid

Use `DATA_DIR=/mnt/user/data`, `CONFIG_DIR=/mnt/user/appdata/media-cleaner`, `PUID=99`, `PGID=100`. The defaults then expect `data/media/tv` and `data/media/movies`.

## How is it different from Maintainerr, Decluttarr, Cleanuparr and cleanarr?

Maintainerr solves another problem. Decluttarr and Cleanuparr do much more with download queues than the Downloads page does; if you run one of them, leave "Fix download problems automatically" off so that only one of them removes. Taken from each project's README in December 2026:

| Project | What it cleans |
|---|---|
| [Maintainerr](https://github.com/Maintainerr/Maintainerr) | Whole titles, by rules such as unwatched or unrequested; works with Plex, Jellyfin or Emby |
| [Decluttarr](https://github.com/ManiMatter/decluttarr) | Download queues of the *arr apps: stalled, failed, slow and orphaned downloads |
| [Cleanuparr](https://github.com/Cleanuparr/Cleanuparr) | Download queues and clients: blocked or stalled downloads, seeding cleanup, orphaned files |
| Media Cleaner | Leftover files inside the movie and TV folders, picked by you; stuck downloads in qBittorrent, Sonarr and Radarr |

[selexin/cleanarr](https://github.com/selexin/cleanarr) is not compared: its page was not available when this was written.

## Where do the posters come from?

| Source | Covers | Needs |
|---|---|---|
| `poster.jpg` or `folder.jpg` in the title's folder | both | nothing |
| [TVmaze](https://www.tvmaze.com) | TV shows | nothing |
| Your own [Seerr](https://github.com/seerr-team/seerr) | both | Settings > Connections, or `SEERR_URL` and `SEERR_API_KEY` |
| [TMDB](https://www.themoviedb.org) | both | your own free `TMDB_API_KEY` |

Only the title and year are sent. Images are cached. TVmaze data is licensed CC BY-SA. This product uses the TMDB API but is not endorsed or certified by TMDB.

## Development

The server is one Python file using only the standard library; the page is plain HTML, CSS and JavaScript with no build step.

```bash
python tests/test_app.py
python tests/test_audio.py   # default audio track; ffmpeg and mkvpropedit are faked
python tests/test_downloads.py   # downloads; qBittorrent, Sonarr and Radarr are faked
python tests/test_ui.py   # page tests; needs Playwright with Chromium, skips itself without it
```

## Versions

The version number is in `app/VERSION`. The deploy step writes `app/BUILD` (not committed), so Settings > About shows what is running. Releases are tagged `vX.Y.Z`. See [CHANGELOG.md](CHANGELOG.md).

The page code lives in `app/ui/`; scripts and styles load in the order given in `app/ui.html`.

## Licence

[MIT](LICENSE)
