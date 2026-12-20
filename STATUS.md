# STATUS — MCUX3-2 (left menu: full, rail, phone off-canvas, top search bar)
Updated: 2026-12-20 · sha: see git log

## Goal
Implement ticket MCUX3-2 (FR-7, FR-17): menu with icons, counts, Requests badge, disk meter and version at the foot, 72 px rail (localStorage `mc-menu`),
phone off-canvas panel behind `#menubtn`, full-width search bar above the title on TV, Movies, Junk; `--menu-w` on :root. Done-check: `python tests/test_ui.py`.

## Done
- tests first: t_mcux3_2_ac1..ac6 and a replacement t_r3_menu in tests/test_ui_menu.py (5ba0df4, red)
- app/ui.html (#mtop with #menubtn + search above the title, #navscrim), app/ui/shell.js, app/ui/shell.css (green)

## In progress
nothing.

## Next step
Conductor: merge; update or retire the two R0-only guards listed under "How to resume" (they cannot stay green once R1 rewrites renderNav).

## Files touched
- app/ui.html, app/ui/shell.js, app/ui/shell.css, tests/test_ui_menu.py (owned). Nothing else.

## How to resume
1. cd C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/lanes/MCUX3-2; git log --oneline -5
2. UI_TEST_PORT=8795 C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCB-1/pw/Scripts/python.exe tests/test_ui.py
3. Known red, expected, not in my files: `t_mcux3_1_ac4` in tests/test_ui_prefactor.py (snapshot of the 1.1.1 #nav and #sub HTML) and the move test at tests/test_app.py:238-249 (every 1.1.1 ui.js line must still exist). Both guard R0 only.
   Trap: tests/uifake.py open_page waits for a VISIBLE `#nav .nav`, so the closed phone panel is off screen via transform + `inert`, not visibility:hidden.

## TDD evidence
- AC-1 menu items, counts, badge, foot, version
  RED: UI_TEST_PORT=8795 python tests/test_ui.py -> exit 1: t_mcux3_2_ac1 AssertionError at `foot = p.locator("#nav .foot"); assert foot.is_visible()...`
  GREEN: same command -> t_mcux3_2_ac1 ok
- AC-2 rail 72 px, remembered, --menu-w
  RED: exit 1: t_mcux3_2_ac2 AssertionError ({'x': 0, 'y': 84, 'width': 248, ...}, '')  (no --menu-w)
  GREEN: t_mcux3_2_ac2 ok
- AC-3 phone off-canvas
  RED: exit 1: t_mcux3_2_ac3 AssertionError ('menu is off screen', {'x': 0, 'width': 390 ...})
  GREEN: t_mcux3_2_ac3 ok
- AC-4 search above the title, full width, absent elsewhere
  RED: exit 1: t_mcux3_2_ac4 AssertionError (1280, 'TV shows', 'the search is above the title', ...)
  GREEN: t_mcux3_2_ac4 ok
- AC-5 Update Plex next to the title
  RED: none (t_mcux3_2_ac5 and t_ac1 already passed on the unchanged layout: behaviour kept, test added as a guard)
  GREEN: t_mcux3_2_ac5 ok, t_ac1 ok
- AC-6 contrast AA light and dark
  RED: exit 1: t_mcux3_2_ac6 AssertionError ('light', 'expanded', [['3', 3], ['1', 3.38], ['1', 3.38]])  (counts used --subtle)
  GREEN: t_mcux3_2_ac6 ok
- t_r3_menu (replaced): RED AssertionError "the strip fade is gone"; GREEN ok

## Cleanup owed
Scratch: C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-2 (screenshots, debug script) and C:/Users/Killian/.claude/jobs/fc9abbb3/tmp/mc/scratch-MCUX3-2-dbg.py. No servers left running.

## Fix round (review of eabce81)
- RED (commit after merge of batch/MC-UX-3): t_mcux3_2_ac3 AssertionError ('Tab from the last item wraps to the first', 'menubtn'); t_mcux3_2_ac7 AssertionError (--kbar-h ignored: nav y 52, not 80)
- GREEN: focus list filtered to rendered buttons; main inert + aria-hidden and body overflow hidden while the panel is open; --kbar-h (fallback 52px); scrim literal fallback. tests/test_ui.py: only t_mcux3_1_ac4 (R0 nav snapshot) fails; tests/test_app.py: ALL TESTS PASSED.
