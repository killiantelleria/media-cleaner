# STATUS — MCB-1 (screens: Requests page, header Update Plex, Settings tabs + save bar, About)
Updated: 2026-12-19 22:30 · sha: see `git log -1` (this file is committed in the last commit of the lane)

## Goal
Build the three settled choices plus the About tab (ticket MCB-1, AC-1..AC-8) inside the existing visual system. Done-check: `python tests/test_ui.py` prints ALL UI TESTS PASSED, `node --check app/ui.js` passes, `python tests/test_app.py` prints ALL TESTS PASSED, screenshots opened and described below.

## Done
- Update Plex is a header button next to the title on every page (only when Plex is set); left menu is exactly TV shows, Movies, Junk, Organise, Requests (only when Seerr is set, badge when failed > 0), Settings.
- Requests page: failed rows (title and year, type tag, requested by, how long ago), Retry per row, Retry all in the header, Next run, Last runs, empty / error / not-connected states, reload after a retry, badge follows the list.
- Settings as tabs Cleaning, Duplicates, Connections, Seerr retry, Logs, About; one always-visible save bar ("All saved" / "Unsaved changes", one Save saves settings and, when a connection box was touched, the connections); drafts survive tab switches and background reloads; leaving Settings with unsaved changes asks first.
- About: "Version <n>", "Build <sha>, deployed <time>" when present, GitHub link. Tolerates an older server with no `version`.
- Small fixes met on the way: `redrawNow` no longer paints the library grid over Organise/Requests; search box hidden on pages that have nothing to search; "Save space" preset renamed "Smaller files" (no second "Save" button); long select labels shortened (hint line below).

## In progress
nothing.

## Next step
Conductor: merge `lane/MCB-1` after MCA-1, then run `python tests/test_ui.py` (needs Playwright, see below) and the design-director S7/S8 on the screenshots; deploy-time check against the live Seerr (real titles, real `created` time zone: the page shows "how long ago" by reading `created` as the browser's local time).

## Files touched
- app/ui.html: header row with `#hact` (page actions) next to the title.
- app/ui.css: header actions, nav badge, tabs, Requests rows, alert box, About, mobile 44 px rules (buttons, tabs, fields, nav), save-bar variant.
- app/ui.js: nav, `actions()` header buttons, `renderRequests`, settings split into tab functions with a draft, `saveBar`/`saveAll`, `api()` helper, About.
- tests/test_ui.py (new, mine): Playwright page tests against a fake server defined in the file; one test per AC. Skips itself when Playwright is missing; `PW_CHROMIUM` can point at an installed chrome.exe; port `UI_TEST_PORT` (default 8792).
- Must not touch (untouched): app/app.py, tests/test_app.py, app/VERSION, .gitignore, README.md, Dockerfile, docker-compose.yml, docs/.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCB-1; git log --oneline -10; git status
2. `PW_CHROMIUM=<chrome.exe> C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python tests/test_ui.py` (port 8792). Screenshots: `scratch-MCB-1/shoot.py`; smoke against the real app: `scratch-MCB-1/smoke.py` (starts app.py on 8792, stops it).
3. Traps: the working tree arrives with CRLF in some files (`sed -i 's/\r$//'`); the page needs `/_knas/*` which the app does not serve (the tests fake them; real tokens/kbar not checked here).

## TDD evidence
Test commit e336d8f precedes every source commit. The RED run was captured with `| tail`, which hides the exit code; the script itself ends with `sys.exit(1)` on any failure and printed `UI TESTS FAILED: t_ac1 ... t_ac8`. After the RED commit I added two things to the fake server only (an `/api/split` route and `seerr.last`) and nothing to the assertions.
- AC-1 Update Plex header button, exact menu
  RED: python tests/test_ui.py -> exit 1: t_ac1 TypeError: Cannot read properties of null (reading 'textContent') (no `span` label in menu items)
  GREEN: python tests/test_ui.py -> exit 0 (ok t_ac1)
- AC-2 Requests menu item only when Seerr set, badge when failed > 0
  RED: -> exit 1: t_ac2 TimeoutError Locator.inner_text: Timeout 30000ms exceeded (no badge)
  GREEN: -> exit 0 (ok t_ac2)
- AC-3 Requests page (rows, Retry, Retry all, history, next run, empty, error)
  RED: -> exit 1: t_ac3 TimeoutError Page.click: Timeout 30000ms exceeded (no Requests menu item)
  GREEN: -> exit 0 (ok t_ac3)
- AC-4 Settings tabs, own controls only, Connections keeps Test/Forget/help, tab survives a save
  RED: -> exit 1: t_ac4 TimeoutError Page.wait_for_selector: Timeout 30000ms exceeded (no .tabs)
  GREEN: -> exit 0 (ok t_ac4)
- AC-5 one always-visible save bar, Unsaved/All saved, one press saves settings and connections
  RED: -> exit 1: t_ac5 TimeoutError Page.click: Timeout 30000ms exceeded
  GREEN: -> exit 0 (ok t_ac5)
- AC-6 About: Version, build and deployed, GitHub link
  RED: -> exit 1: t_ac6 TimeoutError Page.click: Timeout 30000ms exceeded
  GREEN: -> exit 0 (ok t_ac6)
- AC-7 390 px: no sideways page scroll, every control >= 44 px, tabs scroll; 1280 px tidy
  RED: -> exit 1: t_ac7 AssertionError ('shows', [['BUTTON:TV shows3', 34], ['BUTTON:Movies0', 34], ... ['BUTTON:Junk files 2', 32]])
  GREEN: -> exit 0 (ok t_ac7)
- AC-8 no key rendered or prefilled, node --check, existing pages still work
  RED: -> exit 1: t_ac8 TimeoutError Page.click: Timeout 30000ms exceeded
  GREEN: -> exit 0 (ok t_ac8); node --check app/ui.js ok; python tests/test_app.py -> ALL TESTS PASSED

## Screenshots opened and described (all in C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/shots3/, `<width>-<name>-view.png` = what is on screen, `-full.png` = whole page on a tall viewport)
Stub caveat: the kNAS tokens, kbar and knas.js are my stand-ins (a plain black 84 px strip says "kNAS", colours are guesses), so look, colours and the real bar height are not verified here.
- 1280-requests-failed / 390-requests-failed: two rows ("Ray Gunn (2026)" Movie tag, "Orbit Crew (2024)" TV tag, who asked, "3 h ago", "2 days ago"), a Retry button each at the right; header shows "Requests", primary "Retry all", "Update Plex"; menu badge "2" in an orange ring; below: Next run text, "Retry settings" button, two Last runs rows. Right at both widths. Not great: the "Retry settings" button next to "Next run" is a bit vague.
- 1280-requests-empty / 390-requests-empty: dashed box "Nothing failed / Every request Seerr knows about went through.", Retry all greyed, badge gone from the menu, history still listed. Right.
- 1280-requests-error / 390-requests-error: orange-bordered box "Seerr returned an error / Seerr said 401 (check the API key)", Retry all greyed, history still listed. The menu badge still says 2 (it comes from /api/all and is left alone when Seerr cannot answer); I judged that right but it can look odd.
- 1280-settings-cleaning-view / 390: tabs row with Cleaning underlined, low-risk toggles, junk types box; bar at the bottom "All saved" + blue Save, always on screen. At 390 the tab row is cut at "Seerr re" (scrolls sideways) and a row is partly under the bar (expected for a fixed bar). The -full shots show the rest: Schedule, Safety, Clean now, Kept items.
- duplicates (both widths): Smaller files / Best quality presets, four resolution boxes (wrap onto two lines at 390, boxes now aligned with their labels after I fixed a misaligned "480p"), three selects now full width at 390 with short labels, plus the hint paragraph. Fixed: the long select text was cut off before.
- connections (both widths): intro, "Where do I find these?" fold, Seerr and Plex address boxes, key boxes showing only the placeholder "saved (type to replace)", four buttons (Forget Seerr key, Forget Plex token, Test Seerr, Test Plex) that wrap to two rows at 390, Telling Plex toggles. connections-unsaved shows dots in the key box and an orange "Unsaved changes"; connections-toast shows the toast sitting just above the bar. OK.
- seerr-retry, logs, about (both widths): daily retry toggle + time + last run + "See the failed requests"; log lines in a grey mono box with Refresh/Download and "Last runs"; About shows "Version 1.1.0", "Build 3f9c2a1, deployed 2026-12-20 09:14" and a "GitHub: killiantelleria/media-cleaner" button. (An earlier set of shots showed "Unsaved changes" on these because my script had typed in the key box first; the unsaved state following you across tabs is by design.)
- 1280-header-tv / 390-header-tv: "TV shows" with "Update Plex" right after the title; no Update Plex in the menu; at 390 the menu is a sideways-scrolling row; the library grid and the Clean bar look as before.
- Not looked at: the Junk, Movies and Organise pages in screenshots (only exercised by the tests and the real-app smoke run), light/dark real kNAS themes.

## Fix round (review of 66f2ad3: CHANGES NEEDED), test commit 9f95076 before the fix commit
- Time: `REL` reads Seerr's UTC `created` (with Z; a string without a zone is read as UTC). Test t_fix_time runs Auckland, Los Angeles and UTC, with and without Z.
  RED: python tests/test_ui.py -> exit 1: t_fix_time AssertionError ('Pacific/Auckland', False, '... Requested by killiantelleria, 16 h ago ...')
  GREEN: python tests/test_ui.py -> exit 0 (ok t_fix_time)
- Key leak check: the fake /api/all now carries conn.seerrKey and conn.plexToken (key-shaped); t_ac8 asserts the value is in no text, HTML, input value or placeholder on any Settings tab or the Requests page. This is a guard, it was green from the start; mutation proof: prefilling the key box made t_ac8 (and t_ac5) fail, then restored.
- Also (each with a test, red first): save message "Settings saved, connections not: ..." and the bar stays unsaved (t_fix_messages); preview mode disables Save, Update Plex and Retry (t_fix_preview, uses `readOnly` from /api/all); "Retry schedule" label, reply without failed/history tolerated (t_fix_requests); missing requestedBy shows "someone" (t_fix_time); search input 44 px at 390 (t_ac7 red on `INPUT:Search` 22 px).
- No test: prefs=draft before load, the older-response guard (request counter), dead `saved` branch in send(), dead aside h5 css, reqData -> boolean `reqLoaded`.
- Scope answers applied: "Save space" label restored; test regex now ^Save$|^Saving.

## Fix round 2 (re-review of b183882), test commit 1678813 before the fix commit
- Retry then leave while Seerr is slow: `retryRequests` only re-renders when still on Requests; `renderRequests` also returns at once if the tab is not Requests. Header writes stay BEFORE the fetch guard on purpose (entering the page must show its title while Seerr answers; the stale write came only from the unconditional call).
  RED: python tests/test_ui.py -> exit 1: t_fix_slow_retry AssertionError ('Requests', 'Seerr requests that failed, and when they are sent again.')
  GREEN: -> exit 0 (ok t_fix_slow_retry)
- Bar said "Saving..." until /api/all returned: `saveBar()` now runs right after the state is cleared.
  RED: -> exit 1: t_fix_save_pending TimeoutError Page.wait_for_selector: Timeout 1500ms exceeded
  GREEN: -> exit 0 (ok t_fix_save_pending)
- Unparseable date shows nothing (no ", +2026-bad"); +hh:mm case added. RED: t_fix_time AssertionError (row text contained "2026-bad"). GREEN: ok t_fix_time.
- Small: dead code removed (readOnly&&false, 'largest' branch, unused i and gb), nav badge via textContent, search box 46 px box with a 44 px input (looked at: 390-after-fix2-tv.png), stray no-op and loose assertion dropped from the tests.

## Fix round 3 (product-test findings D4, D2/D1, D5, D6, D8), test commit before the fix commit
RED (python tests/test_ui.py -> exit 1): t_ac7 AssertionError ('drawer', [['Tick all Junk files', 'bare', 22, 22]]); t_r3_feedback AssertionError pressed button says Sending...; t_r3_errorbox AssertionError ('slow', 'Seerr returned an error'); t_r3_total AssertionError (no "Showing 2 of 120 failed requests"); t_r3_menu AssertionError [False, 'none', True].
GREEN (python tests/test_ui.py -> exit 0): all 18 tests ok.
- D4: pressed button "Sending..." / "Sending all...", note "This can take a few seconds per request", single retry says "Sent again" or "Could not send request again", history "found N, sent again M" with "still failed" only when <= found.
- D2/D1: headline "Seerr did not answer" for "Seerr did not answer..." / "Seerr took too long...", else "Seerr returned an error"; "Try again" button; history row with ok:false shows "Could not reach Seerr".
- D5: "Showing N of <total> failed requests" when total > list length; absent total is fine.
- D6: menu strip gets a right-edge fade while more is hidden (class `more`), and keeps the active item in view on load and on page change.
- D8: tick boxes in the drawer header and Organise headers sit in 44 px labels; the 44 px test now checks every visible tick box's hit area (cards 54 px, drawer, Organise, settings).
- Screenshots looked at: scratch-MCB-1/shots3/r3-390-{menu,sending,error,drawer}.png (drawer one was caught mid slide-in, not a bug). Browser note: the cached chromium-1234 is gone; Playwright now finds its own chromium-1260, so PW_CHROMIUM is no longer needed here.

## Real-app smoke (scratch-MCB-1/smoke.py, app.py from this worktree on 8792, fake files, stopped afterwards)
Menu without Requests (Seerr not set), 1 show poster, clean moved 2 files to Junk, Junk restore put them back, Organise opened, ticking Extras and Save wrote `settings.json` low.extra true, About with the old backend says "Version unknown" (no `version` yet), Seerr retry tab says to add Seerr first, no page errors. Joining parts, Plex and Seerr were not exercised against anything real.

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1 (venv `pw`, screenshots `shots`, `shots2`, `shots3`, `realdata`, scripts). Kept on purpose so the reviewer can open the screenshots.
- Worktree C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCB-1 left for the conductor.

## Micro change: Update Plex only on TV shows, Movies, Junk, Organise (owner: "ok those 4")
RED: python tests/test_ui.py -> exit 1: t_ac1 AssertionError ('Requests', 0)
GREEN: python tests/test_ui.py -> exit 0 (all 18 ok). Branch was fast-forwarded to worktree-seerr-retry 373de9e first (which had deleted STATUS.md; restored here from 3f94219).
