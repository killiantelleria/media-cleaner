"""Page tests of the recycle bin on Junk: files Radarr and Sonarr binned are listed with their source, size and date, and can be
restored or deleted for good (the chosen ones or all). Run them with python tests/test_ui.py."""
import datetime as dt, time
from uifake import *

def item(path, lib, group, name, source, days=2, size=2 * 10**9):   # an item of /api/all "junk"; source: cleaner | radarr | sonarr
    ts = int(time.time() - days * 86400 + 3600)
    return {"path": path, "lib": lib, "group": group, "year": "", "folder": group, "name": name, "size": size, "cat": "junked", "from": source,
            "junked": dt.date.fromtimestamp(ts).isoformat(), "junkedTs": ts}
OWN = item("media/movies/Own Film/own.nfo", "movies", "Own Film", "own.nfo", "cleaner", 5, 10**6)
RAD = item("_recycle/radarr/Old Film (1999)/Old Film.mkv", "movies", "Old Film", "Old Film.mkv", "radarr", 6)
SON = item("_recycle/sonarr/Show B/Season 1/e1.mkv", "tv", "Show B", "Season 1/e1.mkv", "sonarr", 1)
ALL = [OWN, RAD, SON]

def page(b, junk=ALL, width=1280):
    settings = fresh()["settings"]; settings["purgeDays"] = 7
    p = open_page(b, width, junk=junk, settings=settings); goto(p, "Junk"); p.wait_for_selector(".poster"); return p
def card(p, g): return p.locator(".poster:has(.ptitle:text-is('%s'))" % g)
def sent(p, route):
    for _ in range(40):
        if posted(route): break
        p.wait_for_timeout(100)
    return posted(route)
def text(p, sel): return " ".join(p.inner_text(sel).split())

def t_bin_listing(b):   # where each came from, its size and when it was deleted; no countdown for the arrs' files; what the bins do not do
    p = page(b)
    assert "Movie · 2.0 GB · Radarr" in card(p, "Old Film").inner_text() and "TV · 2.0 GB · Sonarr" in card(p, "Show B").inner_text() and "Radarr" not in card(p, "Own Film").inner_text()
    assert card(p, "Own Film").locator(".timer").count() == 1 and p.locator("#content .timer").count() == 1, "only the cleaner's own files count down"
    assert text(p, "#strip").startswith("1 title is deleted for good"), text(p, "#strip")
    note = text(p, "#jnote")
    assert "inside Plex do not go to the bin" in note and "Radarr and Sonarr notice on their next library scan" in note, note
    for g, row in (("Old Film", "Deleted by Radarr on " + RAD["junked"]), ("Show B", "Deleted by Sonarr on " + SON["junked"]), ("Own Film", "Moved to Junk on " + OWN["junked"] + " by the cleaner")):
        card(p, g).locator(".open").click(); p.wait_for_selector("#drawer .frow")
        assert row in text(p, "#drawer") and ("2.0 GB" in text(p, "#drawer .frow") or g == "Own Film"), text(p, "#drawer")
        p.click("#drawer .close")
    goto(p, "TV shows"); assert not p.locator("#jnote").is_visible() and not p.errors, p.errors

def t_bin_delete_selected(b):   # the bar: delete only what is ticked, after typing DELETE
    p = page(b); card(p, "Old Film").locator(".pick input").click()
    p.click("#bar button:text-is('Delete 1 file for good...')"); p.wait_for_selector("#modal.show")
    m = text(p, "#modal"); assert "Delete 1 file for good?" in m and "cannot be undone" in m and "everything" not in m, m
    assert p.locator("#modal button.danger").is_disabled() and not posted("/api/delete")
    p.fill("#modal input", "DELETE"); p.click("#modal button.danger")
    assert sent(p, "/api/delete") == [{"paths": [RAD["path"]]}], posted("/api/delete")

def t_bin_delete_one_file(b):   # the drawer: tick one file, delete that one
    second = item("_recycle/radarr/Old Film (1999)/Old Film.en.srt", "movies", "Old Film", "Old Film.en.srt", "radarr", 6, 10)
    p = page(b, [RAD, second]); card(p, "Old Film").locator(".open").click(); p.wait_for_selector("#drawer .frow")
    go = p.locator("#drawer .foot button:text-is('Delete for good...')"); assert go.is_disabled()
    p.click("#drawer .frow:has-text('Old Film.en.srt') input"); go.click(); p.wait_for_selector("#modal.show")
    assert "Delete 1 file for good?" in text(p, "#modal"); p.fill("#modal input", "DELETE"); p.click("#modal button.danger")
    assert sent(p, "/api/delete") == [{"paths": [second["path"]]}], posted("/api/delete")

def t_bin_restore(b):
    p = page(b); card(p, "Show B").locator(".pick input").click(); p.click("#bar button.primary")
    assert sent(p, "/api/restore") == [{"paths": [SON["path"]]}], posted("/api/restore")

def t_bin_same_title(b):   # a film and a series with one title are two cards: files, ticks, side panel and count stay apart
    film = item("_recycle/radarr/Fargo (1996)/Fargo.mkv", "movies", "Fargo", "Fargo.mkv", "radarr", 2)
    fnfo = item("media/movies/Fargo/a.nfo", "movies", "Fargo", "a.nfo", "cleaner", 1, 10**6)
    show = item("_recycle/sonarr/Fargo/Season 1/e1.mkv", "tv", "Fargo", "Season 1/e1.mkv", "sonarr", 1)
    snfo = item("media/tv/Fargo/Season 1/e1.nfo", "tv", "Fargo", "Season 1/e1.nfo", "cleaner", 5, 10**6)
    p = page(b, [film, fnfo, show, snfo])
    assert card(p, "Fargo").count() == 2, card(p, "Fargo").count()
    movie, series = p.locator("#content .poster:has-text('Movie ·')"), p.locator("#content .poster:has-text('TV ·')")
    p.click("#strip button:text-is('Select them')")   # only the series is due soon: the film's files are not touched
    assert p.evaluate("[...picked]") == ["junk:" + snfo["path"]], p.evaluate("[...picked]")
    p.click("#bar button[aria-label='Clear selection']")
    movie.locator(".pick input").click()
    assert p.inner_text("#bar b") == "1 selected" and p.locator("#bar button.primary").inner_text().strip() == "Restore 2 files"
    series.locator(".pick input").click(); assert p.inner_text("#bar b") == "2 selected", p.inner_text("#bar b")
    movie.locator(".open").click(); p.wait_for_selector("#drawer .frow")
    t = text(p, "#drawer"); assert p.locator("#drawer .frow").count() == 2 and "Radarr" in t and "Sonarr" not in t and text(p, "#drawer h2") == "Fargo", t
    p.click("#drawer .dprev"); t = text(p, "#drawer"); assert "Sonarr" in t and "Radarr" not in t and text(p, "#drawer h2") == "Fargo", t   # the series comes first: it is due sooner
    p.click("#drawer .close"); assert not p.errors, p.errors

def t_bin_phone(b):   # 390 px with the three buttons of the bar, and the drawer: no sideways scroll, no small target
    p = page(b, width=390); card(p, "Old Film").locator(".pick input").click()
    assert no_h_scroll(p) and not short_controls(p) and not small_hits(p), (short_controls(p), small_hits(p))
    assert p.locator("#bar button:text-is('Delete 1 file for good...')").is_visible()
    card(p, "Old Film").locator(".open").click(); p.wait_for_selector("#drawer .frow")
    assert no_h_scroll(p) and not short_controls(p), short_controls(p)
    assert not p.errors, p.errors
