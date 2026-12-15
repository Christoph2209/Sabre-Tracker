# Reverse Engineering Timestamp

## Run Record

- Date: 2026-12-15
- Commit: f59c1991c98100e5c175b4bf124a8e685cb67426
- Note: the working tree had uncommitted changes at scan time (`src/LeagueTracker.py`, `src/TrackerUI.py`, `requirements.txt`, `.gitignore`, `.gitattributes`); the artifacts describe the files as they were on disk.
- Breadth: full scan, first scan of this repo (no prior store).

## Scope of Analysis

```yaml
scope_version: 1
kind: full
intent: deadlock-dota-tabs
fingerprint: 03696095d61bca76f783562499b2e2f6e7531677
analyzed:
  paths:
    - ./
  components:
    - TrackerUI
    - LeagueTracker
    - ValorantTracker
    - PyInstaller Specs
    - Dependency Manifest
shallow:
  paths:
    - src/icon.png
    - src/favicon.ico
```
