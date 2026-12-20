"""Page tests: Requests page (failed Seerr requests, Retry, history, times). Moved from the 1.1.1 tests/test_ui.py (MCUX3-1); run them with python tests/test_ui.py."""
from uifake import *

def t_ac3(b):
    for w in (1280, 390):
        p = open_page(b, w); goto(p, "Requests"); p.wait_for_selector(".rrow")
        rows = p.locator(".rrow"); assert rows.count() == 2
        r0 = rows.nth(0).inner_text(); assert "Ray Gunn" in r0 and "2026" in r0 and "Movie" in r0 and "killiantelleria" in r0 and "3 h ago" in r0, r0
        r1 = rows.nth(1).inner_text(); assert "Orbit Crew" in r1 and "TV" in r1 and "ana" in r1 and "2 days ago" in r1, r1
        assert rows.nth(0).locator("button:text-is('Retry')").count() == 1 and p.locator("#hact button:text-is('Retry all')").count() == 1
        txt = p.inner_text("#content"); assert "Next" in txt and "Sun 20 Dec, 08:00" in txt and "run now (request #51)" in txt and "Seerr said no" in txt, txt
        gets = S["gets"].count("/api/seerr-requests"); rows.nth(0).locator("button:text-is('Retry')").click()
        assert "Sent again" in toast(p); p.wait_for_function("document.querySelectorAll('.rrow').length===1")
        assert posted("/api/seerr-retry") == [{"id": 57}] and S["gets"].count("/api/seerr-requests") > gets, "reload after retry"
        assert p.locator("#nav small.badge").inner_text() == "1", "badge follows the list"
        p.click("#hact button:text-is('Retry all')"); p.wait_for_selector(".empty:has-text('Nothing failed')"); assert posted("/api/seerr-retry")[-1] == {}
        p = open_page(b, w, mode="empty"); goto(p, "Requests"); p.wait_for_selector(".empty:has-text('Nothing failed')"); assert "run now (request #51)" in p.inner_text("#content")
        p = open_page(b, w, mode="error"); goto(p, "Requests"); p.wait_for_selector(".empty:has-text('error')")
        assert "Seerr said 401" in p.inner_text("#content") and "run now (request #51)" in p.inner_text("#content"), "error state keeps the history"
def t_fix_time(b):   # Seerr's createdAt is UTC: "3 h ago" must not depend on the browser's time zone
    for tz in ("Pacific/Auckland", "America/Los_Angeles", "UTC"):
        for zone in (True, False):   # with the Z, and an old-style string with no zone designator (read as UTC)
            S.clear(); fr = fresh(); fr["failed"][0]["created"] = ago(zone=zone, hours=3); fr["failed"][1]["created"] = ago(zone=zone, days=2)
            p = open_page(b, 1280, tz=tz); S.update(fr); goto(p, "Settings"); goto(p, "Requests"); p.wait_for_selector(".rrow")
            t = p.inner_text("#content"); assert "3 h ago" in t and "2 days ago" in t, (tz, zone, t)
    off = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3) + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%S+05:30")
    p = open_page(b, 1280, tz="Pacific/Auckland"); S["failed"][0]["created"] = off; goto(p, "Requests"); p.wait_for_selector(".rrow"); assert "3 h ago" in p.inner_text(".rrow >> nth=0"), "an explicit +hh:mm offset is honoured"
    p = open_page(b, 1280, tz="Pacific/Auckland"); S["failed"][0]["created"] = "+2026-bad"; S["failed"][0].pop("requestedBy")
    goto(p, "Requests"); p.wait_for_selector(".rrow"); t = p.inner_text(".rrow >> nth=0"); assert "Requested by someone" in t and "NaN" not in t and "undefined" not in t and "2026-bad" not in t, t
def t_fix_requests(b):
    p = open_page(b, 1280); goto(p, "Requests"); p.wait_for_selector(".rrow"); assert p.locator("#content button:text-is('Retry schedule')").count() == 1
    p = open_page(b, 1280, mode="partial"); goto(p, "Requests"); p.wait_for_selector(".panel"); assert not p.errors, p.errors
    assert "Nothing failed" in p.inner_text("#content")   # a reply with no failed / history arrays must not break the page
def t_fix_slow_retry(b):   # Retry pressed, then the owner leaves while Seerr is slow: the new page keeps its own header
    p = open_page(b, 1280); goto(p, "Requests"); p.wait_for_selector(".rrow"); S["retryDelay"] = 1.5
    p.locator(".rrow button:text-is('Retry')").first.click(); goto(p, "Movies"); p.wait_for_timeout(2500)
    assert p.inner_text("#title") == "Movies" and p.locator("#hact button:text-is('Retry all')").count() == 0 and "Seerr requests that failed" not in p.inner_text("#sub"), (p.inner_text("#title"), p.inner_text("#sub"))
    assert not p.errors, p.errors
def t_r3_feedback(b):
    p = open_page(b, 1280); goto(p, "Requests"); p.wait_for_selector(".rrow"); S["retryDelay"] = 1.5
    p.locator(".rrow button:text-is('Retry')").first.click()
    assert p.locator(".rrow button:text-is('Sending...')").count() == 1 and p.locator("#hact button:text-is('Retry all')").is_disabled(), "pressed button says Sending..."
    assert "This can take a few seconds per request" in p.inner_text("#content")
    t = toast(p); assert t == "Sent again", t
    p.wait_for_selector(".rrow button:text-is('Retry')"); assert "few seconds per request" not in p.inner_text("#content"), "note gone after the reload"
    p.evaluate("document.getElementById('toast').classList.remove('show')"); p.click("#hact button:text-is('Retry all')"); assert p.locator("#hact button:text-is('Sending all...')").count() == 1; t = toast(p); assert t.startswith("Sent again: 1"), t
    S["failed"] = fresh()["failed"]; S["retryFail"] = True; goto(p, "Movies"); goto(p, "Requests"); p.wait_for_selector(".rrow"); p.evaluate("document.getElementById('toast').classList.remove('show')")
    p.locator(".rrow button:text-is('Retry')").first.click(); t = toast(p); assert t == "Could not send request again", t
    hist = p.inner_text("#content"); assert "found 2, sent again 2" in hist and "Could not reach Seerr" in hist, hist
    rows = [r for r in p.locator(".opt").all_inner_texts()]; r3 = [r for r in rows if "2026-12-17" in r][0]; assert "found 1, sent again 1" in r3 and "still failed" not in r3, r3
    assert "still failed" in [r for r in rows if "2026-12-18" in r][0]
def t_r3_errorbox(b):
    for mode, head in (("error", "Seerr returned an error"), ("slow", "Seerr did not answer"), ("toolong", "Seerr did not answer")):
        p = open_page(b, 1280, mode=mode); goto(p, "Requests"); p.wait_for_selector(".alert"); assert p.inner_text(".alert b") == head, (mode, p.inner_text(".alert b"))
    n = S["gets"].count("/api/seerr-requests"); S["mode"] = "failed"; p.click(".alert button:text-is('Try again')"); p.wait_for_selector(".rrow"); assert S["gets"].count("/api/seerr-requests") > n and p.locator(".alert").count() == 0
def t_r3_total(b):
    p = open_page(b, 1280, total=120); goto(p, "Requests"); p.wait_for_selector(".rrow"); assert "Showing 2 of 120 failed requests" in p.inner_text("#content")
    p = open_page(b, 1280); goto(p, "Requests"); p.wait_for_selector(".rrow"); assert "Showing" not in p.inner_text("#content")
    p = open_page(b, 1280, total=2); goto(p, "Requests"); p.wait_for_selector(".rrow"); assert "Showing" not in p.inner_text("#content")

# MCUX3-10: the Requests page in the new page shell (wireframe 7). The 1.1.1 tests above are unchanged; these only add the look.
from test_ui_menu import CONTRAST, theme
LEAK = "()=>[...document.querySelectorAll('input,textarea')].map(e=>e.value+' '+(e.placeholder||'')).join(' ')+' '+document.documentElement.outerHTML"
def look(page):   # the shell parts the wireframe draws: bordered rounded cards with a header, and nothing loose beside them
    return page.evaluate("""()=>{const cs=(e,k)=>getComputedStyle(e)[k], cards=[...document.querySelectorAll('#content .panel>.card')];
      return {cards:cards.length, framed:cards.every(c=>cs(c,'borderTopLeftRadius')!=='0px'&&cs(c,'borderTopWidth')==='1px'),
      heads:cards.map(c=>(c.querySelector(':scope>h3')||{}).textContent||null), loose:document.querySelectorAll('#content .panel>h3,#content .panel>.rrow,#content .panel>.opt').length}}""")
def t_mcux3_10_ac2_requests(b):   # AC-2, page 1280: rows, tag line, Retry at the row end, history lines
    p = open_page(b, 1280); goto(p, "Requests"); p.wait_for_selector(".rrow")
    lk = look(p); assert lk["cards"] == 3 and lk["loose"] == 0 and lk["framed"], lk
    assert [(h or "").split(" (")[0] for h in lk["heads"]] == ["Failed requests", "Next run", "Last runs"], lk
    for i, (title, tag, by) in enumerate((("Ray Gunn (2026)", "Movie", "Requested by killiantelleria, 3 h ago"), ("Orbit Crew (2024)", "TV", "Requested by ana, 2 days ago"))):
        row = p.locator(".panel>.card .rrow").nth(i); assert row.count() == 1
        assert row.locator(".rthumb").is_visible() and row.locator(".rthumb").get_attribute("aria-hidden") == "true"
        assert row.locator("b").inner_text() == title and row.locator(".tag").inner_text() == tag and row.locator("small").inner_text() == by, row.inner_text()
        rb, tb, tg, sm, bt = (row.bounding_box(), row.locator("b").bounding_box(), row.locator(".tag").bounding_box(), row.locator("small").bounding_box(), row.locator("button").bounding_box())
        assert abs((tg["y"] + tg["height"] / 2) - (tb["y"] + tb["height"] / 2)) < 12 and tg["x"] > tb["x"], "tag on the title line"
        assert sm["y"] >= tb["y"] + tb["height"] - 2, "requested-by line under the title"
        assert bt["x"] + bt["width"] >= rb["x"] + rb["width"] - 24 and abs((bt["y"] + bt["height"] / 2) - (rb["y"] + rb["height"] / 2)) < 6, ("Retry at the row end", rb, bt)
    assert p.locator(".panel>.card:has(h3:text-is('Next run')) button:text-is('Retry schedule')").count() == 1 and p.locator(".panel>.card:has(h3:text-is('Next run')) svg").count() >= 1
    assert p.locator(".rrow").count() == 2 and p.locator(".nrow").count() == 1, "only failed requests are .rrow rows (old t_ac3 counts them)"
    hist = p.locator(".panel>.card:has(h3:text-is('Last runs')) .opt"); assert hist.count() == 4
    t = hist.all_inner_texts(); assert "found 2, sent again 2" in t[0] and "found 1, sent again 0, still failed 1" in t[1] and "Could not reach Seerr" in t[3], t
    assert "found 1, sent again 1" in t[2] and "still failed" not in t[2], "still failed 5 > found 1 is not shown"
    for mode, want in (("empty", "Nothing failed"), ("error", "Seerr returned an error")):   # empty and error states live inside the same card
        q = open_page(b, 1280, mode=mode); goto(q, "Requests"); q.wait_for_selector(".panel>.card .empty"); assert want in q.inner_text(".panel>.card:first-child") and look(q)["loose"] == 0
def t_mcux3_10_ac3_requests(b):   # AC-3, page 390: Requests has no sideways scroll, big controls, Retry reachable
    for mode in ("failed", "empty", "error"):
        p = open_page(b, 390, mode=mode); goto(p, "Requests"); p.wait_for_selector(".panel>.card .rrow,.panel>.card .empty"); p.wait_for_timeout(150)
        assert no_h_scroll(p), (mode, "sideways scroll"); assert short_controls(p) == [], (mode, short_controls(p)); assert small_hits(p) == [], small_hits(p)
        if mode == "failed":
            for i in range(2): bt = p.locator(".rrow button").nth(i).bounding_box(); assert bt["x"] >= 0 and bt["x"] + bt["width"] <= 390 and bt["height"] >= 43.5, bt
def t_mcux3_10_ac4_requests(b):   # AC-4: WCAG AA text in light and dark, and no key-shaped value anywhere
    for w in (1280, 390):
        for mode in ("failed", "empty", "error"):
            p = open_page(b, w, mode=mode); goto(p, "Requests"); p.wait_for_selector(".panel>.card .rrow,.panel>.card .empty"); p.wait_for_timeout(150)
            for name in ("light", "dark"):
                theme(p, name); res = p.evaluate(CONTRAST.replace("#nav *", "#content *:not(:disabled),#hact *:not(:disabled),#title,#sub")); assert len(res) >= 5, res
                bad = [r for r in res if r[1] < 4.5]; assert not bad, (w, mode, name, bad)
            assert FAKE_KEY not in p.evaluate(LEAK), "a key-shaped value is on the page"
