"""Fail early if the supported Home Assistant Python runtime drifts."""

import re
import sys
import tomllib
from pathlib import Path

SUPPORTED = (3, 14)
MINIMUM = (3, 14, 2)
REQUIRES_PYTHON = ">=3.14.2,<3.15"


def check_runtime(root: Path, version: tuple[int, ...]) -> None:
    """Check the interpreter, runtime pin, project metadata and lockfile."""
    if version[:2] != SUPPORTED or version[:3] < MINIMUM:
        raise ValueError(f"Unsupported Python interpreter: {version}")

    pin = (root / ".python-version").read_text().strip()
    if not re.fullmatch(r"3\.14(?:\.(?:[2-9]|[1-9][0-9]+))?", pin):
        raise ValueError(f"Unsupported .python-version: {pin}")

    project = tomllib.loads((root / "pyproject.toml").read_text())
    lock = tomllib.loads((root / "uv.lock").read_text())
    for name, spec in (
        ("pyproject.toml", project["project"]["requires-python"]),
        ("uv.lock", lock["requires-python"]),
    ):
        if spec.replace(" ", "") != REQUIRES_PYTHON:
            raise ValueError(f"Incompatible {name} requires-python: {spec}")

    if project["tool"]["ruff"]["target-version"] != "py314":
        raise ValueError("Ruff target-version must be py314")
    classifiers = project["project"]["classifiers"]
    if "Programming Language :: Python :: 3.14" not in classifiers:
        raise ValueError("Missing Python 3.14 classifier")


if __name__ == "__main__":
    check_runtime(Path(__file__).resolve().parents[1], tuple(sys.version_info[:3]))
