"""Build setup checks: one spec, no bundled key, a real entry point, and the bundled icon.

The spec is read as text and parsed with ``ast``; PyInstaller is never run here.
"""

import ast
import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
PACKAGE_DIR = SRC_DIR / "sabre_tracker"
SPEC_PATH = SRC_DIR / "SabreTracker3.spec"
REQUIREMENTS = REPO_ROOT / "requirements.txt"
DEV_REQUIREMENTS = REPO_ROOT / "requirements-dev.txt"
# Folders that hold build output or installed packages, not the project's own files.
SKIPPED_DIRS = {"build", "dist", ".venv", ".git", "__pycache__", "node_modules"}
# Import names whose package on PyPI has a different name.
IMPORT_TO_PACKAGE = {"PIL": "pillow"}


def _find_specs():
    """Return every ``*.spec`` file in the repository outside the skipped folders."""
    found = []
    for folder, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS]
        found.extend(Path(folder) / name for name in files if name.endswith(".spec"))
    return found


def _analysis_call():
    """Return the ``Analysis(...)`` call node from the spec."""
    tree = ast.parse(SPEC_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Analysis":
            return node
    raise AssertionError("SabreTracker3.spec has no Analysis(...) call")


def _keyword(call, name):
    """Return the literal value of keyword argument ``name`` on ``call``."""
    for kw in call.keywords:
        if kw.arg == name:
            return ast.literal_eval(kw.value)
    raise AssertionError(f"Analysis(...) has no {name}= argument")


def _entry_scripts():
    """Return the scripts listed as the first argument of ``Analysis(...)``."""
    return ast.literal_eval(_analysis_call().args[0])


def _requirement_names(path):
    """Return the lower-case package names listed in a requirements file (``-r`` lines skipped)."""
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        names.add(re.split(r"[\s<>=!~;\[]", line, maxsplit=1)[0].lower())
    return names


def _third_party_imports():
    """Return the top-level third-party modules imported anywhere in ``sabre_tracker``."""
    modules = set()
    for path in PACKAGE_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.add(node.module.split(".")[0])
    return {m for m in modules if m not in sys.stdlib_module_names and m != "sabre_tracker"}


def test_only_one_spec_is_left():
    specs = [p.relative_to(REPO_ROOT).as_posix() for p in _find_specs()]
    assert specs == ["src/SabreTracker3.spec"]


def test_old_specs_are_gone():
    assert not (REPO_ROOT / "SabreTracker3.spec").exists()
    assert not (SRC_DIR / "TrackerUI.spec").exists()


def test_spec_bundles_no_key_file():
    datas = _keyword(_analysis_call(), "datas")
    sources = [Path(src).name.lower() for src, _dest in datas]
    assert ".env" not in sources
    assert not any(name.endswith(".env") or "key" in name for name in sources)


def test_spec_text_names_no_env_file_or_key():
    text = SPEC_PATH.read_text(encoding="utf-8").lower()
    assert ".env" not in text
    assert "riot_api_key" not in text


def test_spec_entry_script_is_the_package_main_and_exists():
    scripts = _entry_scripts()
    assert scripts == ["sabre_tracker/__main__.py"]
    assert (SRC_DIR / scripts[0]).is_file()


def test_spec_pathex_finds_the_package_from_src():
    pathex = _keyword(_analysis_call(), "pathex")
    assert "." in pathex
    assert (SRC_DIR / "sabre_tracker" / "__init__.py").is_file()


def test_spec_bundles_icon_where_the_app_looks_for_it():
    datas = _keyword(_analysis_call(), "datas")
    assert ("icon.png", "src") in datas
    assert (SRC_DIR / "icon.png").is_file()


@pytest.mark.parametrize("bad_entry", ["TrackerUI.py", "LeagueTracker.py"])
def test_spec_does_not_point_at_deleted_scripts(bad_entry):
    assert bad_entry not in _entry_scripts()
    assert not (SRC_DIR / bad_entry).exists()


@pytest.mark.parametrize("unused", ["pygsheets", "dotenv"])
def test_requirements_drop_unused_packages(unused):
    assert unused not in _requirement_names(REQUIREMENTS)


def test_requirements_keep_python_dotenv_for_the_paused_valorant_script():
    assert "python-dotenv" in _requirement_names(REQUIREMENTS)


def test_every_third_party_import_is_listed():
    imports = _third_party_imports()
    assert imports, "expected sabre_tracker to import at least one third-party package"
    needed = {IMPORT_TO_PACKAGE.get(m, m).lower() for m in imports}
    missing = needed - _requirement_names(REQUIREMENTS)
    assert not missing, f"imported but not in requirements.txt: {sorted(missing)}"


def test_pil_import_maps_to_pillow():
    assert "PIL" in _third_party_imports()
    assert "pillow" in _requirement_names(REQUIREMENTS)


def test_dev_requirements_list_the_build_and_check_tools():
    names = _requirement_names(DEV_REQUIREMENTS)
    assert {"pyinstaller", "pytest", "black", "ruff"} <= names
    assert "-r requirements.txt" in DEV_REQUIREMENTS.read_text(encoding="utf-8")
