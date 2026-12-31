# Downloads

The **Downloads** page shows what is stuck in qBittorrent, Sonarr and Radarr, and lets you deal with it. Fixing things on its own is a separate switch, **off** until you turn it on.

## Setting up

In **Settings > Connections**:

- **qBittorrent**: the address of its Web UI, user name and password. Or set `QBIT_URL`, `QBIT_USER` and `QBIT_PASSWORD`. The password is stored on the server and never sent back to the page. **Test qBittorrent** checks what is typed.
- **Sonarr and Radarr**: address and API key. Without them a download cannot be matched to a show or film, so it is only listed.

qBittorrent 4 and 5 are handled. In Sonarr and Radarr, leave **Redownload Failed** on (their default), or "search again" only removes and blocks.

## What it shows

**Needs attention** lists the downloads with a problem, **All** lists every download. Each row says the problem and what automation would do ("would remove, search again", "you decide" and why, or "keeps trying"). The list is read again every few minutes (**Check every**, 10 by default) and with **Check now**.

| Problem | How it is told | May be fixed on its own |
|---|---|---|
| Stalled | qBittorrent says stalled and not finished (listed after 1 hour) | yes |
| Stuck getting metadata | a magnet link still without its file list (listed after 1 hour) | yes |
| Download failed | Sonarr or Radarr mark it failed | yes, if not finished |
| qBittorrent error | disk full, missing folder and the like | never |
| Slow | average speed below the limit between two checks | only if you turn the rule on, after 24 hours of it |
| Done seeding | stopped by qBittorrent's own ratio or seeding-time limit | only if you turn the rule on, and all of it was imported |
| Waiting to import | Sonarr or Radarr will not import it on their own | **never** |
| Files are missing | qBittorrent cannot find the files | never |
| Unwanted file | a program or script inside (`.exe`, `.scr`, `.bat`, `.js` and the like) | never |
| Not in Sonarr or Radarr | neither knows it | never |

Paused, queued, checking, moving and forced downloads are never called stalled or slow.

## The buttons

Tick rows, then:

- **Import**: asks Sonarr or Radarr to import, through their manual import. Only when every video file has one certain match (the same title and episodes as in the queue, a known quality, no rejection). Samples and rejected files are left out. Otherwise it says so: import it in Sonarr or Radarr by hand.
- **Remove and search again**: Sonarr or Radarr remove it from qBittorrent **with its downloaded data**, block that release and search for another.
- **Remove, keep files**: removes it from qBittorrent only. No file is deleted.
- **Keep**: see below.
- **Resume**: starts it again in qBittorrent.

Every button except Keep asks first, with the number of downloads and what is deleted. Before acting, everything is read again.

## Keeping a download (exceptions)

**Keep** works like Keep on a library file: it acts at once, offers Undo, and **Stop ignoring** takes it back.

- **Keep** leaves that download alone. It is never struck, removed or blocked by the automation, and shows as "keeping, stalled 6 days".
- **Keep title** covers every download of that show or film, also future ones.
- While automation is on, a kept stalled download (or one stuck getting metadata) is also **reannounced** to its trackers at each check, and once when you press Keep. Private torrents are never reannounced.
- **Settings > Downloads** lists what is kept. There you can untick rules, for example to keep a title only from the "stalled" rule.
- The qBittorrent tag **`keep`** also works. Such a download is left alone and the page cannot remove it; take the tag off in qBittorrent.

A kept download cannot be removed with the buttons either: press Stop ignoring first. The list is stored in `ignored.json` in the settings folder. If that file cannot be read, nothing is judged.

## Fixing on its own

**Settings > Downloads > Fix download problems automatically** (off). Each rule has its own switch and limits:

| Rule | On by default | Limits |
|---|---|---|
| Stalled, metadata, failed | yes | 3 checks in a row **and** 24 hours watched without any progress |
| Slow | no | below 100 KB/s for 3 checks in a row and at least 24 hours |
| Done seeding | no | qBittorrent's own limit |

Then:

- Stalled, metadata, failed and slow downloads are removed with their data, the release is blocked and a new search starts.
- A done seeding download is removed with its downloaded files, only when the history of Sonarr or Radarr shows every grabbed item imported. The library copy stays.
- **At most 5 removals per check.**
- Private torrents are not removed unless you switch that on. When qBittorrent does not say whether a torrent is private, it counts as private (except a magnet that has not fetched its file list yet).
- A download whose files another torrent also uses (the same folder, or one inside the other) is not removed.
- Any progress starts the count again. Switching automation off forgets the count of checks.
- The 24 hours count only what the cleaner watched itself: they start again after a check that could not judge, after a gap between checks (the app was down), and when a download is paused or resumed. So nothing is removed in the first day.
- **If anything is unwell, nothing is judged**: qBittorrent, Sonarr or Radarr not answering or answering in part, qBittorrent with no connection (VPN or internet down), its list of a download's files not answered, or Sonarr/Radarr unable to reach their download client. The counts start again from zero.
- While `ignored.json` cannot be read, nothing is kept or unkept, the scheduled clean of the libraries does not run either, and nothing is removed on its own.
- With automation off, the scheduled check changes nothing in qBittorrent, Sonarr or Radarr. `READ_ONLY=1` also refuses the buttons (Keep still works: it is a setting).

"Check now" only looks: it never removes anything and never counts towards the 3 checks.

## For scripts

`GET /api/downloads` needs the same sign-in as the page. `summary` is kept up to date by the scheduled check, with automation on or off:

```json
{"summary": {"ok": true, "checked": "2026-12-27T21:00:00+01:00", "stalled": 1, "stalledTitles": ["Example Show"], "waitingImport": 0, "queued": 3}}
```

- `stalled` and `stalledTitles`: stalled for an hour or more, kept ones not counted.
- `waitingImport`: downloaded and not imported yet. `queued`: waiting in qBittorrent's queue.
- `ok` is `false` and the counts are `null` when the last check could not judge (see `error`), and before the first check. `checked` is when the last check ran.

The other fields of the answer are the page's own and may change.

## Ideas taken from elsewhere

The behaviour (strikes, the rules, the guards) follows what [Cleanuparr](https://github.com/Cleanuparr/Cleanuparr) and [Decluttarr](https://github.com/ManiMatter/decluttarr) document. No code of theirs is used.
