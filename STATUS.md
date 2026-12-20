# STATUS — MCUX3-1 (prefactor: split ui.js / ui.css into app/ui/, tests split by page)
Updated: 2026-12-20 · sha: (see git log)

## Goal
Release R0 (1.1.2, no visible change): move the 1.1.1 page code verbatim into app/ui/* (spec §6), serve it from /ui/<name>.js|css,
add the seams for later lanes, split tests/test_ui.py by page. Done-check: `python tests/test_app.py && python tests/test_ui.py`.

## Done
- Red tests (d79d4ba), the split (f309b3d), the /ui route (cc2257f), evidence run (this commit)
- Real run: app.py on scratch data, Playwright 1280 + 390 (mouse and touch), 6 pages + drawer: 14 screenshots byte-identical to 1.1.1,
  DOM identical, 2980 elements with identical geometry and computed style, 0 console errors / failed requests / clienterror posts
- Test restructure: tests/uifake.py (fake server, helpers, goto()), tests/test_ui.py is the runner, tests moved to test_ui_menu/library/requests/settings/organise.py

## In progress
- nothing: lane done, waiting for the conductor

## Next step
Conductor: review the diff (edited lines are listed in tests/test_app.py MOVE_EDITED), merge, deploy R0 and check the kNAS gate CSP.

## Files touched
- app/ui/*.js (14), app/ui/*.css (9): moved code + seams; app/ui.js, app/ui.css deleted; app/ui.html: links, scripts, #banner #strip #popover; app/VERSION 1.1.2
- app/app.py: GET /ui/<name>.js|css replaces /ui.js, /ui.css; tests/test_app.py: route tests, move test, VERSION 1.1.2; tests/test_ui_prefactor.py (AC-4, AC-5)
- tests/uifake.py (new), tests/test_ui.py (runner), tests/test_ui_{menu,library,requests,settings,organise}.py (moved tests)
- Must not touch: README.md, CHANGELOG.md, Dockerfile, docker-compose.yml, docs/

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-1; git log --oneline -10; git status
2. `python tests/test_app.py`; `UI_TEST_PORT=8793 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py` (port 8793 only)
3. Traps: tree is LF; commit explicit paths only; never push.

## Fix round (independent review)
- Assert-count gate counts only the moved 1.1.1 test files (test_ui_menu/library/requests/settings/organise.py), not uifake.py or new t_mcux3_* files.
  1.1.1 figure re-verified from `git show a6d8dfe:tests/test_ui.py` with the same tokenize count: 102. Moved files: 21 + 18 + 34 + 29 + 0 = 102 (no assert lost).
- app.py /ui route: re.fullmatch, path built once. uifake.py: same fullmatch.
- test_app.py: VERSION no longer hard-coded: equals app/VERSION and matches x.y.z.
- Outputs: test_app.py exit 0 "ALL TESTS PASSED"; test_ui.py exit 0 "asserts in the moved 1.1.1 tests: 102 (1.1.1: 102)", 20 ok, "ALL UI TESTS PASSED".

## Move test retired (coordinator, after merge)
- The R0 line-multiset move test and MOVE_EDITED are removed from tests/test_app.py: they guarded the prefactor only and would fail every
  revamp lane that rewrites the moved lines. The /ui route tests (AC-1) and the VERSION test stay. Its R0 evidence below stays valid for f309b3d.
- Outputs: test_app.py exit 0 "ALL TESTS PASSED"; test_ui.py exit 0, 20 of 20 ok, "ALL UI TESTS PASSED".

## TDD evidence
- Test restructure (AC-2): RED not applicable: tests are moved, not new; the split suite passes against the unchanged 1.1.1 page
  GREEN: UI_TEST_PORT=8793 python tests/test_ui.py -> exit 0 (asserts: 102 (1.1.1: 102), 18 of 18 ok, ALL UI TESTS PASSED)

- AC-1 /ui/<name>.js|css served (200 + type + no-store + nosniff + gzip), traversal / unknown / upper-case / old /ui.js 404, 401 without the gate
  RED: python tests/test_app.py -> exit 1: FileNotFoundError: ... app\\ui (ui_files = sorted(os.listdir(UIDIR)), test_app.py:226)
  RED (after the split, before the route): python tests/test_app.py -> exit 1: AssertionError: ('actions.js', 404, 'text/plain; charset=utf-8')
  GREEN: python tests/test_app.py -> exit 0: ALL TESTS PASSED
- AC-3 move test (every 1.1.1 ui.js / ui.css line in app/ui/*, 31 listed edited lines)
  RED: python tests/test_app.py -> exit 1: (same run: app/ui does not exist yet)
  GREEN: python tests/test_app.py -> exit 0: "move test: 404 lines moved verbatim, 32 listed as edited, 67 new or edited lines in app/ui/*"
  (the edited list gained ui.css:104, the closing brace of the split media block, after the first green attempt said ['}'] missing)
  Sensitivity: one trailing space added to app/ui/settings.js line 5 -> exit 1 "moved lines missing or doubled"; PATH without git -> "SKIP: move test", exit 0
- AC-4 load order, empty #banner #strip #popover, TV DOM identical to the 1.1.1 snapshot at 1280 and 390
  RED: python tests/test_ui.py -> exit 1: FAIL t_mcux3_1_ac4 - AssertionError (script[src] list != SCRIPTS)
  GREEN: python tests/test_ui.py -> exit 0: ok t_mcux3_1_ac4
- AC-5 PAGES, SEL, viewGroups, posterCard, renderBanner, renderStrip; picked written only in select.js
  RED: python tests/test_ui.py -> exit 1: FAIL t_mcux3_1_ac5 - ReferenceError: PAGES is not defined; picked-writers: app/ui/select.js is missing
  GREEN: python tests/test_ui.py -> exit 0: ok t_mcux3_1_ac5; "picked written outside select.js: nowhere"
- AC-6 no console error, no api/clienterror post over the whole UI run (check added to the runner; 0 and 0 on 1.1.1)
  GREEN: python tests/test_ui.py -> exit 0: "console errors: 0, api/clienterror posts: 0", ALL UI TESTS PASSED

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-1 (evidence: shots.py, split_ui.py, split_tests.py, before2/, after2/); no server or browser left running
