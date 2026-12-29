# Versioning and releases — flick

Use calendar versions (`YYYY.MM.DD`) for development. A planned changelog entry identifies a development version. Publish release notes and a date only when the release ships. Keep earlier tags and release identifiers unchanged.

Keep `pyproject.toml`, `flickr_scraper.__version__`, `CITATION.cff`,
`codemeta.json`, `paper.version` in `docs/manuscript/config.yaml` and
the first version heading in `CHANGELOG.md` in sync.

## Check consistency

```bash
python scripts/check_versioning.py --root .
```

## Release checklist

1. Update the version in every manifest listed above and add a dated
   Keep-a-Changelog heading under `CHANGELOG.md` (keep `## [Unreleased]`).
2. Add release notes under `docs/releases/v<version>.md`.
3. Run the test suite and `python scripts/check_versioning.py --root .`.
4. Run `python scripts/render_manuscript.py --root . --validate-only` and
   review both curated [API pages](../api/README.md) against the module.
5. Open a pull request with validation evidence. Never move or delete tags,
   never mint DOIs without maintainer authorization, and never bypass failing
   gates.
