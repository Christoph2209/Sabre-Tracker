# Requirements Analysis Questions

Already settled by earlier stages (not asked again): Deadlock first, then Dota 2; Valorant paused; the stats each tab shows; Steam account ID saved once in a settings file; at most 20 Deadlock games; partial item loads counted over the games that loaded; Python/tkinter; tests with no network on GitHub; Black + Ruff; no API key ever bundled into the `.exe`.

## Q1. [Product manager] How should the three games sit in the window?

A. A row of game tabs at the top (League | Deadlock | Dota 2); each tab has its own search bar, tiles, cards and charts
B. A game picker (drop-down) in the header that swaps the whole view
C. Separate windows per game
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q2. [Product manager] How do you enter and change your saved Steam account ID?

A. The Deadlock and Dota 2 tabs show a Steam ID box filled in from the saved value; searching with a new ID saves it
B. The first time, the app asks for it once; after that it's changed only by editing the settings file
C. A small Settings button/dialog where it's entered and changed
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q3. [Product manager] How many Dota 2 games can be loaded at once? (One call loads them all, so it can be more than Deadlock's 20.)

A. Up to 100, default 10, like League
B. Up to 50, default 10
C. Up to 20, default 10, the same as Deadlock
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q4. [Product manager] Where should "win rate per hero" appear on the Deadlock and Dota 2 tabs?

A. A chart tab with a bar per hero (games played and win rate), next to the other charts
B. A small table under the summary tiles
C. Only a "Most played" tile with that hero's win rate, like League
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q5. [Product manager] Which game modes should be counted?

Deadlock has modes like ranked and unranked; Dota 2 has modes like All Pick, Turbo and custom games.

A. All modes, with the mode shown on each match card (like League's queue name)
B. Only normal and ranked matches; skip custom, bot and event modes
C. All modes, plus a filter to choose which to show
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q6. [Product manager] The League screen code has to be reorganised so the new tabs can share its tiles, cards and charts. How much may the League tab change?

A. It must look and work exactly as it does now
B. Small visual differences are fine if all three tabs end up consistent
C. It can be redesigned along with the new tabs
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q7. [Product manager] Is cleaning up the build part of this work: keep only `src/SabreTracker3.spec`, stop it bundling `.env`, and write the build steps in the README?

A. Yes, in this work
B. Only stop bundling `.env` now; the rest later
C. No, a separate piece of work
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q8. [Product manager] When a game service is down or you're offline, what should the tab do?

A. Show a clear message on that tab only; the other tabs keep working; show any games already saved on disk
B. Show a clear message on that tab only, nothing else
C. Retry for a while, then show a message
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q9. [Product manager] You said the League tab can be redesigned. What should the redesign cover?

A. Only what's needed for the three tabs to match: same tiles, cards and charts layout everywhere, League keeps its current stats
B. A above, plus League gets the new mode filter and a champion win-rate chart tab like the hero one
C. A fresh look for the whole app, designed along with the new tabs
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q10. [Product manager] Should the mode filter change the summary tiles and charts too, or only the match list?

A. Everything on the tab: tiles, cards and charts count only the chosen modes
B. Only the match cards; tiles and charts always count every mode
C. Not yet defined
D. Not applicable
X. Other (please specify)

[Answer]: A
