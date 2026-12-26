"""Runtime key file: the built ``.exe`` reads its key from the folder it sits in.

``sys.frozen`` and ``sys.executable`` are patched to point into ``tmp_path``, and a dummy
``.env`` is written there. The real ``src/.env`` is never read.
"""

import sys
from pathlib import Path

import pytest

from sabre_tracker import settings

DUMMY_KEY = "RGAPI-dummy-test-value"


@pytest.fixture
def frozen_exe(tmp_path, monkeypatch):
    """Pretend the app runs as a built ``.exe`` inside ``tmp_path``; return that folder."""
    exe_dir = tmp_path / "SabreTracker3"
    exe_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "SabreTracker3.exe"))
    return exe_dir.resolve()


def test_frozen_key_file_sits_next_to_the_exe(frozen_exe):
    assert settings.key_file_path() == frozen_exe / ".env"


def test_frozen_key_is_read_from_next_to_the_exe(frozen_exe):
    (frozen_exe / ".env").write_text(f"riot_api_key={DUMMY_KEY}\n", encoding="utf-8")
    assert settings.load_api_key(settings.RIOT_KEY_NAME) == DUMMY_KEY
    assert settings.require_api_key(settings.RIOT_KEY_NAME) == DUMMY_KEY


def test_frozen_missing_key_file_names_the_exe_folder(frozen_exe):
    with pytest.raises(settings.MissingApiKey) as err:
        settings.require_api_key(settings.RIOT_KEY_NAME)
    assert Path(err.value.path).parent == frozen_exe
    assert str(frozen_exe) in err.value.message


def test_frozen_key_file_without_the_key_is_missing(frozen_exe):
    (frozen_exe / ".env").write_text("some_other_key=abc\n", encoding="utf-8")
    assert settings.load_api_key(settings.RIOT_KEY_NAME) is None
    with pytest.raises(settings.MissingApiKey):
        settings.require_api_key(settings.RIOT_KEY_NAME)


def test_from_source_the_key_folder_is_src(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    src_dir = Path(settings.__file__).resolve().parent.parent
    assert src_dir.name == "src"
    assert settings.key_file_path() == src_dir / ".env"
