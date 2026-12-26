# Reverse Engineering Timestamp

## Run Record

- Date: 2026-12-26
- Commit: 609a43fe546b2a84a2ef8c9b4375569ceaad5425

This was a full rescan at Minimal depth. The code was read only; no test, build or program was run. All application code, the build spec, the configuration and the CI workflow were read in full. Some test bodies and most sample files were only skimmed; they are listed under `shallow` below.

## Scope of Analysis

```yaml
scope_version: 1
kind: full
intent: steam-name-ui
fingerprint: ce7cea6ed1f31fa2c236def0b67b1eaeea9c92a1
analyzed:
  paths:
    - ./
  components:
    - App
    - Theme
    - Format
    - DeadlockTab
    - DotaTab
    - LeagueTab
    - DeadlockData
    - DotaData
    - LeagueData
    - ApiClient
    - Settings
    - MatchCache
    - Build spec
    - Checks workflow
    - Test suite
    - ValorantTracker
shallow:
  paths:
    - tests/fixtures/
    - tests/u2/
    - tests/u3/
    - tests/u4/
```
