# Testing — flick

## Main test command

```bash
python -m pytest
```

`python -m pytest` runs `tests/test_flickr_scraper.py` using crafted local data and mocked Flickr responses; CI also compiles the module and runs the compliance job.

## Additional repository gates

```bash
python -m py_compile flickr_scraper.py
```


## Repository-standard test

`tests/test_repository_standard.py` reads real tracked files and verifies the
required standard surfaces, manuscript section contract (no unresolved
placeholders), version consistency across manifests/citation/changelog, and
README/CI/docs presence. Run it with:

```bash
python -m pytest --noconftest tests/test_repository_standard.py -q
```

CI in `.github/workflows/` invokes this test in a `compliance` job alongside
version, manuscript, and API-doc checks.
