"""Fix lane FIXC of release 1.2.0 (MC-UX-3): a card whose poster is not an image (D9), selected cards that clip their meta text and a last row
hidden behind the hint pill or the bar (D10), the footer credit contrast (D11). Run them with python tests/test_ui.py."""
from uifake import *
from test_ui_menu import CONTRAST, theme

def settle(p):   # the poster art arrives in rounds and redraws the grid each time: wait until it is quiet
    p.wait_for_function("busy===0&&queue.length===0"); p.wait_for_timeout(500)
def titled(n):   # n safe titles of two tiny files each ("2 files · under 1 MB"), plus one title of three seasons with a risky file (a chip, and the "need your choice" line)
    out = []
    for i in range(1, n + 1):
        g = "T%02d" % i; out += [{"path": "media/tv/%s/S01/%s" % (g, nm), "group": g, "year": "", "folder": "S01", "name": "S01/" + nm, "size": 10, "cat": c} for nm, c in (("a.txt", "junk"), ("b.png", "image"))]
    for s in (1, 2, 3):
        for nm, c in (("a.txt", "junk"), ("b.avi", "other")):
            out.append({"path": "media/tv/Mixed/S0%d/%s" % (s, nm), "group": "Mixed", "year": "", "folder": "S0%d" % s, "name": "S0%d/%s" % (s, nm), "size": 10, "cat": c})
    return out
def page(b, width, n=14):
    p = open_page(b, width, tv=titled(n)); p.evaluate("fSort='name'; render()"); settle(p); return p

# D9: the art is a file that is not an image
BAD = b"notanimage"
def bad_art(p):
    hits = []
    p.route("**/api/art*", lambda r: r.fulfill(status=200, content_type="application/json", body='{"poster":"/poster-bad.jpg","title":"Fake Title","year":"2026"}'))
    def img(r): hits.append(1); r.fulfill(status=200, content_type="image/jpeg", body=BAD)
    p.route("**/poster-bad.jpg", img)
    p.evaluate("arts.clear(); redrawNow()"); settle(p); return hits
def t_mcux3_fix_d9_bad_poster_falls_back(b):
    for w in (1280, 390):
        p = page(b, w, 3); hits = bad_art(p)
        assert hits, "the route was never asked for the poster"
        assert p.locator(".grid .tile img").count() == 0, ("a card still shows the broken image", p.locator(".grid .tile img").count())
        n = p.locator(".grid > .poster").count(); assert p.locator(".grid .tile .art").count() == n, ("every card shows the no-art tile", n)
        assert p.locator(".grid .tile .art").first.text_content().strip() == "Fake Title", "the letter tile carries the title"
        before = len(hits)
        for _ in range(4): p.evaluate("redrawNow()"); p.wait_for_timeout(250)   # redraws (art arriving, a tick) must not ask for the bad file again
        assert len(hits) == before and len(hits) <= 3, ("the poster was requested again and again", before, len(hits))
        assert p.locator(".grid .tile img").count() == 0 and not p.errors, p.errors

# D10: selected cards never clip the meta text; the last row clears the hint pill and the bar
CLIPS = """()=>{const out=[]; document.querySelectorAll('.grid > .poster.sel').forEach(c=>{const sh=c.querySelector('.shade').getBoundingClientRect(), pc=c.getBoundingClientRect();
 c.querySelectorAll('.pmeta').forEach(m=>{ if(m.scrollWidth>m.clientWidth+1)out.push([c.dataset.group,'scrollWidth',m.scrollWidth,m.clientWidth]);
  const kids=[...m.childNodes].filter(n=>n.nodeType===3&&n.textContent.trim()||n.nodeType===1&&!n.hidden&&n.getClientRects().length&&!n.classList.contains('pdot'));
  kids.forEach(n=>{const r=document.createRange(); r.selectNodeContents(n); [...r.getClientRects()].forEach(q=>{ if(q.right>sh.right+.5||q.left<sh.left-.5||q.bottom>sh.bottom+.5||q.right>pc.right-1||q.bottom>pc.bottom-1)out.push([c.dataset.group,(n.textContent||'').trim(),Math.round(q.right),Math.round(sh.right)])})})})}); return out}"""
def select_all(p):   # every safe file, then one file of the mixed title off again so that card shows its "2 selected" chip as well
    p.click(".strip button.primary"); p.wait_for_selector("#bar")
    p.evaluate("(()=>{const l=viewGroups().find(([n])=>n==='Mixed')[1]; SEL.remove([l.filter(safeHere)[0].id]); repaint()})()"); p.wait_for_timeout(300)
def t_mcux3_fix_d10_meta_not_clipped(b):
    for w in (1280, 390):
        p = page(b, w)
        for name in ("light", "dark"):
            theme(p, name); select_all(p); n = p.locator(".grid > .poster.sel").count(); assert n >= 12, n
            assert p.locator(".poster.sel .chip:visible").count() >= 1, "the mixed card shows its chip"
            bad = p.evaluate(CLIPS); assert not bad, (w, name, bad[:4])
            txt = p.eval_on_selector_all(".poster.sel .pmeta", "els=>els.map(e=>e.textContent)"); assert any("under 1 MB" in t for t in txt) and any("3 seasons" in t for t in txt), txt
            p.click("#bar button[aria-label='Clear selection']"); p.wait_for_function("picked.size===0")
def t_mcux3_fix_d10_last_row_clear(b):
    for w in (1280, 390):
        p = page(b, w); select_all(p); p.wait_for_selector("#mc-hint")
        p.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)"); p.wait_for_timeout(300)
        last = p.evaluate("(()=>{const c=[...document.querySelectorAll('.grid > .poster')]; return Math.max(...c.map(x=>x.getBoundingClientRect().bottom))})()")
        top = p.evaluate("Math.min(document.getElementById('bar').getBoundingClientRect().top,document.getElementById('mc-hint').getBoundingClientRect().top)")
        assert last <= top - 2, (w, "the last card row is behind the hint pill or the bar", last, top)

# D11: the footer credit (and every text the page draws outside a poster) reaches 4.5:1 in both themes, on the real kNAS tokens
def t_mcux3_fix_d11_contrast(b):
    for w in (1280, 390):
        p = page(b, w, 4)
        for name in ("light", "dark"):
            theme(p, name); select_all(p)
            sel = "#content *:not(.poster):not(.poster *):not(:disabled),#bar *:not(:disabled),.credit"
            res = p.evaluate(CONTRAST.replace("#nav *", sel)); assert len(res) >= 4, res
            cr = [r for r in res if r[0].startswith("Posters:")]; assert cr and cr[0][1] >= 4.5, (w, name, "credit", cr)
            assert not [r for r in res if r[1] < 4.5], (w, name, [r for r in res if r[1] < 4.5])
            p.click("#bar button[aria-label='Clear selection']"); p.wait_for_function("picked.size===0")
