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
- State is kept in the settings folder: `audio-seen.json` (size, date and wanted language per file), `audio.json` (history, failures, Plex shows already set), `audio-tracks.json` (each file's tracks, as last read) and `audio-choices.json` (the languages chosen per file).

## Which language

- A title whose original language (as Sonarr or Radarr name it) is on the "keep original audio" list plays in it, everything else in the preferred language. The default, English with Spanish kept, is the rule 1.5.0 had built in.
- `audio-seen.json` records the wanted language, so a changed setting reads the file again at the next scan. The Languages page applies the settings to what was last read, so it shows the new "should be ..." at once.
- Plex: each show of a kept language is set once to that language's code (`es-ES`, `fr-FR`, `ja-JP` and so on; the table is `LANGUAGES` in `app/app.py`). Only `es-ES` was in use before; the other codes were not tried against a Plex server. Removing a language from the list leaves the preference already set in Plex.

## The Languages page

- It is built from `audio-tracks.json` only, so opening it reads no film and asks Sonarr and Radarr nothing. A file that changed since the last scan shows its old tracks until the next one.
- The browser gets an id per file (a hash of its path inside the data folder), never a path. Make default looks the ids up in the scanned list, and each path goes through the same library check as Sonarr's and Radarr's.
- Make default runs the audio job on the ticked files only: the same change and verification code, one job at a time. It asks Sonarr and Radarr nothing and does not forget old failures.
- The 10-minute wait for a file that may still be arriving does not apply to a file the cleaner itself last wrote or already handled.
- Not handled: Plex's per-show audio preference is not changed by a choice.
