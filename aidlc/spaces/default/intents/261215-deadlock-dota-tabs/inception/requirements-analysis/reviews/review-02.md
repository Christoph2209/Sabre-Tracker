## Review

**Verdict:** READY
**Reviewer:** aidlc-product-lead-agent
**Date:** 2026-12-15T19:14:24Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR7.2 and FR8.1 | FR7.2 promises to show "that player's games already saved on disk" when a service is down. FR8.1 only says matches are cached per game folder, keyed by match ID. Nothing says how a player's list of games is stored, so offline the app cannot know which cached matches belong to the typed Steam ID or in what order. QA cannot write the offline test. | State what is saved per player (for example the last successful list of match IDs per Steam ID per game). Add pass/fail criteria for offline with a cache, offline with no cache, and a cache holding fewer games than requested. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR2.3 | "Digits only" accepts a 17-digit Steam64 ID or a very long number. The services take the 32-bit account ID, so a pasted Steam64 would pass validation and then search with the wrong ID. The result would be an empty or wrong tab, which FR5.8 would misreport as private data. | Define the accepted length or range and say what happens with a Steam64 ID. Either reject it with a message, or convert it and say so. Add Given/When/Then cases for both. | Unresolved |
| R-03 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > NFR2 | "With stored data" is ambiguous (cached matches or saved settings). "Normal home connection" is not measurable. | Say whether it means a warm match cache, and give a reference bandwidth or run it against recorded latency. | Unresolved |
| R-04 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR1.3 and Assumptions ("Fresh look") | "One new shared design" has no pass/fail check, and the exact design is deferred to construction. Only NFR7 is testable. | Add a checkable minimum, such as the three tabs using one shared set of tile, card and chart components, plus a named reviewer sign-off on screenshots. | Unresolved |
| R-05 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR4.3 and Assumptions (Deadlock asset source) | FR4.3 requires hero icon, name and items. The asset source is unresolved, and the fallback (IDs and placeholder icons) is only in Assumptions. A tester cannot tell whether a fallback card passes. | Move the fallback into FR4.3 as an explicit acceptance case. | Unresolved |
| R-06 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR7.4 and FR2.2 | FR7.4 does not say what happens on a 429 with no wait hint, or what the retry cap is in seconds. FR2.2 does not cover a failed write of the settings file. | Give a default wait and a maximum total wait for FR7.4. State FR2.2's behaviour when the save fails (search still runs, warning shown). | Unresolved |
| R-07 | Minor | aidlc/spaces/default/intents/261215-deadlock-dota-tabs/inception/requirements-analysis/requirements.md > FR9.3 and FR9.4 | FR9.3 says keys go in "a file next to the .exe or the user's settings". FR9.4 says only next to the .exe. These two do not agree. | Pick one location, or list both in the same order in each requirement. | Unresolved |

> R-01 Reviewer note: FR7.2 is now optional and says what is stored (the last successful game list per player per game, saved automatically). The FR7.1 message alone passes, so the offline-with-cache, no-cache and short-cache cases no longer block done.

> R-02 Reviewer note: FR2.3 still says "digits only" with no length or range, so a 17-digit Steam64 ID passes validation and searches with the wrong ID. FR5.8 would then misreport it as private data. Define the accepted length and the Steam64 behaviour (reject or convert), with Given/When/Then cases.

> R-03 Reviewer note: NFR2 still says "with stored data" and "normal home connection" without a measurable definition.

> R-04 Reviewer note: FR1.3 still has no pass/fail check for "one new shared design"; only NFR7 is testable.

> R-05 Reviewer note: The Deadlock asset-source fallback (IDs and placeholder icons) is still only in Assumptions, not an acceptance case in FR4.3.

> R-06 Reviewer note: FR7.4 still gives no default wait for a 429 without a hint and no maximum total wait. FR2.2 still does not cover a failed settings write.

> R-07 Reviewer note: FR9.3 ("next to the .exe or the user's settings") and FR9.4 ("next to the .exe") still disagree on where keys go.

### Summary

The revision handles the offline-fallback feedback cleanly. FR7.2 is marked optional, the FR7.1 message alone passes, and the new Nice to Have section matches. That removes the main offline gap (R-01). One Major remains open, the Steam ID validation in FR2.3 (R-02), and it has a clear workaround. The Minors do not block, so engineering can start. The human should weigh R-02 before approving.
