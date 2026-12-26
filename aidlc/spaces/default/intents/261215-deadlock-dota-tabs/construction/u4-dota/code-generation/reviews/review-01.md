## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-23
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | src/sabre_tracker/games/dota.py > fetch_matches params (`{"limit": count, "project": [...]}`) and MODE_NAMES entry 23 | OpenDota's matches call defaults to `significant=1`, which leaves out Turbo and other non-standard games. The request does not send `significant=0`, so a player who mostly plays Turbo sees few games or the "no public matches" message, which is wrong for them (FR5.1, FR5.8). MODE_NAMES still names mode 23 "Turbo", and the mode filter (FR6) can therefore never offer it. The code does what the approved plan says, so this is a plan gap. | The person decides. Either add `significant=0` to the request and a test that checks it, or record that Turbo and other non-standard games are out of scope and drop the Turbo name from MODE_NAMES. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u4-dota/code-generation/code-generation-plan.md > Step 8 | The manual window check has not been run by a person: Dota 2 as the third tab, a real public account, the mode filter, a private account, and League and Deadlock still working. The tab is not unit tested (by team rule), so the automated suite does not cover it. The saved-games banner and the no-public-matches view were only checked off-screen with sample data. | Run the manual check from `src/` before merge and tick Step 8. | New |
| R-03 | Minor | src/sabre_tracker/ui/tabs/dota_tab.py > _download_icons and src/sabre_tracker/games/dota.py > HERO_IMAGE_HOST | Hero icons come from a hard-coded Cloudflare-hosted Steam CDN address. If that host changes, every card shows no icon. Failures are handled (the card still shows the hero name), so it is not blocking. | Optional: note the host as a known external dependency in the README or code summary. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/construction/u4-dota/code-generation/code-summary.md > Not run | The 5 s load target (NFR2) has not been measured. A search makes two calls plus up to 20 icon downloads. | Time one real 20-game search during the manual check. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest tests -q | 212 passed in 1.06s | U1 to U3 suites green; the 44 new U4 tests pass. |
| black --check src/sabre_tracker tests | 40 files would be left unchanged | Clean. |
| ruff check src/sabre_tracker tests | All checks passed | Clean. |
| headless import of sabre_tracker.app | import ok | Imports with no display. |

Checked and found correct:
- The plan's Steps 1 to 7 are built as written.
- The table columns are the DotaMatch fields plus `hero` and `mode_name`.
- `won` is Radiant (slot below 128) equal to `radiant_win`. It is `None` when the result is missing, and those games stay out of the win rate and hero win rates.
- GPM, XPM and last hits are separate chart pages, one measure each, and there is no item chart.
- An empty reply raises `NoPublicMatches` with the "Expose Public Match Data" text.
- `filter_modes` is a pure frame filter, and a test checks it makes no call.
- Saved games are shown only for `ServiceUnavailable` and `ServiceDelayed`. A 404 does not fall back to them.
- Network work runs in a daemon thread and returns through `after`, and icons download off the Tk thread.
- Win and loss are shown by a "Win", "Loss" or "No result" label, by marker shape in the charts, and by W and L letters in the tile bar, so colour is not the only cue (NFR7).
- The fixtures hold no account ID, and the tests use a made-up ID.
- The tests have real assertions and use no network or display.

### Summary

Code Generation for U4 matches the approved plan, the shared contracts and the recorded check. The one issue to weigh is that the missing `significant=0` hides Turbo games, which is a plan gap for the person to decide. The manual window check is still to be done by a person.
