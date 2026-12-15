# Intent Capture Questions

## Sources

- [desc] Initial description: "I want to add a valorant tab and keep track of the most common guns bought in games along with K/D/A. On top of that I want to try and add a Dota 2 tab but that is for later, along with a Deadlock tab"
- [scope] Workflow-selected scope: `bugfix`.

## Q1. [Product owner] Which games does this piece of work build, and in what order?

Your first message asked for Valorant first, but you later asked to stop working on Valorant and focus on Deadlock, then Dota 2. This settles which tabs get built now.

A. Deadlock tab first, then Dota 2; Valorant is paused for now
B. Valorant, then Deadlock, then Dota 2
C. Deadlock only; Dota 2 and Valorant later
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q2. [Product owner] What problem should the new tabs solve for you?

This shapes which stats matter most on each tab.

A. See trends in my own play across every game I play, in one app
B. Find out which items and heroes win me more games
C. Compare my stats with friends
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q3. [Product owner] Who will use the app?

This decides how much setup a user can be expected to do (for example getting their own API key or finding their Steam ID).

A. Just me, on my own computer
B. Me and a few friends I share the .exe with
C. Anyone who finds it on GitHub
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q4. [Product owner] What should the Deadlock tab show? (select all that apply)

The League tab shows summary tiles, a card per match, and charts. These are the Deadlock stats the community Deadlock API is expected to offer.

A. K/D/A per game, with a trend chart
B. Most-bought items
C. Heroes played, with win rate per hero
D. Souls (net worth) per game
X. Other (please specify)

[Answer]: A, B, C, D

## Q5. [Product owner] What should the Dota 2 tab show? (select all that apply)

These are the Dota 2 stats OpenDota is expected to offer.

A. K/D/A per game, with a trend chart
B. Most-bought items
C. Heroes played, with win rate per hero
D. Gold and experience per minute, and last hits
X. Other (please specify)

[Answer]: A, C, D

## Q6. [Product owner] What would make this work count as done?

A. Both tabs show my last games with the stats I picked, in the app I run
B. A, plus the tests pass automatically on GitHub when I push
C. B, plus the new tabs match the League tab's look (tiles, cards, charts)
D. Not yet defined
X. Other (please specify)

[Answer]: C

## Q7. [Product owner] Why are you adding these games now?

A. I play them and want my games tracked like League
B. It's a learning or portfolio project
C. Both A and B
D. Not identified
X. Other (please specify)

[Answer]: B

## Q8. [Product owner] What should this first version leave out? (select all that apply)

A. Valorant (paused until later)
B. Comparing with other players or leaderboards
C. Live, in-game tracking while a match is running
D. None
X. Other (please specify)

[Answer]: A, B, C

## Q9. [Product owner] Does anyone else decide on this app or need updates on it?

A. No, only me
B. Friends who test it give feedback, but I decide
C. A teacher, class or mentor reviews it
D. Not applicable
X. Other (please specify)

[Answer]: B

## Q10. [Product owner] Do the friends who test it run the app themselves?

You said only you use the app (Q3: just me, on my own computer), but also that friends test it and give feedback (Q9). If they run it themselves, they need to enter their own Steam ID and possibly their own API keys, so setup has to be simple.

A. No, they see it on my computer or in screenshots
B. Yes, on their computers, and I help them set it up
C. Yes, on their computers, and they should be able to set it up alone
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Assumption Confirmation

The intent statement and stakeholder map keep these as assumptions:

- The community Deadlock API offers per-match K/D/A, items bought, hero played and souls for a player, and OpenDota offers per-match K/D/A, hero played, gold and experience per minute and last hits; the feasibility step confirms this.
- "Recent games" on the new tabs means the same kind of player-chosen game count the League tab offers; requirements analysis sets the exact count and limits.
- Friends' feedback is informal, with no reporting cadence and no sign-off step; the developer alone approves each stage.

A. Accept assumptions
B. Convert to follow-up questions

[Answer]: A. Accept assumptions
