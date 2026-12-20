# STATUS — MCUX3-1 (prefactor: split ui.js / ui.css into app/ui/, tests split by page)
Updated: 2026-12-20 · sha: (see git log)

## Goal
Release R0 (1.1.2, no visible change): move the 1.1.1 page code verbatim into app/ui/* (spec §6), serve it from /ui/<name>.js|css,
add the seams for later lanes, split tests/test_ui.py by page. Done-check: `python tests/test_app.py && python tests/test_ui.py`.

## Done
- Test restructure: tests/uifake.py (fake server, helpers, goto()), tests/test_ui.py is the runner, tests moved to test_ui_menu/library/requests/settings/organise.py

## In progress
- Red tests for the route, the move test and the new seams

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

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-1 (scratch scripts and screenshots)
