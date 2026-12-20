# STATUS - MCUX3-7
Updated: 2026-12-20 · sha: see git log (fix round)

## Goal
Persistent result banner with Undo in #banner (FR-12): Move to Junk and Keep feed it instead of the toast; any later action replaces it; state in sessionStorage `mc-undo`. Done-check: tests/test_ui_banner.py green and the whole `python tests/test_ui.py` suite green.

## Done
- tests first (red): tests/test_ui_banner.py (c0d65e7)
- banner.js, banner.css, actions.js: all 8 banner tests green, full suite 59 ok, test_app green

## In progress
- nothing; waiting for the conductor's merge and the design-director S7/S8 pass

## Next step
Conductor: merge lane/MCUX3-7 into batch/MC-UX-3 and run the full suite on the merged sha.

## Files touched
- tests/test_ui_banner.py (owned), app/ui/banner.js, app/ui/banner.css, app/ui/actions.js (owned). Must not touch the rest.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-7; git log --oneline -10; git status
2. UI_TEST_PORT=8800 <venv python> tests/test_ui.py   (venv: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe; port 8800 only)
3. Trap: the default fake POST reply is {"done":1,"errors":[]}; the banner counts files from the posted paths, not from `done`.

## TDD evidence
- AC-1 banner text, purge sentence 14 / 0, three buttons, no toast, still there after 10 s
  RED: UI_TEST_PORT=8800 python scratch/run.py test_ui_banner -> exit 1: t_mcux3_7_ac1 TimeoutError wait_for_function (no banner)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- AC-2 Undo restore body, "Put back 21 files", failed paths excluded, failing restore keeps Undo
  RED: same run -> exit 1: t_mcux3_7_ac2 TimeoutError wait_for_function (no banner)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- AC-3 Keep banner and unignore body
  RED: same run -> exit 1: t_mcux3_7_ac3 TimeoutError wait_for_function (no banner)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- AC-4 survives tick/search/drawer/page change/settings; replaced by next move; Delete has no Undo
  RED: same run -> exit 1: t_mcux3_7_ac4 TimeoutError wait_for_function (no banner)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- AC-5 reload keeps only paths still in Junk; new session none
  RED: same run -> exit 1: t_mcux3_7_ac5 TimeoutError wait_for_function (no banner)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- AC-6 role=status, no focus steal, "Moving F files to Junk...", 44 px at 390, light and dark
  RED: same run -> exit 1: t_mcux3_7_ac6 AssertionError (#banner has no role=status)
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)
- EXTRA delete modal sentence; every other action replaces the banner
  RED: same run -> exit 1: t_mcux3_7_delete_modal AssertionError (old text "This frees 18 MB and cannot be undone"); t_mcux3_7_replaced_by_every_action TimeoutError
  GREEN: UI_TEST_PORT=8800 python tests/test_ui.py -> exit 0 (59 ok, ALL UI TESTS PASSED)

## Fix round (review of 9fb4fa2)
- R1 server-derived move result (done:0 = nothing moved; startsWith matching; unknown failures resolved from Junk after load(true)):
  RED: UI_TEST_PORT=8800 python scratch/run.py test_ui_banner -> exit 1: t_mcux3_7_r1_nothing_moved / r1_capped_errors / r1_colon_in_path / r1_already_in_junk TimeoutError (no or wrong banner)
  GREEN: python tests/test_ui.py -> exit 0 (67 ok)
- R2 Keep reads the reply (done, errors, non-JSON, HTTP error; Undo uses done):
  RED: t_mcux3_7_r2_keep_replies TimeoutError
  GREEN: same full run
- R3 no ubOwn flag: X-Mc-Undo header, hook installed at first paint (after KNAS.patchFetch), explicit drops in actions.js; Undo disabled + aria-busy (one POST); #strip emptied off the library pages; own .banner .ibtn rule:
  RED: t_mcux3_7_r3_async_knas_wrapper TimeoutError; t_mcux3_7_strip_only_on_library_pages AssertionError Settings; t_mcux3_7_close_button_own_css AssertionError
  GREEN: same full run
- Note: tests for Keep and Move now mock the server reply (done = count) because the fake answers done:1 to everything.

## Fix round 2 (re-review of 5016475)
- F1 Keep Undo covers only requested ∩ now-ignored − before-ignored when done<requested; F2 failing refresh: toast, no stuck busy; F3 move Undo count from done, unknown failures resolved from Junk; F4 token guards stale follow-ups (UB.tok, busy ids); F6 toast r.error:
  RED: python scratch/run.py test_ui_banner -> exit 1: r2_keep_replies (full 3-path Undo), f1_keep_already_ignored, f2_refresh_fails, f3_undo_count_from_server TimeoutError, f4_newer_banner_wins (stale banner), f6_error_field ("Nothing was moved")
  GREEN: python tests/test_ui.py -> exit 0 (82 ok); python tests/test_app.py -> exit 0

## Fix round 3 (review of the merged banner)
- R1 Keep Undo refreshes the lists; R2 repeated identical Undo failure keeps a working button (UB.shown reset in bannerShow); O3 Undo refreshes even when replaced, un-awaited loads get .catch; tok guard on the known-branch banners (token taken when the request left; send and ignoreFiles carry X-Mc-Own so the hook leaves them alone):
  RED: python scratch/run.py test_ui_banner -> exit 1: g1_keep_undo_refreshes, g2_repeated_undo_failure, g3_undo_after_replace_still_refreshes TimeoutError; g4_older_reply_cannot_overwrite AssertionError; g5_no_unhandled_refresh_rejection AssertionError (promise: Failed to fetch)
  GREEN: python tests/test_ui.py (scratch/bigq.py, listen backlog 128) -> exit 0, 98 ok; python tests/test_app.py -> exit 0
- Trap: with many sessions running Chromium (250+ headless shells) the fake server's listen backlog of 5 refuses connections (ERR_CONNECTION_REFUSED across unrelated tests); not a product failure.

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-7 (scratch: run script, screenshots, logs)
- no servers left running
