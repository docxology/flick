# flick user guide

Flick is a Python script for archiving publicly visible photos from a Flickr
photostream. It saves image files alongside selected API metadata in JSON.

- [Setup and run](#setup-and-run)
- [Output and verification](#output-and-verification)
- [Tests](#tests)
- [Archive interfaces](api/README.md)
- [Technical manuscript and build instructions](manuscript/README.md)

## Setup and run

You need Python 3, internet access, and a [Flickr API key and secret](https://www.flickr.com/services/apps/create/).
From the repository root, create a virtual environment and install the dependencies.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Set `FLICKR_API_KEY` and `FLICKR_API_SECRET` in your shell environment or
put them in an untracked `.env` file at the repository root.

```dotenv
FLICKR_API_KEY=your_key
FLICKR_API_SECRET=your_secret
```

Choose the target account, fallback URL, output directory and size priority
with command-line options or environment variables. Defaults match the original
configuration (`daniel_friedman`,
`https://www.flickr.com/photos/daniel_friedman/`, `flickr_output`, and the
size list below).

| Option | Environment variable | Default |
| --- | --- | --- |
| `--username` | `FLICKR_TARGET_USERNAME` | `daniel_friedman` |
| `--url` | `FLICKR_TARGET_URL` | `https://www.flickr.com/photos/daniel_friedman/` |
| `--output-dir` | `FLICKR_OUTPUT_DIR` | `flickr_output` |
| `--size-priority` | `FLICKR_SIZE_PRIORITY` (comma-separated) | see below |

A username alone selects that account. A URL alone selects the photostream at
that URL. When both are configured, the script looks up the username first and
uses the URL as a fallback. The built-in target applies when neither is
configured. The output subdirectory uses the configured username, the URL's
account path, or the resolved account ID, in that order. Run
`python flickr_scraper.py --help` for the option summary, or use
`flick --username another_account` after installing the package.

```bash
python flickr_scraper.py --username another_account --output-dir archive/
# or
python flickr_scraper.py --url https://www.flickr.com/photos/another_account/ --output-dir archive/
```

The script requests up to 100 items per page and sleeps one second after each
processed item. It uses the first available size label from the priority list
`X-Large 6K`, `X-Large 5K`, `X-Large 4K`, `X-Large 3K`, `Large 2048`,
`Large 1600`, `Large`, `Original`. If none match, it uses the last returned
entry, assuming Flickr ordered the list by size. Pass `--size-priority` or set
`FLICKR_SIZE_PRIORITY` to change the preference order. The script does not
compare image dimensions.

Every Flickr API request and direct HTTP download has an explicit timeout
(`API_TIMEOUT` and `HTTP_TIMEOUT` in `flickr_scraper.py`), so a stalled
connection fails the operation instead of hanging the run.

## Output and verification

By default, files appear in `flickr_output/<TARGET_USERNAME>/` relative to the
working directory. An image and its sidecar share the stem
`<photo_id>_<sanitized_title>`. The title segment is capped at 50 characters.
The image extension comes from the download URL, with `.jpg` as the default.

Sidecars contain `id`, `title`, `description`, `tags`, `machine_tags`,
`date_taken`, `owner_name`, `views`, `media`, `latitude`, `longitude`,
`accuracy` and `flickr_url`. The size lookup adds an `available_sizes`
mapping from Flickr's labels to source URLs when the mapping can be built.
A failed size lookup or download can leave a sidecar with `download_error`
and no usable image. Tags are split on whitespace, and absent coordinates and
accuracy are stored as JSON `null`.

Transient Flickr API errors (HTTP 429 or 5xx codes) on page fetches and size
lookups are retried up to three attempts with exponential backoff (1s, then
2s). Non-retryable errors and exhausted retries on a page fetch end the run
with an incomplete summary and a nonzero exit status. Downloads check the
response `Content-Type` and reject non-`image/*` responses (for example an
HTML interstitial page) as a download failure without replacing any existing
file. A malformed listing entry is recorded in its own sidecar with a
`download_error`, counted as failed, and does not stop later entries or pages.
Failed or skipped image downloads are counted once per entry
and also result in a nonzero status. Sidecar write failures are counted
separately in the summary and also result in a nonzero status. Reruns start
at page one. A completed download replaces its matching image, while an
interrupted stream preserves the previous image and leaves no partial file
under the final name. Sidecars are written to a temporary file and atomically
replaced, so a failed or interrupted write leaves any previous sidecar
byte-for-byte intact.

Open an image and inspect its matching sidecar. For example, substitute a real
sidecar path in this command and confirm that the `id` and `flickr_url`
identify the expected photo.

```bash
python -m json.tool "flickr_output/<username>/<photo_id>_<title>_metadata.json"
```

Keep credentials and downloaded files outside commits. Sidecars can include
coordinates from the public Flickr response.

## Tests

The offline regression suite mocks the Flickr client and HTTP responses, so
it needs no credentials or network access. From the repository root:

```bash
python -m pip install -r requirements-dev.txt
python -m py_compile flickr_scraper.py
python -m pytest
```

GitHub Actions runs the same commands on pushes to `main` and pull requests.

## Repository standard

- [Documentation index](documentation-index.md) — index of standard and existing documents
- [Repository standard](repository-standard.md) — the docxology public-repository standard
- [Verification](verification.md) — reproducible commands and evidence
- Guides: [getting started](guides/getting-started.md), [testing](guides/testing.md), [manuscript rendering](guides/manuscript-rendering.md), [versioning and releases](guides/versioning-and-releases.md)

