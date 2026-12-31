# Changelog

All notable changes to this project are listed here, in the style of [Keep a Changelog](https://keepachangelog.com).

## [1.8.0] - 2026-12-31

### Added
- A Remove page: a show or film you did not like is deleted from Sonarr or Radarr, qBittorrent, the download copies, Seerr and Plex at once, after showing what it found and what cannot be undone. Keep marks titles it never offers. See [docs/remove.md](docs/remove.md).
- `GET /api/remove`, `POST /api/remove-preview` and `POST /api/remove`.

## [1.7.0] - 2026-12-27

### Added
- A Downloads page in the main menu: what is stalled, stuck, failed, waiting to import or done seeding in qBittorrent, Sonarr and Radarr, with what automation would do about each. Buttons: Import, Remove and search again, Remove keeping the files, Keep, Resume. See [docs/downloads.md](docs/downloads.md).
- Keep for downloads, per download or per show or film (future downloads too), rule by rule if wanted. The qBittorrent tag `keep` works as well.
- Settings > Downloads: "Fix download problems automatically" (**off**), how often to check, and a switch and limits per rule.
- A qBittorrent connection in Settings > Connections, or `QBIT_URL`, `QBIT_USER` and `QBIT_PASSWORD`.
- `GET /api/downloads` with a short summary (stalled, queued, waiting to import) for scripts.

### Changed
- A list of kept items (`ignored.json`) that cannot be read is no longer treated as empty: Keep refuses to write over it and the scheduled clean does not run.

### Upgrading
Nothing changes until you connect qBittorrent. Once connected, it is read every 10 minutes; nothing is removed unless you press a button or switch automatic fixing on.

## [1.6.0] - 2026-12-27

### Added
- A Languages page in the main menu: each file's sound tracks and default, with "Needs fixing" and "All with 2+ languages" views, search and pages of 100. Tick files and "Make default" (Suggested or a language from the settings). A chosen language is remembered per file and the automatic run keeps it. It runs as the same audio job as Run now, with progress and Stop.
- Settings > Audio language: "Preferred language" (English by default) and "Keep original audio for" (Spanish by default). The defaults behave as 1.5.0 did; a change applies from the next scan, also to files already seen.

### Changed
- Preview, Run now, Stop, the status and the lists of changed and failed files moved from Settings > Audio language to the Languages page.
- With Plex connected, shows of every kept language get that language as their Plex audio preference, not only Spanish ones.
- Preview and Run now remember the tracks they read (`audio-tracks.json` in the settings folder), for the Languages page. Preview still changes no file.

### Upgrading
The Languages page is empty until the next Preview or Run now, which reads each file once more.

## [1.5.0] - 2026-12-27

### Added
- Settings > Audio language: makes the right audio track the default, Spanish for titles made in Spanish and English for everything else. MKV, MP4 and M4V. No track is removed or re-encoded, a file without the wanted language is left alone, and a file shared with a download (hard link) is copied first so the download stays as it was. A copy needs the file's size plus 50 GB free, and a Dolby Vision file is never written without its Dolby Vision information. Preview lists what would change, Run now does it, Stop ends it after the file in hand, and the switch (off by default) adds it to the scheduled clean. Only new or changed files are read after the first pass. See [docs/audio-language.md](docs/audio-language.md).
- Spanish-original shows in Plex get their audio language preference set to Spanish, once each.
- Sonarr and Radarr connections (address and API key) in Settings > Connections, or `SONARR_URL`, `SONARR_API_KEY`, `RADARR_URL` and `RADARR_API_KEY`. They are only read.

### Upgrading
Rebuild the image: it now includes mkvtoolnix. Nothing changes until you connect Sonarr or Radarr and press Run now or switch it on.

## [1.4.0] - 2026-12-26

### Added
- The Junk page also lists the recycle bins of Radarr and Sonarr (`_recycle/radarr` and `_recycle/sonarr` in the data folder): name, which app deleted the file, size and date. Restore puts a file back in its library and never overwrites one. See [docs/recycle-bin.md](docs/recycle-bin.md).
- "Delete for good" for the chosen files only, from the bar or from the side panel, next to "Delete all junk".

### Changed
- "Delete from Junk after N days" now runs once a day, also when the scheduled clean is off (before, it ran only during a clean). It is still off by default. **If you had set it with the schedule off, old files in Junk are now deleted when the new version starts.** It covers only the files the cleaner moved; Radarr and Sonarr empty their own bins.
- "Delete all junk" includes the two recycle bins and erases exactly the files the page listed, so one that arrives in a bin while the page is open is kept. A page left open from an older version is asked to reload. A file that cannot be deleted is now reported.

## [1.3.0] - 2026-12-21

### Added
- Optional built-in password login, for installs without a sign-in gate. Set it with `python app.py --set-password` (12 to 1024 characters; only a salted scrypt hash is stored, in the settings folder) and restart. It is used only when `TRUSTED_GATE` is empty.
- A new logo, in the left menu, on the sign-in page and as the tab icon.
- A sign-in page and a Sign out button in Settings. Sessions end after 30 idle minutes or 12 hours, and a restart ends them all.
- Repeated wrong passwords are slowed down and then locked for a while.
- Two optional settings: `ALLOWED_HOSTS` (names the page may be opened as) and `COOKIE_SECURE=1` (HTTPS only).
- `docker-compose.password.yml`, to run with the password login and a published port.

### Security
- Changing the Seerr or Plex address now forgets the saved key or token unless you type it again, so it is never sent to the new address. `SEERR_API_KEY` and `PLEX_TOKEN` are sent only to the address in `SEERR_URL` and `PLEX_URL`; if you set only the key in the environment, set the address there too or type the key in Settings.
- A request whose length is doubtful (a body on GET, chunked, two or odd `Content-Length`) is refused and the connection closed, so nothing can be slipped in behind it through a proxy.
- The main page can no longer be shown inside a frame.
- Stalled connections are dropped after 30 seconds, and control characters are written out in the log.
- "Test Seerr" and "Test Plex" send a saved key only to the saved address. To test a new address, type the key as well.

### Changed
- The start log now says which sign-in is in use: `auth: gate`, `auth: password` or `auth: none (every request refused)`. With a gate, nothing else changes.

### Fixed
- Narrowing the window to phone width while the Collapse menu button has focus now always moves focus to the menu button.

## [1.2.1] - 2026-12-21

### Changed
- The Collapse menu button moved to the top of the left menu as a small icon, so it no longer looks like a page.

## [1.2.0] - 2026-12-20

### Added
- A poster-card library for TV shows, Movies and Junk, with a one-tick "Select all safe" and a "Select by what is wrong" Filters popover (kinds with live counts; risky kinds are never selected for you).
- Sorting: Safe junk first, Largest first, Name A-Z.
- Shift-click ranges and keyboard selection (arrows, Space, Shift+Arrow, Ctrl+A, Esc).
- A detail drawer with one-line reasons for each file, a "Keep this copy" choice for duplicate pairs (it starts at "Keep both (decide later)"), TV seasons, and previous/next arrows.
- A persistent Undo banner after Move to Junk and Keep.
- Junk as a poster grid with days-left badges that count down live, and an urgent band for titles that will be deleted soon.
- The left menu can collapse to a slim rail, and on phones it becomes a slide-out menu with a menu button.
- A search bar at the top.
- Organise restyled, with collections, per-film ticks and a clear Last move / Undo card.
- "Clean now" (Settings > Cleaning) now shows what will happen before it runs: how many files move to Junk, and how many files already in Junk are past the "delete after N days" limit and will be deleted for good (you must type DELETE if any). If more files became due while the dialog was open, the run stops and asks you to open it again. The result message says how many moved and how many were deleted.
- Hidden picks: if you tick files and then search or filter so some ticked files are out of sight, the bar and the Move, Keep and Restore dialogs say how many are hidden.
- Back, Forward and reload now keep you on the page you were on (each page has its own address, like #movies). Changing page closes any open confirmation dialog.

### Changed
- Organise now starts with nothing ticked. Before, it ticked every movable film for you.
- Organise failures and partly finished moves now say so clearly, and the page is locked while a move runs.
- The Junk "Delete for good" button is now "Delete all junk (N files)...", and its dialog says it deletes everything in Junk, not only the ticked titles.
- Days-left in Junk never promises more time than the auto-purge allows (the server now also sends the exact moved-to-Junk time).
- Long-lasting notices can be dismissed.
- Requests and Settings are restyled into cards (same settings, same buttons).
- Settings password boxes ask the browser not to autofill, and are cleared as soon as a save succeeds.
- The front-end code is split into app/ui/ files (no change in behaviour).
- The test server queue was enlarged, so many test runs at once no longer fail at random.
- Not included: TV shows in Organise (planned).
- Confirmation dialogs trap keyboard focus, give it back when closed, and start on Cancel.
- The Shift+Arrow range now behaves like shift-click.
- The drawer header shows both years when one card holds two films with the same title.
- Organise says plainly when a film is still left in a shared folder or cannot be moved.
- Posters that fail to load fall back to the plain tile.
- Selected cards no longer cut the size text.
- The footer credit line is easier to read.
- Wording fixes: "Move to Junk" and "Keep"; "1 file" instead of "1 files"; a clear sentence for the suggested copy to keep.

### Known limits
- Editing ticks in the drawer in the middle of a Shift+Arrow run can bring back a tick you removed.
- Typing your own address hash can confuse the Back button.
- The Requests badge colour was not re-measured on the real server theme.
- Checked on a test library and test server, not on real posters or a touch phone.

### Upgrading
Nothing to do. The connections file and your settings carry over. The Junk list has one new optional field (the exact time).

## [1.1.1] - 2026-12-20

### Changed
- The Update Plex header button now shows only on TV shows, Movies, Junk and Organise (not on Requests or Settings).

## [1.1.0] - 2026-12-19

### Added
- Connections to Seerr and Plex are now entered in Settings. They are stored in a private file; the keys are never shown or logged. Each connection has Test and Forget buttons and "Where do I find these?" steps.
- A daily job sends failed Seerr requests again (default 08:00), plus a Retry now button.
- A Requests page showing failed requests, with Retry one, Retry all, history, the next run time and a count badge.
- Update Plex is now a button in the header.
- Settings is split into tabs (Cleaning, Duplicates, Connections, Seerr retry, Logs, About), with one always-visible Save bar and a prompt when you leave without saving.
- An About tab showing the version, the build and the deploy time.
- Plain-English Seerr error messages.
- A better phone menu and 44 px tick targets.

### Changed
- Nothing was removed.

### Upgrading
The connections file lives in the config folder and survives rebuilds, so you only enter your connections once.

## [1.0.0] - 2026-12-18

State of commit 1573946 on main.

### Added
- Sign-in through the kNAS login gate.
- The page is split into `ui.html`, `ui.css` and `ui.js`.
- The earlier junk, duplicate and organise features, as described in the README.
