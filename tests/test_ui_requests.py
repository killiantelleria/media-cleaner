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
