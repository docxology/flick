# Verification — flick

Install the dependencies listed in [Getting started](guides/getting-started.md)
and PyYAML for the manuscript validator. Then run these checks offline from
the repository root.

## Commands and what they prove

```bash
python -m pytest
python scripts/check_versioning.py --root .
python scripts/render_manuscript.py --root . --validate-only
python -m pytest --noconftest tests/test_repository_standard.py -q
```

| Surface | Verified by |
| --- | --- |
| Repository tests | `python -m pytest` |
| python -m py_compile flickr_scraper.py | Additional repository gate (see `docs/guides/testing.md`) |
| Versioning | `python scripts/check_versioning.py --root .` — compare `pyproject.toml` with `CITATION.cff`, the newest released `CHANGELOG.md` heading, manuscript `paper.version`, `codemeta.json` and `flickr_scraper.__version__` |
| Manuscript sources | `python scripts/render_manuscript.py --root . --validate-only` — listed sections exist, are non-empty, and contain no unresolved `{{token}}`/`<<TOKEN>>` placeholders |
| Rendered manuscript check (optional offline render) | `python scripts/render_manuscript.py --root . --formats md,html` then `python scripts/render_manuscript.py --root . --check` — outputs match `output/manuscript/render_manifest.json` digests |
| API docs | The repository-standard tests check that both curated pages list the console command and public function names. Review signatures and behavior manually |
| Repository-standard tests | `python -m pytest --noconftest tests/test_repository_standard.py -q` — required files, docs layout, README surfaces, manuscript contract, version alignment, and CI workflow presence |
| External compliance audit | `python scripts/check_compliance.py --root <repo>` from `docxology/template_docxology_public` — all required checks of the docxology public-repository standard |

`python -m pytest` runs `tests/test_flickr_scraper.py` using crafted local data and mocked Flickr responses. CI also compiles the module and runs the compliance job.

The `compliance` job in `.github/workflows/tests.yml` runs the version check,
manuscript validation and repository-standard tests. Rendering and the
external compliance audit are separate local checks.

## Expected results

The version checker reports `ok=True`, manuscript validation passes and
both test runs succeed. Edit `docs/api/README.md` and `docs/api/index.md`
alongside interface changes. Regenerate `output/manuscript/render_manifest.json`
with the render command whenever rendered content changes.
