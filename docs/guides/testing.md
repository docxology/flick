# Testing — flick

## Main test command

```bash
python -m pytest
```

`python -m pytest` runs `tests/test_flickr_scraper.py` using crafted local data and mocked Flickr responses. CI also compiles the module and runs the compliance job.

## Additional repository gates

```bash
python -m py_compile flickr_scraper.py
```


## Repository-standard test

`tests/test_repository_standard.py` reads real tracked files and verifies the
required standard surfaces, manuscript section contract (no unresolved
placeholders), version consistency, public function coverage in the curated API pages,
and README/CI/docs presence. Run it with:

```bash
python -m pytest --noconftest tests/test_repository_standard.py -q
```

The `compliance` job in `.github/workflows/tests.yml` runs the version
checker, validates manuscript sources with PyYAML and invokes this test
file. Maintain the [API index](../api/index.md) by hand and review the
signatures and descriptions against `flickr_scraper.py`.
