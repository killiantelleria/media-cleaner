# STATUS — MCUX3-4 (shift-click range and keyboard selection)
Updated: 2026-12-20 · sha: see git log

## Goal
keys.js only: anchor, shift-click range, roving tab stop over the card ticks, Arrow / Shift+Arrow / Space / Shift+Space / Ctrl+A / Enter / Esc, one-time hint (localStorage mc-hint). Done-check: tests/test_ui_keys.py green and the whole `python tests/test_ui.py` as green as the base.

## Done
- tests first: tests/test_ui_keys.py (e71158b, red)
- app/ui/keys.js: anchor, shift-click range, roving tab stop, keys, hint; all keys tests green; full suite green except the pre-existing t_mcux3_1_ac4

## In progress
- nothing

## Next step
Conductor: read the diff, merge. Review the two proposals in the report (data-group hook on the card, focus ring of the Review pill).

## Files touched
- tests/test_ui_keys.py (owned), app/ui/keys.js (owned). Must not touch anything else.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-4; git log --oneline -5; git status
2. Venv python: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe ; `python tests/test_ui.py` (fake server on UI_TEST_PORT 8792, no app server)
3. Known: t_mcux3_1_ac4 already fails on the base (ed94fa7), not this lane.

## TDD evidence
RED = tests/test_ui_keys.py at e71158b with the empty keys.js, run by a scratch runner that runs only that module (same fake server and helpers as tests/test_ui.py): `python <scratch>/run_keys.py test_ui_keys` -> exit 1.
GREEN = the same command after keys.js, exit 0, repeated 3 times (no flake); and `python tests/test_ui.py` -> every test ok except t_mcux3_1_ac4, which already fails on the base ed94fa7 (stale nav snapshot after MCUX3-2; not this lane).
- AC-1 shift-click range
  RED: run_keys.py test_ui_keys -> exit 1: t_mcux3_4_ac1 AssertionError ['T02', 'T05'] (shift-click ticked card 6 only, no range)
  GREEN: run_keys.py test_ui_keys -> exit 0 (t_mcux3_4_ac1, t_mcux3_4_ac1_body_and_anchor ok)
- AC-2 roving tab stop and arrows
  RED: exit 1: t_mcux3_4_ac2 AssertionError (1280, 'Open T01: 1 season ...') (Tab lands on the card's Open button, every card is a tab stop)
  GREEN: exit 0 (t_mcux3_4_ac2, t_mcux3_4_ac2_review_and_redraw ok; 1280 and 390)
- AC-3 Space, Shift+Arrow, Shift+Space
  RED: exit 1: t_mcux3_4_ac3 AssertionError (['T01'], 'Select the safe files of T01') (Shift+ArrowRight ticks nothing)
  GREEN: exit 0 (t_mcux3_4_ac3, t_mcux3_4_ac3_rows_and_review ok)
- AC-4 Ctrl+A
  RED: exit 1: t_mcux3_4_ac4 AssertionError [] (Ctrl+A selects nothing)
  GREEN: exit 0 (t_mcux3_4_ac4 ok)
- AC-5 Enter, Esc order
  RED: exit 1: t_mcux3_4_ac5 TimeoutError wait_for_selector #drawer.show (Enter opens nothing)
  GREEN: exit 0 (t_mcux3_4_ac5 ok)
- AC-6 hint
  RED: exit 1: t_mcux3_4_ac6 TimeoutError wait_for_selector #mc-hint
  GREEN: exit 0 (t_mcux3_4_ac6 ok, 1280 and 390); t_mcux3_4_junk (range and Ctrl+A on Junk) also ok

## Fix round (review of fca5bc2)
- R1 cards resolve to files through card.dataset.group (one stamp added in app/ui/grid.js posterCard, the line `const card=h('div',{className:'poster'}); card.dataset.group=name; ...`), not by title text.
  RED: run_keys.py test_ui_keys art_window same_titles -> exit 1: t_mcux3_4_art_window AssertionError [] (Space does nothing while the card still shows the folder name); t_mcux3_4_same_titles AssertionError []
  GREEN: run_keys.py test_ui_keys -> exit 0 (13 tests)
- R2 anchor ends with every SEL.reset (page change, non-silent load, Clear, Move, Keep, Esc)
  RED: t_mcux3_4_anchor_reset AssertionError ['T03', 'T04', 'T05', 'T06', 'T07', 'T08'] (a range from the old anchor)
  GREEN: exit 0
- O4 kSwallow cleared by setTimeout; O6 kOverlay includes the open phone menu; O7 closest(KC) check before kView; O9 e.code==='KeyA'.
- Full `python tests/test_ui.py` -> exit 0 (ALL UI TESTS PASSED, 51 ok; the stale t_mcux3_1_ac4 was fixed on the batch); `python tests/test_app.py` -> exit 0.

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-4 (scratch: runner, screenshots)
