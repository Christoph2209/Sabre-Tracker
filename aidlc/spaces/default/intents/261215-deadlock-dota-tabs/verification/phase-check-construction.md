# Phase Boundary Check: end of Construction

Checked on 2026-12-26, at the end of CI Pipeline. This plan has no Operation phase, so this is the last check of the work.

## Verdict: PASS, with open items you accepted

Every Unit is built, reviewed READY and tested, and CI runs every part of the recorded check. The cross-Unit traceability check still reports eight non-functional requirements (NFR1–NFR8) as untraced. That finding was shown at the Build and Test approval, and you approved it on 2026-12-24 with the evidence listed in `construction/build-and-test/cross-unit-traceability.md`. The items below stay open as yours to do. None of them can be closed by more code in this plan.

## Checks

| Check | Result | Evidence |
|---|---|---|
| All Units built and tested | Pass | u1–u5 done and approved; 232 tests pass (`construction/build-and-test/test-results.md`) |
| Code reviews | Pass | `review-01.md` for each Unit is **READY** |
| Major review findings resolved | Pass (decided) | u4 R-01 (Turbo games): you chose "Leave them out" on 2026-12-23, so `MODE_NAMES` has no Turbo entry and the default `significant=1` is kept. u5 R-01 (old TrackerUI build): this is a file on your disk, not in git. It is still there and stays as open item 2 |
| Cross-Unit FR coverage | Pass | all 46 FRs built by at least one Unit (`cross-unit-traceability.md`) |
| Cross-Unit NFR coverage | **Fail, accepted** | NFR1–NFR8 untraced. The evidence for each is in `cross-unit-traceability.md`, and the gaps are in open item 1 |
| CI enforces the recorded check | Pass | `.github/workflows/checks.yml` runs Black, Ruff, the tests and the app import, the four parts of `verification-command.txt` (`construction/ci-pipeline/quality-gates.md`) |
| Traceability files present | Pass | `traceability.json` for each Unit, and `construction/build-and-test/cross-unit-traceability.md` |

## Open items (yours)

1. **Unmeasured NFRs:**
   - Dota 2 load time (NFR2).
   - Text contrast for every colour pair (NFR7).
   - The window and the `.exe` have never been started (NFR1, NFR8).
2. **Old build output:** delete `src/dist/TrackerUI.exe` and `src/build/TrackerUI/`. Both are still on disk. Rotate the Riot key if that file was ever shared.
3. **Manual window check:**
   1. Put `riot_api_key=<key>` in `src/.env`.
   2. Run `..\.venv\Scripts\python.exe -m sabre_tracker` from `src/`.
   3. Use the League of Legends, Deadlock and Dota 2 tabs.
   4. Then do the same with the `.exe`, with a `.env` next to it.
4. **First GitHub run:** commit, push and open a pull request into `main`. Check the green **checks** tick, including the new `App imports` step, before you press **Squash and merge** (Q1 B).
