# STATUS MCA-1 (MC-UX-1)

State: done. Branch lane/MCA-1.

## TDD evidence
- RED: commit a843772 (tests first): `python tests/test_app.py` -> AssertionError at the /api/all key-set check (no "version" yet); the new seerr-requests tests were behind it.
- GREEN: after the code: `python tests/test_app.py` -> ALL TESTS PASSED (AC-1..AC-8; fake Seerr on a thread, a never-answering socket for the timeouts).

## Cleanup owed
- none (no servers or files left outside the worktree)
