"""Repository-standard conformance tests.

These tests read real tracked files (no mocks, no network) and enforce the
docxology public-repository standard surfaces: required documentation,
manuscript file contracts, version consistency, and API/verification surfaces.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    "CITATION.cff",
    "CHANGELOG.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "pyproject.toml",
    "docs/README.md",
    "docs/documentation-index.md",
    "docs/repository-standard.md",
    "docs/verification.md",
    "docs/manuscript/README.md",
    "docs/manuscript/config.yaml",
    "docs/manuscript/references.bib",
    "docs/api/README.md",
)

PLACEHOLDER = re.compile(r"\{\{[^{}]+\}\}|<<[A-Z][A-Z0-9_]+>>")
VERSION = re.compile(
    r"^(?:\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?|\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$"
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _manuscript_files(config_text: str) -> list[str]:
    files: list[str] = []
    in_files = False
    for line in config_text.splitlines():
        if re.match(r"^files:\s*$", line):
            in_files = True
            continue
        if in_files:
            if line.startswith((" ", "\t", "-")):
                match = re.match(r"^\s*-\s*[\"']?([^\"'\s#]+)[\"']?", line)
                if match:
                    files.append(match.group(1))
                continue
            if line.strip() and not line.lstrip().startswith("#"):
                break
    return files


def _paper_version(config_text: str) -> str | None:
    in_paper = False
    for line in config_text.splitlines():
        if re.match(r"^paper:\s*$", line):
            in_paper = True
            continue
        if in_paper:
            if line and not line.startswith((" ", "\t")):
                break
            match = re.match(r"^\s+version:\s*[\"']?([^\"'\s#]+)", line)
            if match:
                return match.group(1)
    return None


def test_required_files_exist() -> None:
    missing = [
        rel
        for rel in REQUIRED_FILES
        if not (ROOT / rel).is_file() or (ROOT / rel).stat().st_size == 0
    ]
    assert not missing, f"missing required standard files: {missing}"


def test_docs_layout_and_guides() -> None:
    for rel in (
        "docs",
        "docs/manuscript",
        "docs/api",
        "docs/guides",
        "tests",
        ".github/workflows",
    ):
        assert (ROOT / rel).is_dir(), rel
    guides = sorted((ROOT / "docs/guides").glob("*.md"))
    assert len(guides) >= 2, guides


def test_readme_mentions_standard_surfaces() -> None:
    text = _read("README.md").lower()
    for token in ("docs/", "test", "license", "citation"):
        assert token in text, f"README does not mention {token!r}"


def test_manuscript_contract() -> None:
    config = _read("docs/manuscript/config.yaml")
    assert "paper:" in config
    assert "title:" in config
    assert _paper_version(config), (
        "paper.version missing from docs/manuscript/config.yaml"
    )
    files = _manuscript_files(config)
    assert files, "config.yaml files list is empty"
    base = ROOT / "docs" / "manuscript"
    for name in files:
        path = (base / name).resolve()
        assert path.is_relative_to(base.resolve()), (
            f"section escapes manuscript dir: {name}"
        )
        assert path.is_file(), f"missing section: {name}"
        assert path.stat().st_size > 0, f"empty section: {name}"
        text = path.read_text(encoding="utf-8")
        assert not PLACEHOLDER.search(text), f"unresolved placeholder in {name}"


def test_version_consistency() -> None:
    project = tomllib.loads(_read("pyproject.toml")).get("project", {})
    version = project.get("version")
    assert isinstance(version, str), version
    assert VERSION.match(version), version
    citation = re.search(
        r'^version:\s*["\']?([^"\'\s#]+)', _read("CITATION.cff"), re.MULTILINE
    )
    assert citation is not None, "CITATION.cff version missing"
    assert citation.group(1) == version, f"CITATION.cff version != {version}"
    changelog = _read("CHANGELOG.md")
    headings = [
        m.group(1)
        for m in re.finditer(r"^##\s+\[?([^\]\s]+)\]?", changelog, re.MULTILINE)
    ]
    released = [h for h in headings if h.lower() != "unreleased"]
    assert released, "CHANGELOG has no released version heading"
    assert released[0] == version, (
        f"newest CHANGELOG heading {released[:1]} != {version}"
    )
    config = _read("docs/manuscript/config.yaml")
    assert _paper_version(config) == version, "manuscript paper.version mismatch"
    assert json.loads(_read("codemeta.json"))["version"] == version
    package_json = ROOT / "package.json"
    if package_json.is_file():
        assert (
            json.loads(package_json.read_text(encoding="utf-8")).get("version")
            == version
        )
    cargo = ROOT / "Cargo.toml"
    if cargo.is_file():
        match = re.search(
            r'^version\s*=\s*"([^"]+)"', cargo.read_text(encoding="utf-8"), re.MULTILINE
        )
        assert match is not None, "Cargo workspace version missing"
        assert match.group(1) == version, "Cargo workspace version != package version"


def test_api_and_verification_surfaces() -> None:
    assert (ROOT / "docs/api/README.md").read_text(encoding="utf-8").strip()
    assert (ROOT / "docs/verification.md").read_text(encoding="utf-8").strip()
    workflow_dir = ROOT / ".github/workflows"
    workflows = list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml"))
    assert workflows, "no CI workflow"
    assert any("test" in p.read_text(encoding="utf-8").lower() for p in workflows)


@pytest.mark.parametrize(
    ("path", "label"),
    [
        ("docs/manuscript/config.yaml", "manuscript"),
        ("codemeta.json", "codemeta"),
        ("flickr_scraper.py", "module"),
    ],
)
def test_checker_rejects_version_drift(tmp_path: Path, path: str, label: str) -> None:
    for rel in (
        "pyproject.toml", "CITATION.cff", "CHANGELOG.md",
        "docs/manuscript/config.yaml", "codemeta.json", "flickr_scraper.py",
    ):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    command = [
        sys.executable, str(ROOT / "scripts/check_versioning.py"), "--root", str(tmp_path)
    ]
    subprocess.run(command, check=True)
    version = tomllib.loads(_read("pyproject.toml"))["project"]["version"]
    target = tmp_path / path
    target.write_text(_read(path).replace(version, "999.0.0"), encoding="utf-8")
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode == 1
    assert f"[FAIL] versioning.{label}:" in failed.stdout
    target.unlink()
    missing = subprocess.run(command, capture_output=True, text=True)
    assert missing.returncode == 1
    assert f"[FAIL] versioning.{label}:" in missing.stdout


def test_curated_api_covers_the_installed_command_and_public_functions() -> None:
    scripts = tomllib.loads(_read("pyproject.toml"))["project"]["scripts"]
    assert scripts["flick"] == "flickr_scraper:cli"
    functions = {
        node.name for node in ast.parse(_read("flickr_scraper.py")).body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    }
    for page in ("docs/api/index.md", "docs/api/README.md"):
        text = _read(page)
        assert "`flick`" in text and "flickr_scraper:cli" in text
        for name in functions:
            assert f"`{name}(" in text, (page, name)
