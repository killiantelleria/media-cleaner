# STATUS MCA-1 (MC-UX-1)

State: done. Branch lane/MCA-1.

## TDD evidence
- RED: commit a843772 (tests first): `python tests/test_app.py` -> AssertionError at the /api/all key-set check (no "version" yet); the new seerr-requests tests were behind it.
- GREEN: after the code: `python tests/test_app.py` -> ALL TESTS PASSED (AC-1..AC-8; fake Seerr on a thread, a never-answering socket for the timeouts).

## Cleanup owed
- none (no servers or files left outside the worktree)

## Fix round (review of ecbe221)
- Title lookups now get 8 s counted after the list call, one `wait()` for all of them; unfinished ones read "TMDB <id>". Failed-count cache is one tuple swapped by assignment (no KeyError), cleared when secrets are saved; count uses pageInfo.results when present; non-dict rows skipped; any "id" present that is not an int (or digit string) gives "That request is not in the failed list".
- Contract amendment: `created` keeps Seerr's full ISO string including the zone (e.g. "2026-12-19T19:34:11.000Z"), not cut to 16 characters; the page parses it with new Date().
- Note for the screens lane: on a single retry the reply keeps its shape, but `stillFailed` counts ALL remaining failed requests, not only the one retried. Do not read it as "this request failed".

## Round 3 (product test)
- D1 an attempt that never reached Seerr writes no history row (reply still has errors:[plain text]); D2 plain-English errors via seerr_error_text; D3 test accepts an address with a path like Save; D5 `total` in /api/seerr-requests when above the 50 shown, badge refreshed from every list call and after a retry run.
