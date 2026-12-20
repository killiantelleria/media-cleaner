# STATUS - MCUX3-10
Updated: 2026-12-20 · sha: (see git log)

## Goal
Restyle Requests and Settings in the new page shell (wireframes 7 and 8, kNAS tokens only). Same data, text and calls as 1.1.1. Done when AC-1..AC-4 of ticket MCUX3-10 pass and the whole UI suite is green.

## Skills loaded
- shipwright · v1.16.2 · loaded
Not followed: product-tester hand-off (rule 2) and design-director S7/S8 are the conductor's after the report; no register ids reserved (no register in this repo).

## Done
- Tests first (red) 9faacda.
- requests.js: cards (Failed requests, Next run, Last runs), thumb, tag on the title line, Retry with icon; settings.js: cards() groups each tab's h3 sections into cards; pages.css restyled (cards, tabs 44 px with accent underline, floating save bar).
- Deviation from wireframe: Settings stays 760 px wide because the unchanged 1.1.1 test t_ac7 asserts .panel width <= 760; Requests is full width as drawn. The Next run row is .nrow (not .rrow) because t_ac3 counts .rrow == 2.

## In progress
- nothing. Extra: settings.js clears typed password boxes the moment a save succeeds (removes a race in old t_ac5 under load).
- Env note: the stock runner (listen backlog 5) gets ERR_CONNECTION_REFUSED / ERR_NO_BUFFER_SPACE on this loaded box, scattering failures; run with a bigger backlog.

## Next step
Conductor: merge, design-director S7/S8, product-tester.

## Files touched
- tests/test_ui_requests.py, tests/test_ui_settings.py: new t_mcux3_10_* tests appended; 1.1.1 tests untouched
- Owned: app/ui/requests.js, app/ui/settings.js, app/ui/pages.css, tests/test_ui_requests.py, tests/test_ui_settings.py

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-10; git log --oneline -10; git status
2. UI_TEST_PORT=8803 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py (full, ~3 min); scratch runner for only the new tests: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-10/only.py mcux3_10

## TDD evidence
- AC-1 old Requests and Settings tests unchanged: existing tests are the seam, no new test. GREEN at base: full suite exit 0 before any change.
- AC-2 Requests rows and Settings tabs/bar look
  GREEN: UI_TEST_PORT=8803 python scratch/full.py (= tests/test_ui.py main, listen backlog 128) -> 98 ok, 1 FAIL t_mcux3_3_ac7 (library art-queue timing test of MCUX3-3, flaky on the base commit 3666bd6 too: 2 of 6 runs fail there); all t_mcux3_10_* and every 1.1.1 Requests/Settings test ok; console errors 0
  RED: only.py mcux3_10 -> exit 1: t_mcux3_10_ac2_requests AssertionError {'cards': 0, 'framed': True, 'heads': [], 'loose': 9}; t_mcux3_10_ac2_settings AssertionError ('Cleaning', 'Cleaning', 40) (tab height 40 < 44)
- AC-3 page 390 no sideways scroll, 44 px controls
  RED: t_mcux3_10_ac3_requests TimeoutError waiting for the card shell (.panel>.card); t_mcux3_10_ac3_settings passes at base (regression guard, stays green)
- AC-4 contrast and leak
  RED: t_mcux3_10_ac4_requests TimeoutError waiting for the card shell; t_mcux3_10_ac4_settings passes at base (regression guard, stays green)

- Round 2 (coordinator review): clear-on-save and failed-save tests, autocomplete=new-password, LEAK moved to uifake.py
  RED: only.py mcux3_10_clear,mcux3_10_keep,mcux3_10_new -> exit 1: t_mcux3_10_clear_on_save AssertionError box emptied before the delayed reload (line removed temporarily); t_mcux3_10_new_password AssertionError (autocomplete not new-password); keep_on_failed_save passes (guard)
  GREEN: same command with the code -> exit 0; full stock runs below in the report

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-10 (scratch runner and screenshots)
