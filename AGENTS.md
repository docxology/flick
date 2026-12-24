# AGENTS.md — flick

`flickr_scraper.py` is the single program module. Its dependencies are listed
in `requirements.txt`; the offline regression suite uses `pytest` from
`requirements-dev.txt`. CI runs the suite in GitHub Actions.

- [User guide](docs/README.md) documents setup, run configuration, tests, and
  outputs.
- [Manuscript guide](docs/manuscript/README.md) documents the canonical
  manuscript source and render workflow.

Never commit credentials or `flickr_output/`. Check changes to pagination,
size selection, filenames, or the sidecar schema against the implementation
and exercise the relevant path when modifying it.
