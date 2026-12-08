"""Credential-free regression coverage for Python runtime policy."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.check_runtime import check_runtime

ROOT = Path(__file__).resolve().parents[1]


def check_workflow(content: str) -> None:
    """Require every setup-python step to use the shared runtime pin."""
    jobs = yaml.safe_load(content)["jobs"]
    setups = [
        step
        for job in jobs.values()
        for step in job.get("steps", [])
        if step.get("uses", "").startswith("actions/setup-python@")
    ]
    if not setups:
        raise ValueError("Missing setup-python step")
    for step in setups:
        inputs = step.get("with", {})
        if inputs.get("python-version-file") != ".python-version" or (
            "python-version" in inputs
        ):
            raise ValueError("setup-python must use only .python-version")


class TestRuntimeCoherence(unittest.TestCase):
    def test_repository(self):
        check_runtime(ROOT, (3, 14, 2))
        for name in ("validate.yml", "release.yml"):
            check_workflow((ROOT / ".github/workflows" / name).read_text())

    def test_runtime_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = {
                ".python-version": "3.14\n",
                "pyproject.toml": (
                    '[project]\nrequires-python = ">=3.14.2,<3.15"\n'
                    'classifiers = ["Programming Language :: Python :: 3.14"]\n'
                    '[tool.ruff]\ntarget-version = "py314"\n'
                ),
                "uv.lock": 'requires-python = ">=3.14.2, <3.15"\n',
            }
            for name, content in sources.items():
                (root / name).write_text(content)
            check_runtime(root, (3, 14, 10))
            for version in ((3, 13, 9), (3, 14, 1), (3, 15, 2)):
                with self.subTest(version=version), self.assertRaises(ValueError):
                    check_runtime(root, version)
            for name, old, new in (
                (".python-version", "3.14", "3.15"),
                (".python-version", "3.14", "3.14.1"),
                ("pyproject.toml", ">=3.14.2,<3.15", ">=3.15.2,<3.16"),
                ("uv.lock", ">=3.14.2, <3.15", ">=3.15.2, <3.16"),
                ("pyproject.toml", "py314", "py315"),
                ("pyproject.toml", "Python :: 3.14", "Python :: 3.15"),
            ):
                with self.subTest(name=name, new=new):
                    (root / name).write_text(sources[name].replace(old, new))
                    with self.assertRaises(ValueError):
                        check_runtime(root, (3, 14, 10))
                    (root / name).write_text(sources[name])
            (root / ".python-version").write_text("3.14.10\n")
            check_runtime(root, (3, 14, 10))

    def test_workflow_drift(self):
        workflow = (
            "jobs:\n  tests:\n    steps:\n"
            "      - uses: actions/setup-python@v7\n"
            "        with:\n          python-version-file: .python-version\n"
        )
        check_workflow(workflow)
        for replacement in (
            'python-version: "3.15"',
            'python-version: "3.14"',
            "python-version-file: other-file",
            'python-version-file: .python-version\n          python-version: "3.15"',
        ):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                check_workflow(
                    workflow.replace(
                        "python-version-file: .python-version", replacement
                    )
                )

    def test_renovate_runtime_rules(self):
        rules = json.loads((ROOT / "renovate.json").read_text())["packageRules"]
        for manager, package, dep_type in (
            ("pyenv", "python", None),
            ("pep621", "python", "requires-python"),
            ("github-actions", "actions/python-versions", "uses-with"),
            ("github-actions", "python", "uses-with"),
        ):
            with self.subTest(manager=manager, package=package):
                matches = [
                    rule
                    for rule in rules
                    if manager in rule.get("matchManagers", [])
                    and package in rule.get("matchPackageNames", [])
                    and (
                        not rule.get("matchDepTypes")
                        or dep_type in rule["matchDepTypes"]
                    )
                ]
                self.assertEqual(len(matches), 1)
                pattern = matches[0]["allowedVersions"]
                self.assertTrue(pattern.startswith("/") and pattern.endswith("/"))
                for version in ("3.14", "3.14.2", "3.14.10"):
                    self.assertIsNotNone(re.fullmatch(pattern[1:-1], version))
                for version in ("3.13", "3.14.1", "3.15", "3.15.2", "4.0"):
                    self.assertIsNone(re.fullmatch(pattern[1:-1], version))


if __name__ == "__main__":
    unittest.main()
