# STATUS — MCUX3-1 (prefactor: split ui.js / ui.css into app/ui/, tests split by page)
Updated: 2026-12-20 · sha: (see git log)

## Goal
Release R0 (1.1.2, no visible change): move the 1.1.1 page code verbatim into app/ui/* (spec §6), serve it from /ui/<name>.js|css,
add the seams for later lanes, split tests/test_ui.py by page. Done-check: `python tests/test_app.py && python tests/test_ui.py`.

## Done
- Test restructure: tests/uifake.py (fake server, helpers, goto()), tests/test_ui.py is the runner, tests moved to test_ui_menu/library/requests/settings/organise.py

## In progress
- Red tests committed; next: the split (app/ui/*, ui.html) and the /ui route

## Next step
Write tests/test_app.py route + move tests and tests/test_ui_split.py (AC-4, AC-5), commit them red.

## Files touched
- tests/uifake.py (new), tests/test_ui.py (runner), tests/test_ui_{menu,library,requests,settings,organise}.py (moved tests)
- Must not touch: README.md, CHANGELOG.md, Dockerfile, docker-compose.yml, docs/

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-1; git log --oneline -10; git status
2. `python tests/test_app.py`; `UI_TEST_PORT=8793 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py` (port 8793 only)
3. Traps: tree is LF; commit explicit paths only; never push.

## TDD evidence
- Test restructure (AC-2): RED not applicable: tests are moved, not new; the split suite passes against the unchanged 1.1.1 page
  GREEN: UI_TEST_PORT=8793 python tests/test_ui.py -> exit 0 (asserts: 102 (1.1.1: 102), 18 of 18 ok, ALL UI TESTS PASSED)

- AC-1 /ui/<name>.js|css served (200 + type + no-store + nosniff + gzip), traversal / unknown / upper-case / old /ui.js 404, 401 without the gate
  RED: python tests/test_app.py -> exit 1: FileNotFoundError: ... app\\ui (ui_files = sorted(os.listdir(UIDIR)), test_app.py:226)
- AC-3 move test (every 1.1.1 ui.js / ui.css line in app/ui/*, 31 listed edited lines)
  RED: python tests/test_app.py -> exit 1: (same run: app/ui does not exist yet)
- AC-4 load order, empty #banner #strip #popover, TV DOM identical to the 1.1.1 snapshot at 1280 and 390
  RED: python tests/test_ui.py -> exit 1: FAIL t_mcux3_1_ac4 - AssertionError (script[src] list != SCRIPTS)
- AC-5 PAGES, SEL, viewGroups, posterCard, renderBanner, renderStrip; picked written only in select.js
  RED: python tests/test_ui.py -> exit 1: FAIL t_mcux3_1_ac5 - ReferenceError: PAGES is not defined; picked-writers: app/ui/select.js is missing
- AC-6 no console error, no api/clienterror post over the whole UI run (check added to the runner; 0 and 0 on 1.1.1)

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-1 (scratch scripts and screenshots)
