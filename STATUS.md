# STATUS — MCUX3-5 (drawer: reasons per file, duplicate keep radio, TV seasons, prev/next)
Updated: 2026-12-20 · sha: see git log

## Goal
Implement ticket MCUX3-5 (FR-8, FR-9, FR-10, FR-17) in app/ui/drawer.js, app/ui/drawer.css, tests/test_ui_drawer.py only. Done-check: AC-1..AC-6 pass in tests/test_ui_drawer.py and the whole page suite stays green.

## Done
- tests written first, all red (ab2bdb2)
- drawer.js / drawer.css rewritten: reasonFor, SAFE / YOU CHOOSE sections, duplicate radio group, TV seasons, i of N prev/next, footer, phone sheet, focus trap and return
- whole page suite green (58 tests), tests/test_app.py green

## In progress
- nothing

## Next step
Conductor: merge-dispatch review (design-director S7/S8 on the screenshots in the scratch folder).

## Files touched
- tests/test_ui_drawer.py: new, one test per AC (+ parts/junk)
- app/ui/drawer.js, app/ui/drawer.css: owned, rewritten
- must not touch: every other file under app/ and README.md, CHANGELOG.md

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-5; git log --oneline -10; git status
2. UI_TEST_PORT=8798 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py (all page tests); no other server is needed
3. no known traps

## TDD evidence
- AC-1 reasons (spec 5)  RED: tests/test_ui.py t_mcux3_5_ac1 -> FAIL AssertionError (no .why rows, reasonFor missing)
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac1
- AC-2 drawer follows the card  RED: t_mcux3_5_ac2 -> FAIL TimeoutError (no .dsum box)
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac2
- AC-3 duplicate radio  RED: t_mcux3_5_ac3 -> FAIL AssertionError (no radio group)
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac3
- AC-4 i of N, prev/next  RED: t_mcux3_5_ac4 -> FAIL TimeoutError (no .dpos)
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac4
- AC-5 TV seasons  RED: t_mcux3_5_ac5 -> FAIL AssertionError (no .season)
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac5
- AC-6 footer, phone sheet, focus  RED: t_mcux3_5_ac6 -> FAIL AssertionError
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_ac6
- extra parts/junk  RED: t_mcux3_5_parts_and_junk -> FAIL AssertionError
  GREEN: python tests/test_ui.py -> exit 0, ok t_mcux3_5_parts_and_junk

- FIX ROUND (review of 3f3a256)
  RED: t_mcux3_5_f1_two_films_one_card, f2_destructive, f3_never_selected_only_when_risky, f9_f10_names -> FAIL (3ce0df9)
  GREEN: python tests/test_ui.py -> exit 0 (62 tests); python tests/test_app.py -> ALL TESTS PASSED
  F1 movie copies sub-grouped by title+year (mirror of film_key), unplaceable copies get plain ticks; F3 wording only when not low risk; F4 Keep tooltip; F5 'N selected' on a season holding a picked risky file; F8 d-prefixed helpers; F9/F10 names

## Cleanup owed
- scratch: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-5 (screenshots and a runner, outside the repo)
- no servers left running (the fake server of each run is in-process and ends with it)
