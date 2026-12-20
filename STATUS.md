# STATUS - MCUX3-9
Updated: 2026-12-20 · sha: see git log

## Goal
Organise page in the new shell (FR-14, FR-17): collection cards with plan rows, sticky move bar, "Undo the last move", no TV tab (Q4), shared modal() instead of confirm(). Styles under `.org` in organise.css. Done-check: tests/test_ui_organise.py green and the whole `python tests/test_ui.py` green.

## Skills loaded
- shipwright: v1.16.2 · loaded
Not followed: product-tester hand-off and the design-director S7/S8 pass are the conductor's after the report (brief); no register ids reserved (repo has no register).

## Done
- tests first (red): tests/test_ui_organise.py (fddb705)
- organise.js (cards, in-place sync, sticky bar, modal), organise.css (.org scope): 4 tests green, screenshots light/dark 1280/390 looked at

- fix round 1 (conductor): nothing pre-ticked, singular "Move 1 film into its own folder" (button and modal), Select all skips blocked; tests first (red) then green
- fix round 2 (independent review of 86a5ccd): try/catch/finally on Move and Undo with a persistent "Could not confirm" toast; in-flight lock ("Moving N films..." / "Putting back..."); partial results ("X moved, Y not moved: <first error>"); silent refresh with load(true) (no double GET, no Scanning wipe); plan reply validated; Select all and Clear use aria-disabled; plural helper; toast rides above the bar (--obarh); hostile-name and Esc tests

## In progress
- nothing

## Next step
Conductor: merge lane/MCUX3-9; design-director S7/S8 pass.

## Files touched
- tests/test_ui_organise.py, app/ui/organise.js, app/ui/organise.css (owned). Must not touch the rest.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-9; git log --oneline -10; git status
2. UI_TEST_PORT=8802 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py   (port 8802 only)
3. Trap (flake): tests/test_ui.py starts the fake with the default listen backlog (5). With the machine at 100% CPU, Chromium's burst of ~24 static file requests gets ERR_CONNECTION_REFUSED and random tests fail (3 full runs: different tests each time, each passes alone). A run with request_queue_size=128 passed 97 of 97 (one other lane's test needed a retry). uifake.py/test_ui.py are not mine: proposed fix for the conductor.
4. Trap: the fake /api/split holds one film, so the tests answer GET /api/split with page.route; the existing t_ac7 and t_ac8 need `#content .panel .opt` so rows keep those classes.

## TDD evidence
- AC-1 title, no TV tab or switch, collection groups with per-film rows and sizes
  RED: UI_TEST_PORT=8802 python scratch/run.py test_ui_organise -> exit 1: t_mcux3_9_ac1 AssertionError one card per collection
  GREEN: UI_TEST_PORT=8802 python scratch/run.py test_ui_organise -> exit 0 (4 ok); whole suite 97 ok via scratch/fullretry.py (listen backlog 128; see Traps)
- AC-2 ticks per film and collection, "Move N films" count, modal, exact ids, blocked disabled with reason
  RED: same run -> exit 1: t_mcux3_9_ac2 AssertionError 1.1.1 behaviour kept: every film that can move is ticked on open
  GREEN: same as AC-1
- AC-3 Undo posts /api/split-undo; read-only disables both buttons
  RED: same run -> exit 1: t_mcux3_9_ac3 AssertionError (undo button not found)
  GREEN: same as AC-1
- AC-4 phone: no small hits, no short controls, no sideways scroll, bar clear of the last card, light and dark
  RED: same run -> exit 1: t_mcux3_9_ac4 TimeoutError Locator.bounding_box (no .org)
  GREEN: same as AC-1

- FIX-1 nothing pre-ticked, "Move 1 film into its own folder", Select all never selects blocked
  RED: run.py test_ui_organise -> exit 1: t_mcux3_9_ac2 AssertionError nothing is ticked for you on open (owner rule)
  GREEN: run.py test_ui_organise -> exit 0
- FIX-2 POST failing / non-JSON / 403 / Undo failing; in-flight lock; partial results; silent refresh; plan check; focus; plurals
  RED: run.py test_ui_organise -> exit 1: t_mcux3_9_fix_errors TimeoutError wait_for_selector; fix_inflight AssertionError "3 of 8 films selected to move"; fix_partial "2 moved. Coastline Rising (2011).mkv: already exists"; fix_refresh (2, 1) GET split/all counts; fix_plan_check TimeoutError; fix_focus AssertionError; fix_plural AssertionError (hostile/Esc test was already green: regression guard)
  GREEN: run.py test_ui_organise -> exit 0 (12 ok, 0 console errors); whole suite 97 ok via fullretry.py (listen backlog 128)

- POLISH persistent toast Dismiss X + hidden on go(); re-click on Organise locks the old page and putBack cannot throw; no Select all with nothing movable; blocked id never in the move
  RED: run.py test_ui_organise polish -> exit 1: t_mcux3_9_polish_toast AssertionError 1280; polish_reclick "locked while the plan is on its way"; polish_nits "0 of 0 films selected to move" (Select all shown)
  GREEN: python tests/test_ui.py -> exit 0 (129 ok, ALL UI TESTS PASSED, 0 console errors); python tests/test_app.py -> exit 0

## Cleanup owed
- scratch: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-9
