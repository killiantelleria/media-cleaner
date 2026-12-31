# The Remove page

For something you downloaded and did not like: delete it from everywhere at once.

The list is every show and film Sonarr and Radarr have, newest first. It needs at least one of them connected.
"Watched" is what Plex says for the account whose token you connected; other Plex users are not counted.

## What "Delete everywhere" does

Tick up to 20 titles and press it. You first see what was found for each, and must type DELETE.

| Where | What happens | Can it be undone? |
|---|---|---|
| Sonarr or Radarr, and the library files | Removed by the app itself | Yes, if that app has a recycle bin, for as long as it keeps it |
| qBittorrent | The title's torrents and their files are deleted | No |
| Download copies | Files the app imported from, still left in the data folder | No |
| Seerr | The title's entry and request are removed | No (you can request it again) |
| Plex | Asked to rescan, so the entry goes with its watched marks (it stays as unavailable if emptying the trash is off) | No |

Watch history in Trakt is not touched.

## What it leaves alone

- A torrent that also holds another title, or shares a file with a torrent that stays (cross-seeds).
- Anything outside the download folder (`DOWNLOADS_DIR`, default `torrents`) when looking for download copies.
- Anything in a library folder, Junk or a recycle bin, when looking for download copies.
- Plex itself deletes nothing: the cleaner only asks it to rescan, so a second copy elsewhere is safe.
- Titles you pressed **Keep** on.
- Download copies, when qBittorrent is not connected (the cleaner cannot tell what is still seeding).

If Sonarr or Radarr do not remove a title, nothing else about it is touched. If anything changed between
what you were shown and your confirmation, nothing is deleted and you are asked to look again.
