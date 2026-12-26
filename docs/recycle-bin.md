# Recycle bin of Radarr and Sonarr on the Junk page

How to turn it on is in the [README](../README.md#radarr-and-sonarr-recycle-bin). This note records why it works this way.

## Prior art and reuse

Checked on 2026-12-26.

| Concern | Decision |
|---|---|
| Keeping a deleted or replaced file | **Adopt** the native recycle bin of [Radarr](https://github.com/Radarr/Radarr) and [Sonarr](https://github.com/Sonarr/Sonarr) (both GPL-3.0). Nothing of theirs is copied or bundled: the cleaner only reads the folder they write. |
| Emptying the bin by age | **Adopt** their "Recycling Bin Cleanup" days. No second purge in the cleaner. |
| Listing, restoring, deleting | **Reuse** the cleaner's Junk page, its selection and confirmation, `READ_ONLY`, and the path helpers `inside()` and `prune()`. No new dependency. |

## What the upstream code does

From `src/NzbDrone.Core/MediaFiles/RecycleBinProvider.cs` and its callers, `develop` branch of both apps:

- A deleted or replaced file goes to `<bin>/<path of its folder, counted from the folder above the film or series>/<file>`: `<film folder>/<file>` in Radarr, `<series folder>/<season folder>/<file>` in Sonarr. Removing a whole film or series with its files moves the folder to `<bin>/<folder name>`.
- A second file of the same name gets `_2`, `_3` and so on.
- The app sets the file's modification time to the moment it binned it, and its cleanup compares that time with the number of days. The cleaner shows it as the date of deletion. If an app cannot set the time (it ignores that error), the file keeps its old date.
- With no Recycling Bin set, the apps delete at once.

Because the path is counted from the folder above the film or series, a restore goes to `MOVIES_DIR/<film folder>` or `TV_DIR/<series folder>`. A library with extra levels (for example collection folders between the library folder and the films) would not get them back.

## Safety

- Restore and delete act only inside `_junk` and the two bins; a restore stays inside its library and never replaces a file.
- Symbolic links in a bin are not listed, a bin folder that is itself a link is left alone, and a link that leads out of a folder is refused.
