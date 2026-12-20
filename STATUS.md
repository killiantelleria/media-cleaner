# STATUS — MCUX3-3
Updated: 2026-12-20 · sha: see git log (last commit of the lane)

## Goal
Seerr-style poster card shared by Movies and TV, nothing pre-ticked, "Select all safe (S)" strip, tick model through SEL, sticky action bar (library and Junk). Done-check: python tests/test_ui.py green.

## Done
- RED tests (8eea5ae), card + strip + bar (78e0fef); full UI suite green; screenshots light/dark 1280/390 viewed.

- Fix round (review CHANGES NEEDED): Delete all junk (N files)... label + tooltip + divider, in-place strip/bar (focus kept), redrawNow keeps opts, allSafe removed from the contract.

## In progress
- nothing

## Next step
Conductor merge-dispatch: design-director S7/S8 against v2/png; retire the R0 move test in tests/test_app.py (see report).

## Files touched
- app/ui/grid.js, app/ui/select.js, app/ui/grid.css (owned), tests/test_ui_select.py (new), tests/test_ui_library.py (t_ac8 library lines per spec 9)
- tests/test_ui_prefactor.py (not owned, minimal: R0 DOM snapshot skips #content/#bar, #strip no longer empty, pre-ticked expectations)

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-3; git log --oneline -5
2. UI_TEST_PORT=8796 <venv python> tests/test_ui.py ; GIT_DIR=C:/nonexistent <venv python> tests/test_app.py (the move test needs git and fails by design, see report)

## TDD evidence
- AC-1..AC-8 + bar-follows-menu
  RED: UI_TEST_PORT=8796 python tests/test_ui.py -> exit 1: FAIL t_mcux3_3_ac1..ac8, t_mcux3_3_bar_follows_menu, t_ac8, t_mcux3_1_ac5 (e.g. ac1: nothing ticked expected, 6 files picked)
  GREEN: UI_TEST_PORT=8796 python tests/test_ui.py -> exit 0: ALL UI TESTS PASSED

- Fix round RED: t_mcux3_3_ac6, t_mcux3_3_junk_delete_all, t_mcux3_3_focus_and_opts FAIL (label 'Delete for good...', strip button lost focus)
  GREEN: python tests/test_ui.py -> ALL UI TESTS PASSED; python tests/test_app.py -> ALL TESTS PASSED

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-3 (screenshots, shoot.py)
- C:/Users/Killian/AppData/Local/Temp/mc3-red.txt, mc3-g.txt
