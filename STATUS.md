# STATUS — MCUX3-4 (shift-click range and keyboard selection)
Updated: 2026-12-20 · sha: see git log

## Goal
keys.js only: anchor, shift-click range, roving tab stop over the card ticks, Arrow / Shift+Arrow / Space / Shift+Space / Ctrl+A / Enter / Esc, one-time hint (localStorage mc-hint). Done-check: tests/test_ui_keys.py green and the whole `python tests/test_ui.py` as green as the base.

## Done
- tests first: tests/test_ui_keys.py (RED captured below)

## In progress
- app/ui/keys.js

## Next step
Write keys.js, run the keys tests, then the whole suite; screenshots in scratch.

## Files touched
- tests/test_ui_keys.py (owned), app/ui/keys.js (owned). Must not touch anything else.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-4; git log --oneline -5; git status
2. Venv python: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe ; `python tests/test_ui.py` (fake server on UI_TEST_PORT 8792, no app server)
3. Known: t_mcux3_1_ac4 already fails on the base (ed94fa7), not this lane.

## TDD evidence
(filled below)

## Cleanup owed
- C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-4 (scratch: runner, screenshots)
