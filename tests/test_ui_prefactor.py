"""Page tests of MCUX3-1 (R0 prefactor: the page split into app/ui/*, no visible change). Run them with python tests/test_ui.py."""
from uifake import *

SCRIPTS = ["/_knas/theme.js", "/_knas/knas.js"] + ["ui/%s.js" % n for n in ("core", "select", "filters", "actions", "banner", "shell", "grid", "drawer", "keys", "junk", "organise", "requests", "languages", "downloads", "remove", "settings", "boot")]
STYLES = ["/_knas/tokens.css", "/_knas/kbar.css"] + ["ui/%s.css" % n for n in ("base", "shell", "grid", "drawer", "filters", "banner", "junk", "organise", "pages")]
def f(p, g, size, cat, **kw): return {"path": p, "group": g, "year": "", "folder": "S01", "name": p.split("/", 3)[-1], "size": size, "cat": cat, **kw}
RICH = {"tv": [f("media/tv/Show A/S01/readme.txt", "Show A", 10, "junk"), f("media/tv/Show A/S01/a.png", "Show A", 3 * 10**6, "image"),
               f("media/tv/Show A/S01/Show A S01E02.mkv", "Show A", 3 * 10**8, "dup", dupkey="S01E02", best=True), f("media/tv/Show A/S01/Show A S01E02.mp4", "Show A", 2 * 10**8, "dup", dupkey="S01E02", best=False),
               f("media/tv/Show A/S01/Deleted.mkv", "Show A", 2 * 10**7, "extra"), f("media/tv/Show A/S01/notes.docx", "Show A", 10, "other"),
               f("media/tv/Orbit Crew/S02/sample.mkv", "Orbit Crew", 2 * 10**7, "sample"), f("media/tv/Orbit Crew/S02/empty", "Orbit Crew", 0, "folder"),
               f("media/tv/Zed/S01/Zed S01E01.avi", "Zed", 1.2 * 10**9, "other")],
        "movies": [f("media/movies/Film (2020)/RARBG.txt", "Film", 10, "junk")], "junk": [f("media/tv/Show A/S01/old.nfo", "Show A", 10, "junk")]}

def t_mcux3_1_ac4(b):   # load order of spec §6 and the #banner, #strip, #popover containers (the R0 1.1.1 DOM snapshot is retired: the revamp changes it)
    for w in (1280, 390):
        p = open_page(b, w); p.wait_for_timeout(300)
        assert p.eval_on_selector_all("script[src]", "els=>els.map(e=>e.getAttribute('src'))") == SCRIPTS
        assert p.eval_on_selector_all("link[rel=stylesheet]", "els=>els.map(e=>e.getAttribute('href'))") == STYLES
        assert p.evaluate("['banner','strip','popover'].map(i=>!!document.getElementById(i))") == [True, True, True]
        assert not p.errors, p.errors

def t_mcux3_1_ac5(b):   # the seams later lanes build on exist, and SEL is the only writer of the selection
    p = open_page(b, 1280)
    got = p.evaluate("""()=>({pages:Object.keys(PAGES).sort(), fns:[typeof viewGroups, typeof posterCard, typeof renderBanner, typeof renderStrip, typeof renderFilters,
      ...['add','remove','reset','toggleTitle','stateOf','selectAllSafe'].map(k=>typeof SEL[k])], every:['tv','movies','junk','organise','languages','downloads','remove','requests','settings'].every(k=>typeof PAGES[k].render==='function')})""")
    assert got["pages"] == sorted(["tv", "movies", "junk", "organise", "languages", "downloads", "remove", "requests", "settings"]) and got["every"], got
    assert set(got["fns"]) == {"function"}, got["fns"]
    st = p.evaluate("""()=>{const g=new Map(viewGroups()), a=g.get('Show A'), out=[SEL.stateOf(a)]; SEL.reset(); out.push(SEL.stateOf(a)); out.push(SEL.toggleTitle(a)); out.push(picked.size);
      out.push(SEL.toggleTitle(a)); out.push(picked.size); SEL.selectAllSafe(); out.push(picked.size); SEL.remove(['media/tv/Show B/S01/ad.png']); out.push(picked.size);
      out.push(viewGroups().map(x=>x[0]).join('|')); out.push(posterCard('Show A',a).className); return out}""")
    assert st == ["none", "none", "ticked", 2, "none", 0, 3, 2, "Show A|Show B", "poster sel"], st   # MCUX3-3: nothing is pre-ticked; the card is painted from picked (2 files left)
    p = open_page(b, 1280, **RICH)   # 1.1.1 opened with the safe files ticked (MCUX3-3: nothing is ticked now); Show A also has risky files, Zed has no safe file
    st = p.evaluate("""()=>{const g=new Map(viewGroups()), a=g.get('Show A'), out=[SEL.stateOf(a), SEL.stateOf(g.get('Zed')), SEL.stateOf(g.get('Orbit Crew'))];
      SEL.add([a.find(f=>f.cat==='extra').id]); out.push(SEL.stateOf(a)); out.push(SEL.toggleTitle(a)); out.push(SEL.toggleTitle(g.get('Zed'))); out.push(picked.size); return out}""")
    assert st == ["none", "review", "none", "mixed", "none", "review", 0], st
    assert not p.errors, p.errors
