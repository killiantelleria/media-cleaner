# Changelog

All notable changes to this project are listed here, in the style of [Keep a Changelog](https://keepachangelog.com).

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
