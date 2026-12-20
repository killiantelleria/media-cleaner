"""Run: python tests/test_ui.py   (needs Playwright with a Chromium: pip install playwright; skips itself if it is missing).

The runner of the page tests: it starts the FAKE server of tests/uifake.py (page files, kNAS stand-ins, fixed /api/* JSON; no real
app, no Seerr, no Plex, no secrets, no internet), then runs every t_ function of every tests/test_ui_*.py in a headless Chromium.
Later lanes add their own tests/test_ui_<area>.py; this file picks them up. Port: UI_TEST_PORT, default 8792."""
import glob, importlib, io, os, sys, threading, tokenize, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import uifake
from uifake import Fake, PORT, ThreadingHTTPServer, sync_playwright
PREFIXES = ("t_ac", "t_fix", "t_r3", "t_mcux3")
ASSERTS_1_1_1 = 102   # assert statements in the 1.1.1 tests/test_ui.py (a6d8dfe): the split suite may not have fewer
TESTS_1_1_1 = ["t_ac1", "t_ac2", "t_ac3", "t_ac4", "t_ac5", "t_ac6", "t_ac7", "t_ac8", "t_fix_time", "t_fix_messages", "t_fix_preview", "t_fix_requests",
               "t_fix_slow_retry", "t_fix_save_pending", "t_r3_feedback", "t_r3_errorbox", "t_r3_total", "t_r3_menu"]   # every one must still run

def count_asserts():
    n = 0
    for path in [os.path.join(HERE, "uifake.py"), *glob.glob(os.path.join(HERE, "test_ui*.py"))]:
        with open(path, encoding="utf-8") as f:
            n += sum(1 for t in tokenize.generate_tokens(io.StringIO(f.read()).readline) if t.type == tokenize.NAME and t.string == "assert")
    return n

def tests():
    for path in sorted(glob.glob(os.path.join(HERE, "test_ui_*.py"))):
        mod = importlib.import_module(os.path.basename(path)[:-3])
        for name, fn in vars(mod).items():
            if name.startswith(PREFIXES) and callable(fn): yield name, fn

def main():
    failed = []
    n = count_asserts(); print("asserts: %d (1.1.1: %d)" % (n, ASSERTS_1_1_1))
    if n < ASSERTS_1_1_1: failed.append("assert-count")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM") or None)   # PW_CHROMIUM: path of an already installed chrome.exe
            ran = []
            for name, fn in tests():
                ran.append(name)
                try: fn(b); print("ok   ", name)
                except Exception as e: failed.append(name); print("FAIL ", name, "-", type(e).__name__, str(e).splitlines()[0][:300] if str(e) else traceback.format_exc().splitlines()[-3])
            b.close()
            missing = [t for t in TESTS_1_1_1 if t not in ran]
            if missing: failed.append("missing 1.1.1 tests: " + " ".join(missing)); print("FAIL  missing 1.1.1 tests:", missing)
    finally:
        srv.shutdown()
    print("ALL UI TESTS PASSED" if not failed else "UI TESTS FAILED: " + ", ".join(failed)); sys.exit(1 if failed else 0)
if __name__ == "__main__": main()
