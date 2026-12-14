<p align="center"><img src="docs/logo.svg" width="96" alt="Media Cleaner logo"></p>

# Media Cleaner

A small web app that finds the junk in your TV and movie folders, lets you choose what goes, and can clean the low-risk part on a schedule.

![The TV shows screen, with example data](docs/screenshot.png)

![The files of one show](docs/panel.png)

![Settings: what is low risk, and the schedule](docs/settings.png)

## Why it exists

I moved a media library from an old NAS to a new home server. Years of downloads had left it full of things no player needs: `.txt` and `.nfo` files, torrent leftovers, adverts, screenshots, sample clips, empty folders and a few episodes stored twice. They take little space but make the library messy.

The tools I looked at did something else: they find duplicates, or delete by what you have watched, or need a Plex token. I wanted to *see* what is junk, pick it, and never lose a file by mistake.

## What it does

- Poster grid of shows and films; click one to see its files grouped by type.
- Clean everything ticked, or only the files of one title.
- **Nothing is deleted when you clean.** Files move to a Junk folder and can be restored.
- Settings page: which file types count as junk, which cases are low risk, names never to touch.
- Optional schedule that cleans low-risk files, daily or weekly.

## Low risk and high risk

| Case | Default | On a schedule |
|---|---|---|
| Junk file types (txt, nfo, url, torrent, db, ico, exe, lnk ...) | ticked | yes |
| Images that are not posters, fanart or episode thumbnails | ticked | yes |
| Samples (`sample` in the name, under 300 MB) | ticked | yes |
| Empty folders | ticked | yes |
| Extras (videos under 50 MB) | **not ticked** | only if you turn it on |
| Other unknown files (mp3, docx ...) | **not ticked** | only if you turn it on |
| Duplicates | **not ticked** | **never** |

Subtitles and videos of 50 MB or more are never junk.

## Safety

- A scan changes nothing.
- Cleaning renames files into `_junk` on the same disk. Only **Delete for good** erases, after you type `DELETE`, or the optional "delete from Junk after N days" (off by default).
- A scheduled run stops if it would move more files than your limit (2000 by default).
- It only acts on files listed by a fresh scan, and no path can leave the library.
- `READ_ONLY=1` refuses every change. Good for a first look.

It is young software. Keep a backup or snapshots of anything you cannot replace.

## Install

```bash
git clone https://github.com/killiantelleria/media-cleaner
cd media-cleaner
cp .env.example .env        # set CLEANER_PASSWORD and DATA_DIR
mkdir -p config && sudo chown 99:100 config
docker compose up -d --build
```

Open `http://your-server:8787`. Any user name, your password.

The page uses plain HTTP with a password. Keep it on your home network or behind a VPN or HTTPS reverse proxy. Do not expose it to the internet.

### Unraid

Use `DATA_DIR=/mnt/user/data`, `CONFIG_DIR=/mnt/user/appdata/media-cleaner`, `PUID=99`, `PGID=100`. The defaults then expect `data/media/tv` and `data/media/movies`.

## Posters

| Source | Covers | Needs |
|---|---|---|
| `poster.jpg` or `folder.jpg` in the title's folder | both | nothing |
| [TVmaze](https://www.tvmaze.com) | TV shows | nothing |
| Your own [Seerr](https://github.com/seerr-team/seerr) | both | `SEERR_URL`, `SEERR_API_KEY` |
| [TMDB](https://www.themoviedb.org) | both | your own free `TMDB_API_KEY` |

Only the title and year are sent. Images are cached. TVmaze data is licensed CC BY-SA. This product uses the TMDB API but is not endorsed or certified by TMDB.

## Development

One Python file and one HTML page, standard library only.

```bash
python tests/test_app.py
```

## Licence

[MIT](LICENSE)
