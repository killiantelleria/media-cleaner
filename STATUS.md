# STATUS - MCUX3-9
Updated: 2026-12-20 · sha: see git log

## Goal
Organise page in the new shell (FR-14, FR-17): collection cards with plan rows, sticky move bar, "Undo the last move", no TV tab (Q4), shared modal() instead of confirm(). Styles under `.org` in organise.css. Done-check: tests/test_ui_organise.py green and the whole `python tests/test_ui.py` green.

## Skills loaded
- shipwright: v1.16.2 · loaded
Not followed: product-tester hand-off and the design-director S7/S8 pass are the conductor's after the report (brief); no register ids reserved (repo has no register).

## Done
- tests first (red): tests/test_ui_organise.py

## In progress
- organise.js and organise.css

## Next step
Make the 4 tests green, screenshots, full suite.

## Files touched
- tests/test_ui_organise.py, app/ui/organise.js, app/ui/organise.css (owned). Must not touch the rest.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-9; git log --oneline -10; git status
2. UI_TEST_PORT=8802 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py   (port 8802 only)
3. Trap: the fake /api/split holds one film, so the tests answer GET /api/split with page.route; the existing t_ac7 and t_ac8 need `#content .panel .opt` so rows keep those classes.

## TDD evidence
(filled at the end)

## Cleanup owed
- scratch: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-9
