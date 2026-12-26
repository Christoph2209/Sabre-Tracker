# Requirements: Steam name search and a livelier look

## Intent analysis

The request, word for word: "is there any why we dont need to put in the stteamID and just check the steam name? also is there a way to make the UI more exciting than just black squares?"

Two goals:

1. Find yourself or a friend in the Deadlock and Dota 2 tabs by the name you know, not a number you have to look up.
2. Make the app enjoyable to look at, with each game having its own character.

Sources: [Q1] to [Q4] are the answers in `requirements-analysis-questions.md`; [desc] is the request above; [code] is the code knowledge base in `aidlc/spaces/default/codekb/Sabre-Tracker/`.

## Functional requirements

### FR1. Find a player by Steam name (Deadlock and Dota 2) [desc, Q1]

- **FR1.1** One search box accepts a Steam name, a friend code (account ID) or a 17-digit Steam ID. Its label and hint say so.
- **FR1.2** Text made only of digits (ignoring spaces) is treated as an ID and works as it does today, with no list. Any other text is treated as a name.
- **FR1.3** A name search asks the tab's own game service: Deadlock's player search in the Deadlock tab, OpenDota's in the Dota 2 tab.
- **FR1.4** A name search always shows a list of the players found, even when there is only one. Each row shows the profile picture and name, plus the account ID and any recent-activity detail the service gives, so people with the same name can be told apart. The list shows at most 20 players, in the service's order.
- **FR1.5** Clicking a row, or choosing it with the arrow keys and Enter, loads that player's games. Escape or a Cancel button closes the list and leaves the current results as they were.
- **FR1.6** The app remembers the chosen player's ID and name. The next time it starts, both Steam tabs have that player filled in, and pressing Search loads them without showing the list again. Editing the box starts a new search.
- **FR1.7** Settings files saved by the current version, which hold only an ID, still work.

### FR2. When a name search does not work [Q1, code]

- **FR2.1** No match: say that no player was found with that name and suggest checking the spelling or using the friend code.
- **FR2.2** Service down, busy or too slow: say so and suggest using the friend code, which can still show saved games.
- **FR2.3** A profile picture that cannot be loaded shows a placeholder; the row still works.
- **FR2.4** An empty box shows a message and sends no request.

### FR3. Game themes [desc, Q2]

- **FR3.1** Each tab has its own colour set (page, card, accent, header gradient): gold and navy for League, amber and teal for Deadlock, deep red for Dota 2.
- **FR3.2** Each tab has a gradient header in its colours.
- **FR3.3** Tiles, match cards, buttons and the search box have rounded corners.
- **FR3.4** Charts use the colours of the tab they are in.
- **FR3.5** Missing icons and League's empty item slots use a themed, rounded placeholder instead of a dark square.

### FR4. Player banner [Q3]

- **FR4.1** After a search, a banner shows the player's name and current streak, for example "3 wins in a row". The streak counts back from the newest loaded game that has a result.
- **FR4.2** The Steam tabs also show the profile picture. When the player was loaded by ID and no name or picture is known, the banner shows the account ID and a placeholder.
- **FR4.3** League shows the Riot ID and streak, with no profile picture.
- **FR4.4** The streak follows the mode checkboxes in the Steam tabs.

### FR5. Match cards [Q3]

- **FR5.1** Hero or champion art on match cards is larger than today (44 x 44 in Deadlock and League, 64 x 36 in Dota 2) and keeps its proportions.
- **FR5.2** Each card has a green glow for a win and red for a loss. A game with no result has a neutral edge.

### FR6. Movement [Q3]

- **FR6.1** Match cards and buttons change visibly while the pointer is over them, and go back when it leaves.
- **FR6.2** The numbers on the summary tiles count up to their final value within 1 second of the results appearing.
- **FR6.3** An animated loading indicator shows while a search is running, and stops when it succeeds or fails.

### FR7. Bug fixes [Q4]

- **FR7.1** After a failed search, the previous player's name is not shown as if it belonged to the new search (all three tabs).
- **FR7.2** A Steam ID is saved only after a search for it succeeds, so a mistyped ID never replaces a good saved one.
- **FR7.3** The mouse wheel scrolls the match list whenever the pointer is over the list, including after it crosses the gap beside the scrollbar (all three tabs).

## Non-functional requirements

- **NFR1** The window stays responsive: name searches and picture downloads never run on the window's main thread, and each request has a time limit.
- **NFR2** Readability: normal text has a contrast of at least 4.5:1 against its background in every theme, and win or loss is always shown by a label as well as a colour.
- **NFR3** Existing behaviour is kept: the current test suite passes, apart from tests whose expected wording or colours this document changes on purpose.
- **NFR4** New non-window code (name search, reading results, streaks, saved player) has tests that use saved sample replies, no network and no display.
- **NFR5** Privacy: a typed name goes only to that tab's game service, and only when Search is pressed. The README says so.

## Constraints

- Windows desktop app in Python and tkinter, built with `src/SabreTracker3.spec`. No change of UI toolkit.
- No API key for the Steam name search. No key or `.env` file is ever bundled or committed.
- Black and Ruff pass; the app can still be imported on GitHub's Linux machine with no display.
- The work gets its own branch and reaches `main` by pull request.

## Assumptions

- Text made only of digits is an ID. Someone whose Steam name is all digits has to be found by friend code.
- Both name searches keep working without a key. Checked on 2026-12-26 with one request each; their request limits were not checked.
- A service may not know every Steam player, for example one who has never played that game. The friend code stays as the way round this.
- The exact colour values are chosen while building, within FR3.1 and NFR2.

## Out of scope

- Suggestions while typing, a light theme and a theme switcher.
- Friends lists, favourites or several saved players.
- A profile picture for League.
- The two other bugs found while reading the code: some dropped connections skipping the saved games, and old charts rarely staying on screen.
- The old Google key in git history. It must be revoked in Google Cloud, which no code change can do.

## Open questions

None.
