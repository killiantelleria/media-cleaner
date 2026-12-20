# STATUS - MCUX3-8
Updated: 2026-12-20 · sha: see git log

## Goal
Junk as a poster grid with days-left badges (FR-13, FR-17): `junk_list()` adds `junked` (day, "" when unknown) to /api/all; PAGES.junk renders titles with posterCard (badge "N d", meta TV/Movie + size), soonest first, a "N titles are deleted for good in 3 days or less" band with Select them, "Moved to Junk on <date>" in the drawer. Done-check: `python tests/test_app.py` prints ALL TESTS PASSED and `python tests/test_ui.py` is green.

## Skills loaded
- shipwright: v1.16.2, loaded (Skill tool)
- Not followed: G9 product-tester hand-off (the conductor runs design-director S7/S8 and the product verdict after this report); no code-reviewer subagent was spawned (default is direct invocation); no new register ids were reserved ("none: this repo has no register").

## Done
- AC-1 junk_list junked date (bc76dd4 test red, 06742af code)
- AC-2..AC-5, drawer date: tests red (a1365f0), code green (c1551b9)

## In progress
- nothing

## Next step
Conductor: merge lane/MCUX3-8 into batch/MC-UX-3, run the full suite on the merged sha, design-director S7/S8 on the Junk screen.

## Files touched
- app/app.py: `junk_day()`, `junk_list()` adds `"junked"` (owned)
- app/ui/core.js: one line, `junked:f.junked||true` (the server's day stays in `junked` as a string; true when none) (owned, frozen but this line)
- app/ui/junk.js, app/ui/junk.css: the Junk page (owned)
- tests/test_app.py, tests/test_ui_junk.py (owned)
- Must not touch: every other app/ui file, ui.html, README.md, CHANGELOG.md

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-8; git log --oneline -10; git status
2. `python tests/test_app.py`; `UI_TEST_PORT=8801 <venv python> tests/test_ui.py` (venv: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe)
3. Trap: filters.js, grid.js and shell.js are not ours: junk.js wraps `viewGroups`, `renderGrid`, `renderStrip` and `render` (reassigned globals) instead of editing them.

## TDD evidence
- AC-1 junked date on junk items (python + HTTP key set)
  RED: python tests/test_app.py -> exit 1: KeyError: 'junked' (assert all(j["junked"] == today ...))
  GREEN: python tests/test_app.py -> exit 0: ALL TESTS PASSED
- AC-2 badges "2 d","3 d","12 d" in order; purgeDays 0: no badge, 1.1.1 sub
  RED: UI_TEST_PORT=8801 python scratch/run.py test_ui_junk -> exit 1: t_mcux3_8_ac2 AssertionError (['Mid Show','New Show','Old Show'], ['','',''])
  GREEN: same command -> exit 0: all 6 test_ui_junk tests ok; full suite (tests/test_ui.py via scratch/full.py, listen backlog 256) -> exit 0: ALL UI TESTS PASSED, console errors 0
- AC-3 band text, Select them selects every file of those titles, absent when none
  RED: same run -> exit 1: t_mcux3_8_ac3 AssertionError (band missing)
  GREEN: same command -> exit 0
- AC-4 Restore posts picked paths, Delete modal + /api/delete {}, Junk is empty
  RED: n/a, already true in 1.1.1 and kept (t_mcux3_8_ac4 passes before and after; characterisation of the kept behaviour)
  GREEN: same command -> exit 0
- AC-5 390 px two columns, badge contrast >= 4.5, no small targets, no sideways scroll
  RED: same run -> exit 1: t_mcux3_8_ac5 AssertionError (band absent)
  GREEN: same command -> exit 0
- EXTRA drawer "Moved to Junk on <date>" (core.js carries the date)
  RED: same run -> exit 1: t_mcux3_8_drawer_date AssertionError (date missing)
  GREEN: same command -> exit 0

## Fix round (review of ba6b245, owner: never promise more time than the purge allows)
- app.py: `junkedTs` (epoch seconds int, 0 unknown) next to `junked`; non-dict junked.json guarded. junk.js: days left = floor((oldest stamp of the whole title + purgeDays*86400 - now)/86400) clamped at 0, no time zone, future/no stamp = unknown, search never changes a title's age, band selects all files of its titles, data-days instead of parseInt, tooltip "At least N days left...". core.js needs no change: its spread already carries junkedTs.
- tests/uifake.py: request_queue_size 256 (2abaa07), batch merge was already up to date.
  RED: python tests/test_app.py -> exit 1: KeyError: 'junkedTs'; run.py test_ui_junk -> t_mcux3_8_never_more_than_allowed / time_zones / future_stamp / search_keeps_the_title_age AssertionError (e.g. ['2 d','2 d'] for 1 d 23 h; Kiritimati ['1 d','2 d','11 d'])
  GREEN: python tests/test_app.py -> ALL TESTS PASSED; run.py test_ui_junk -> 10 ok

## Fix round 3 (round-2 review of 03e5645)
- R1 the badge stays fresh: junk.js jRefresh() recomputes badges (days, text, tooltip, label, soon class) and the band in place on visibilitychange (visible again) and every 60 s while on Junk; one timer (jTimer), cleared when leaving Junk. O2 junk_stamp returns 1 for a numeric stamp of 0 or less ("0 d", due now). O4 tooltip "Less than a day left..." for 0 < remaining < 1 day, "Due now..." only when overdue.
  RED: python tests/test_app.py -> exit 1: AssertionError (junk_stamp(0) == 1); run.py test_ui_junk -> t_mcux3_8_stays_fresh_timer AssertionError (band still "1 title"), stays_fresh_visible TimeoutError, timer_lifecycle ReferenceError jTimer, never_more_than_allowed AssertionError (tooltip)
  GREEN: python tests/test_app.py -> ALL TESTS PASSED; run.py test_ui_junk -> 13 ok
- The merge of batch/MC-UX-3 was a fast-forward to d07094c; the batch deleted STATUS.md, restored from 03e5645.

## Note on the full run
Plain `python tests/test_ui.py` failed under heavy host load (other lanes running): Chromium got ERR_CONNECTION_REFUSED from the fake server (stdlib listen backlog 5), a different set of unrelated tests each time; every one passed alone. With the backlog raised to 256 (scratch/full.py, not committed) the whole suite passed.

## Cleanup owed
- scratch: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-8 (screenshots, run.py, shots.py, outputs); the worktree is left for the conductor
- no servers or browsers left running (port 8801 only)
