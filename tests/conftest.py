"""Shared pytest fixtures: a temporary app data folder and saved sample responses."""

import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def tmp_appdata(tmp_path, monkeypatch):
    """Point the app data folder at a temporary folder, so the real one is never touched."""
    monkeypatch.setenv("SABRE_TRACKER_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def load_fixture():
    """Return a helper that reads a saved sample response from ``tests/fixtures/``."""

    def _load(name):
        with open(FIXTURES_DIR / name, encoding="utf-8") as f:
            return json.load(f)

    return _load
