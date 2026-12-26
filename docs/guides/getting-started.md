# Getting started — flick

Python 3; install `requirements.txt` (runtime: flickrapi and dotenv handling) and `requirements-dev.txt` (pytest) as in `.github/workflows/tests.yml`. Copy `.env.example` appropriately for credentials when archiving.

## Repository layout

- `docs/` — documentation, guides, manuscript, API notes, release notes
- `tests/` — test suite
- `.github/workflows/` — continuous integration
- stack manifest: `pyproject.toml`

## First checks

```bash
python -m pytest
python scripts/check_versioning.py --root .
python scripts/render_manuscript.py --root . --validate-only
```

See [../verification.md](../verification.md) for what each command proves and
[../repository-standard.md](../repository-standard.md) for the standard.
