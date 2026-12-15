# Discovered Rules: Sabre Tracker

> Hard constraints stated by the developer in the practices-discovery interview
> (Q9 A: "Yes, a hard rule: keys are read from a file next to the `.exe` or the
> user's own settings, never bundled").

## Mandated

- ALWAYS read API keys at runtime from a file next to the `.exe` or from the user's own settings.

## Forbidden

- NEVER bundle an API key or `.env` file into the `.exe`, and NEVER commit one to git.
