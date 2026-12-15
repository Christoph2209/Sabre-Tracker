# Feasibility Questions

What I checked live on 2026-12-15 before writing these:

- **Dota 2 (OpenDota)**: one call to `api.opendota.com/api/players/{id}/matches` returned K/D/A, hero, gold per minute, experience per minute and last hits for each match. The free tier's response headers showed a per-minute and a per-day request allowance.
- **Deadlock (community Deadlock API)**: `api.deadlock-api.com/v1/players/{account_id}/match-history` returns K/D/A, hero, net worth (souls), match result, duration and start time for each match in one call. Items bought are only in each match's details (`/v1/matches/{match_id}/metadata`), so that needs one extra call per match. Details are served at 100 requests per 10 seconds when stored, and only 2 per hour per IP when they must be fetched fresh from Steam.
- **Deadlock names and icons**: the Deadlock assets service (`assets.deadlock-api.com`) did not resolve from this computer, so where hero and item names and icons come from is still open.

## Q1. [Architect] How should you tell the app which player to look up for Deadlock and Dota 2?

Both services identify players by Steam account ID (a number), not by the name you see in game.

A. Type my Steam account ID into the tab each time, like the Riot ID on the League tab
B. Save my Steam account ID once in a settings file, so the tabs load me straight away
C. Search by Steam name and pick from the results
D. Not yet defined
X. Other (please specify)

[Answer]: B

## Q2. [Architect] Is "Expose Public Match Data" turned on in your Dota 2 settings?

OpenDota only sees matches for accounts that share their match data. Without it the Dota 2 tab shows nothing.

A. Yes, it's on
B. No, but I'll turn it on
C. I don't know; I'll check
D. Not applicable
X. Other (please specify)

[Answer]: D

## Q3. [Architect] How many games should the Deadlock tab load at most?

Most-bought items need one extra call per match. Stored matches load fast; very recent matches the service has not stored yet can be limited to 2 per hour.

A. Up to 20 games
B. Up to 50 games
C. Same as League: up to 100 games
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q4. [Architect] If item details can't be loaded for some Deadlock games, what should the tab do?

A. Show the games anyway, and count most-bought items only over the games that loaded, saying how many
B. Wait and retry until every game has item details
C. Leave items out of that game's card and say they're missing
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q5. [Architect] Should the new tabs stay in Python and tkinter, like the rest of the app?

A. Yes, same language and window as the League tab
B. No, I want to move to something else
C. Not yet defined
D. Not applicable
X. Other (please specify)

[Answer]: A

## Q6. [Architect] Can the app use services that need an account or an API key, or free and keyless only?

The Deadlock and Dota 2 services both work without a key. Keys raise their limits.

A. Free and keyless only
B. Free keys are fine if they help
C. Paying is fine if needed
D. Not yet defined
X. Other (please specify)

[Answer]: B

## Q7. [Architect] Is there a deadline or anything that would block this work?

A. No deadline, no blockers
B. A deadline (please say when)
C. Something could block it (please say what)
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q8. [Architect] You answered "Not applicable" to the Dota 2 match-data question. Which of these fits?

The Dota 2 tab is in this work, so it needs some account whose matches OpenDota can see.

A. I don't play Dota 2 much; test the tab with a public account's matches for now
B. I play Dota 2; I'll make sure my match data is public
C. Drop the Dota 2 tab from this work
D. Not yet defined
X. Other (please specify)

[Answer]: A
