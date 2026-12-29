#!/usr/bin/env python3
"""Check the Flick release version across software and publication metadata."""

from __future__ import annotations

import argparse
import json
import re
import tomllib
from pathlib import Path

VERSION_PATTERN = re.compile(
    r"^(?:\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?|\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$"
)
_CITATION_VERSION = re.compile(r'^version:\s*["\']?([^"\'\s#]+)', re.MULTILINE)
_PACKAGE_VERSION = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
_CHANGELOG_HEADING = re.compile(r"^##\s+\[?([^\]\s]+)\]?", re.MULTILINE)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def pyproject_version(root: Path) -> str | None:
    try:
        data = tomllib.loads(_read(root / "pyproject.toml"))
    except tomllib.TOMLDecodeError:
        return None
    project = data.get("project")
    return (
        project.get("version")
        if isinstance(project, dict) and isinstance(project.get("version"), str)
        else None
    )


def paper_version(root: Path) -> str | None:
    """Read the direct version field in the manuscript's block-style paper mapping."""
    in_paper = False
    indent = None
    for line in _read(root / "docs/manuscript/config.yaml").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            in_paper = bool(re.fullmatch(r"paper:\s*(?:#.*)?", line))
            indent = None
        elif in_paper:
            width = len(line) - len(line.lstrip())
            if indent is None:
                indent = width
            if width == indent:
                match = re.fullmatch(
                    r"""version:\s*(["']?)([^"'\s#]+)\1\s*(?:#.*)?""", line.strip()
                )
                if match:
                    return match.group(2)
    return None


def codemeta_version(root: Path) -> str | None:
    try:
        data = json.loads(_read(root / "codemeta.json"))
    except json.JSONDecodeError:
        return None
    version = data.get("version") if isinstance(data, dict) else None
    return version if isinstance(version, str) else None


def package_version(root: Path) -> tuple[str | None, str | None]:
    src = root / "src"
    if not src.is_dir():
        return None, None
    for candidate in sorted(p for p in src.iterdir() if p.is_dir()):
        init = candidate / "__init__.py"
        if init.is_file():
            match = _PACKAGE_VERSION.search(_read(init))
            if match:
                return candidate.name, match.group(1)
    return None, None


def changelog_versions(root: Path) -> list[str]:
    versions: list[str] = []
    for match in _CHANGELOG_HEADING.finditer(_read(root / "CHANGELOG.md")):
        value = match.group(1).strip()
        if value.lower() != "unreleased":
            versions.append(value)
    return versions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    root = args.root.resolve()
    recorded = pyproject_version(root)
    failures: list[str] = []
    lines: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        if not ok:
            failures.append(name)

    check("versioning.pyproject", bool(recorded), f"pyproject version: {recorded!r}")
    check(
        "versioning.format",
        bool(recorded and VERSION_PATTERN.match(recorded)),
        f"version {recorded!r} should be SemVer/CalVer",
    )
    cited_match = _CITATION_VERSION.search(_read(root / "CITATION.cff"))
    cited = cited_match.group(1) if cited_match else None
    check("versioning.citation", cited == recorded, f"CITATION.cff version: {cited!r}")
    module = _PACKAGE_VERSION.search(_read(root / "flickr_scraper.py"))
    for label, field, version in (
        ("manuscript", "paper.version", paper_version(root)),
        ("codemeta", "codemeta.json version", codemeta_version(root)),
        ("module", "flickr_scraper.__version__", module.group(1) if module else None),
    ):
        check(
            f"versioning.{label}",
            version is not None and version == recorded,
            f"{field}={version!r} vs pyproject {recorded!r}",
        )
    pkg_name, pkg_ver = package_version(root)
    if pkg_name is not None:
        check(
            "versioning.package",
            pkg_ver == recorded,
            f"{pkg_name}.__version__={pkg_ver!r} vs pyproject {recorded!r}",
        )
    versions = changelog_versions(root)
    newest = versions[0] if versions else None
    check(
        "versioning.changelog.latest",
        newest == recorded,
        f"newest CHANGELOG release {newest!r} vs pyproject {recorded!r}",
    )
    for line in lines:
        print(line)
    print(f"version={recorded!r} ok={not failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
