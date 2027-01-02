# Changelog

All notable changes to `flick` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Calendar Versioning](https://calver.org/).

## [Unreleased]

### Added

- `pyproject.toml` now declares runtime dependencies, dev extras, MIT license,
  project URLs and the `flick` console script; `uv.lock` is committed.
- CLI flags and environment overrides for `--username`, `--url`,
  `--output-dir` and `--size-priority` (#25).

### Fixed

- Document how to stage the workflow diagram for the combined and individual
  HTML manuscript pages while keeping the PDF-only default.
- The version check now rejects stale manuscript, CodeMeta and module versions
  (#29). Both curated API pages cover the installed command and retry helpers,
  and the testing guide describes the compliance job (#30, #31).
- Downloaded images are rejected when the response `Content-Type` is not
  `image/*`, and transient Flickr API errors (429/5xx) on page fetches and
  size lookups are retried with bounded exponential backoff (#26).

## [2026.12.29] (planned)

### Changed

- Use calendar versions in the form `YYYY.MM.DD`, with an optional same-day revision. Earlier release identifiers remain unchanged.

## [0.1.0] - 2026-12-26

### Added

- Docxology public-repository standard surfaces: `docs/`, `docs/manuscript/`,
  `docs/api/`, `docs/guides/`, verification notes, citation metadata, tests/CI
  baseline, and version alignment.
