# STATUS — MCUX3-6 (Filters popover and sort menu)
Updated: 2026-12-20 · sha: see `git log -1` (this file is committed with the work)

## Goal
Wireframe 1b: a Filters button and a sort menu at the right of the page head, the Filters popover in #popover (bottom sheet under 760 px:
Show, Select by what is wrong, live footer, Reset, Done), `viewGroups()` = search + Show + sort. The old category chips are gone.
Done-check: `python tests/test_ui.py` (venv python), AC-1..AC-5 of ticket MCUX3-6.

## Done
- tests/test_ui_filters.py: t_mcux3_6_ac1..ac5, committed red first
- app/ui/filters.js, app/ui/filters.css: viewGroups (Show + sort), Filters button, sort listbox, popover, Esc/Tab/outside click, footer from picks()

## In progress
nothing

## Next step
Conductor: apply `scratch keys-fixture-patch.diff` (one line in tests/test_ui_keys.py `page()`: `p.evaluate("fSort='name'; render()")`), see the report. Then merge.

## Files touched
- app/ui/filters.js, app/ui/filters.css, tests/test_ui_filters.py (owned)
- Not touched: everything else (ui.html keeps #filters under #banner; filters.js moves that node into .phead at load)

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-6; git log --oneline -5; git status
2. C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py (fake server on 8792, no other server)
3. Trap: the default sort (Safe junk first) puts Review-only titles last; tests in test_ui_keys.py written for name order fail until their fixture sets the name sort.

## TDD evidence
- AC-1 dialog, categories and counts, risky style, Esc / Done / outside click, focus back
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_ac1 AssertionError the old category chips are gone
  GREEN: python scratch/run_one.py test_ui_filters -> exit 0 (also inside python tests/test_ui.py)
- AC-2 kind tick selects that kind only, footer matches the bar
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_ac2 TimeoutError Locator.click (no popover yet)
  GREEN: python scratch/run_one.py test_ui_filters -> exit 0
- AC-3 Show, strip and Select all follow the view, Reset keeps the selection
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_ac3 TimeoutError Locator.click
  GREEN: python scratch/run_one.py test_ui_filters -> exit 0
- AC-4 three sorts, kept across TV and Movies, viewGroups order
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_ac4 AssertionError ['Alpha', 'Beta', 'Delta', 'Echo', 'Foxtrot', 'Gamma']
  GREEN: python scratch/run_one.py test_ui_filters -> exit 0
- AC-5 390 bottom sheet, 44 px, no sideways scroll, no chips
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_ac5 AssertionError ([], [])
  GREEN: python scratch/run_one.py test_ui_filters -> exit 0
(scratch/run_one.py = C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-6/run_one.py: runs one test module on the same fake server and Chromium as tests/test_ui.py)

- Fix round (review of 1ed0ddc): R1 'choose' class toggled on every fRow call; O1 one Intl.Collator; O4 hidden-picks, numeric and tie tests; O5 popover re-placed on scroll; O6 #popover.append
  RED: python scratch/run_one.py test_ui_filters -> exit 1: t_mcux3_6_risk_follows_settings AssertionError Extras; t_mcux3_6_scroll_follows_button AssertionError 68; t_mcux3_6_popover_keeps_siblings red with the old replaceChildren
  GREEN: python tests/test_ui.py -> exit 0

## Deviations
- AC-1 says focus on the dialog's first control. Conductor decision (2026-12-20): focus starts on the active Show choice (better dialog practice) instead of Reset, which is first in DOM order. The test comment says so.
- `.sr` (visually hidden) is defined in filters.css; base.css is not ours, so it stays here (a global class: move it to base.css when that file is next touched).

## Cleanup owed
C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-6 (run_one.py, shots.py, shots/, keys-fixture-patch.diff); worktree C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-6 (conductor removes). No server or browser left running.
