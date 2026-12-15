# Intent Statement: Deadlock and Dota 2 Tabs for Sabre Tracker

## Problem Statement

- Sabre Tracker should let its user see trends in their own play across every game they play, in one app. [Q2]
- This piece of work adds a Deadlock tab first and a Dota 2 tab second. [Q1]
- The original request named a Valorant tab as the first goal, tracking the most common guns bought along with K/D/A, with Dota 2 and Deadlock later. [desc] The user has since paused Valorant, and this piece of work does not build it. [Q1] [Q8]

## Target Customer

- The user is the app's only user, running it on their own computer. [Q3]
- Friends see the app on the user's computer or in screenshots and give feedback, but do not run it themselves. [Q9] [Q10]
- Because nobody else runs the app, the new tabs may rely on setup that only the user does once on their own machine. [Q3] [Q10]

## Success Metrics

The work counts as done when all of the following hold: [Q6]

| # | Measure | Pass when | Source |
|---|---------|-----------|--------|
| 1 | Deadlock tab | Shows the user's recent Deadlock games with K/D/A per game and a trend chart, most-bought items, heroes played with win rate per hero, and souls (net worth) per game | [Q4] [Q6] |
| 2 | Dota 2 tab | Shows the user's recent Dota 2 games with K/D/A per game and a trend chart, heroes played with win rate per hero, and gold per minute, experience per minute and last hits | [Q5] [Q6] |
| 3 | Automated tests | Tests pass automatically on GitHub when the user pushes | [Q6] |
| 4 | Consistent look | Both new tabs match the League tab's look: summary tiles, match cards and charts | [Q6] |

## Initiative Trigger

- This is a learning or portfolio project. [Q7]

## Initial Scope Signal

- Workflow-selected scope: `bugfix`, run as a custom plan for this piece of work. [scope]
- In this first version: a Deadlock tab, then a Dota 2 tab. [Q1]
- Left out of this first version: Valorant (paused until later), comparing with other players or leaderboards, and live in-game tracking while a match is running. [Q8]

## Assumptions & Open Questions

- [assumption] The community Deadlock API offers per-match K/D/A, items bought, hero played and souls for a player, and OpenDota offers per-match K/D/A, hero played, gold and experience per minute and last hits; the feasibility step confirms this.
- [assumption] "Recent games" on the new tabs means the same kind of player-chosen game count the League tab offers; requirements analysis sets the exact count and limits.
