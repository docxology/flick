# Verification — flick

These commands run from a clean checkout and prove the repository-standard and
repository-specific surfaces without network access (install the stack
dependencies first as described in the README or `docs/guides/getting-started.md`).

## Commands and what they prove

```bash
python -m pytest
python scripts/check_versioning.py --root .
python scripts/render_manuscript.py --root . --validate-only
# API docs are curated in docs/api/index.md
python -m pytest --noconftest tests/test_repository_standard.py -q
```

| Surface | Verified by |
| --- | --- |
| Repository tests | `python -m pytest` |
| python -m py_compile flickr_scraper.py | Additional repository gate (see `docs/guides/testing.md`) |
| Versioning | `python scripts/check_versioning.py --root .` — version matches `pyproject.toml`, `CITATION.cff`, `CHANGELOG.md`, manuscript `paper.version`, and package/workspace manifests where present |
| Manuscript sources | `python scripts/render_manuscript.py --root . --validate-only` — listed sections exist, are non-empty, and contain no unresolved `{{token}}`/`<<TOKEN>>` placeholders |
| Rendered manuscript check (optional offline render) | `python scripts/render_manuscript.py --root . --formats md,html` then `python scripts/render_manuscript.py --root . --check` — outputs match `output/manuscript/render_manifest.json` digests |
| API docs | `docs/api/README.md` and `docs/api/index.md` describe the interfaces and link real sources |
| Repository-standard tests | `python -m pytest --noconftest tests/test_repository_standard.py -q` — required files, docs layout, README surfaces, manuscript contract, version alignment, and CI workflow presence |
| External compliance audit | `python scripts/check_compliance.py --root <repo>` from `docxology/template_docxology_public` — all required checks of the docxology public-repository standard |

`python -m pytest` runs `tests/test_flickr_scraper.py` using crafted local data and mocked Flickr responses; CI also compiles the module and runs the compliance job.

CI runs the commands above in `.github/workflows/`.

## Expected results

Version 0.1.0 is consistent across `pyproject.toml`, `CITATION.cff`, `docs/manuscript/config.yaml`, and `CHANGELOG.md`. The manuscript validator reports all checks passing;
the repository-standard tests pass; the repository's own test suite passes as
recorded in its CI or local run. Do not hand-edit generated artifacts such as
`docs/api/index.md` or `output/manuscript/render_manifest.json`.
