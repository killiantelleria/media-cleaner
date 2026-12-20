# STATUS - MCUX3-7
Updated: 2026-12-20 · sha: see git log (implementation commit)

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

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-7 (scratch: run script, screenshots, logs)
- no servers left running
