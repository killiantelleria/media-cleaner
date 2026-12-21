"""MC-AUTH-1: the built-in password sign-in in a real browser, against the REAL app (password mode, a throwaway folder, no
internet) - not the fake server. Run by tests/test_ui.py."""
import json, os, sys, tempfile, threading
HERE = os.path.dirname(os.path.abspath(__file__))
from uifake import ThreadingHTTPServer
sys.path.insert(0, os.path.join(HERE, "..", "app")); sys.dont_write_bytecode = True
PW = "correct-horse-battery-9"

def t_auth_sign_in_out_and_expiry(browser):
    import app
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "media/tv")); os.makedirs(os.path.join(d, "media/movies"))
    app.DATA, app.JUNK, app.CONFIG, app.LOG_DIR = d, os.path.join(d, "_junk"), os.path.join(d, "cfg"), os.path.join(d, "cfg", "logs")
    app.TRUSTED_GATE, app.ONLINE = set(), False
    answers = [PW, PW]; assert app.set_password(lambda *a: answers.pop()) == 0 and app.load_auth() == "password"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % srv.server_port
    try:
        for width in (1280, 390):
            ctx = browser.new_context(viewport={"width": width, "height": 844}); ctx.set_default_timeout(8000); page = ctx.new_page()
            errors, urls = [], []; page.on("pageerror", lambda e: errors.append(str(e))); page.on("request", lambda r: urls.append(r.url))
            page.on("console", lambda m: m.type == "error" and "status of 401" not in m.text and errors.append(m.text))   # the wrong password and the expired session answer 401
            def sign_in(pw):
                page.fill("#p", pw); page.click("#go")
            def open_settings():
                page.wait_for_selector("#nav .nav", state="attached")
                if page.locator("#menubtn").is_visible(): page.click("#menubtn")
                page.click("#nav .nav:has-text('Settings')"); page.wait_for_selector(".tabs")
            page.goto(base); page.wait_for_url(base + "login")
            assert page.evaluate("[...document.querySelectorAll('input,button')].every(e=>e.getBoundingClientRect().height>=43.5)")
            sign_in("not-the-password"); page.wait_for_selector("#msg:has-text('Wrong password')"); assert page.url == base + "login"
            sign_in(PW); page.wait_for_url(base); page.wait_for_selector(".empty, .poster")
            assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--canvas').trim()"), "colours without the kNAS files"
            open_settings(); page.click("#hact .btn:has-text('Sign out')"); page.wait_for_url(base + "login")
            page.goto(base); page.wait_for_url(base + "login")
            sign_in(PW); page.wait_for_url(base + "**"); open_settings()
            app.SESSIONS.clear()   # the session expired on the server: the next call sends the page to the sign-in
            page.click(".tabs [role=tab]:text-is('Logs')"); page.wait_for_url(base + "login")
            assert not errors, errors
            assert not [u for u in urls if "_knas" in u], urls
            ctx.close(); app.FAILS.clear(); del app.GLOBAL_FAILS[:]
    finally:
        srv.shutdown(); srv.server_close()
