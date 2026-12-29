# API index — flick

Install the package with `python -m pip install .` to use `flick`
(`flickr_scraper:cli`). The same module supports `python flickr_scraper.py`
from the checkout and `import flickr_scraper` from Python.
The public interface table in [README.md](README.md) documents inputs, results,
and side effects. Entry points in `flickr_scraper.py`:

| Function | Purpose |
| --- | --- |
| `cli()` | Pass process arguments to `main` and return its status for the installed command and script |
| `build_parser()` | Construct an argument parser with defaults from the environment and module constants |
| `parse_args(argv=None)` | Parse an argument list, convert the output directory to a `Path` and split the size list. With `None`, use defaults |
| `main(argv=None)` | Archive a public photostream with `--username`, `--url`, `--output-dir` and `--size-priority`. Return 0 for success or 1 for a failed or incomplete run |
| `is_retryable_flickr_error(error)` | Recognize a 429 or 5xx status in the error code or message |
| `call_with_retry(func, *args, **kwargs)` | Return an API result, retry transient Flickr errors with bounded backoff or propagate the error |
| `extract_username_from_url(url)` | Extract the Flickr username/path segment from a profile URL |
| `get_user_id(flickr, username)` | Resolve a username to a Flickr NSID through the API |
| `get_user_id_from_url_path(flickr, url_path)` | Resolve a profile URL path to an NSID |
| `extract_nsid_from_html(url)` | Extract an NSID from public profile HTML |
| `download_photo(url, filepath)` | Download one image to the archive path |
| `save_metadata(photo_info, filepath)` | Write the JSON metadata sidecar for a photo |

Implementation detail and configuration are in [../README.md](../README.md), and
archive output verification is described in [../manuscript/03_verification.md](../manuscript/03_verification.md).
