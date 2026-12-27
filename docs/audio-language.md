# Default audio track by original language

How to use it is in the [README](../README.md#default-audio-language). This note records why it works this way.

## Prior art and reuse

Checked on 2026-12-27 with a single web search; the projects below were not tried out, and their licence and upkeep were not checked.

| Concern | Decision |
|---|---|
| Changing the flag | **Adopt** [`mkvpropedit`](https://mkvtoolnix.download/doc/mkvpropedit.html) (MKV header edit) and [`ffmpeg`](https://ffmpeg.org/ffmpeg.html) stream copy (MP4). Both are installed from Debian, not copied. |
| The rule, the checks, the hard-link handling | **Copy** the pattern from our own earlier one-off script, which was only run as a dry run. |
| [MKVPriority](https://github.com/kennethsible/mkvpriority) | Reads the original language from Radarr and Sonarr, but runs from their import scripts or webhooks and is MKV-first. Not adopted: the cleaner already has the schedule, the screen and the settings. |
| [A Tdarr plugin](https://github.com/F0903/tdarr_plugin_filter_languages_and_set_defaults) | Needs Tdarr. Not adopted. |
| [Strip-tracks Docker mod](https://github.com/TheCatLady/dockermod-strip-tracks) | Removes tracks; this must never remove one. |

## Safety

- An MKV that is not shared is edited in place: only the header changes. The file is written down before the edit and looked at again just before it (same inode, size, date and link count). If the check after it fails, the old flags are written back; if the cleaner is killed in the middle, the next start reports the file.
- An MP4, and any hard-linked file, is changed as a hidden temporary copy (`.audiodefault-tmp.*`) in the same folder that replaces the file only after the check, and only if the file did not change meanwhile. The temporary file is always removed, also after a restart.
- A copy needs the file's size plus 50 GB free. It gets the old owner and mode and is flushed to disk before it replaces the file, the folder after.
- `ffmpeg` drops the Dolby Vision box (`dvcC`, `dvvC`) from MP4 without `-strict unofficial`. With it the box was kept in a test on ffmpeg 9.1; each copy is also compared with its original, and a copy that lost or changed the box is thrown away.
- Paths come from Sonarr and Radarr and are refused when they lead outside `TV_DIR` or `MOVIES_DIR`.
- State is kept in the settings folder: `audio-seen.json` (size, date and wanted language per file) and `audio.json` (history, failures, Plex shows already set).
