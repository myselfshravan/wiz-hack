"""Packaging guards: pip and uv users get the same dependencies, and every module compiles."""

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULES = sorted([*ROOT.glob("*.py"), *ROOT.glob("tests/*.py")])


def requirements(name):
    lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith(("#", "-r "))]


def pyproject():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_pyproject_dependencies_match_requirements_txt():
    assert sorted(pyproject()["project"]["dependencies"]) == sorted(requirements("requirements.txt"))


def test_dev_group_matches_requirements_dev_txt():
    assert (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").startswith("-r requirements.txt\n")
    assert sorted(pyproject()["dependency-groups"]["dev"]) == sorted(requirements("requirements-dev.txt"))


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_module_compiles(path):
    # Covers the scripts the suite cannot import (microphone, broker SDK, .env loader).
    compile(path.read_text(encoding="utf-8"), str(path), "exec")
