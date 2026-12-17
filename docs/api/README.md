# Flick archive interfaces

Flick is an importable script rather than an installed package or service.
The entry point and helpers live in
[`flickr_scraper.py`](../../flickr_scraper.py). The
[setup guide](../README.md#setup-and-run) documents credentials, target
configuration and commands.

| Interface | Inputs, results and effects |
| --- | --- |
| `python flickr_scraper.py` / `main()` | Uses the configured username, fallback photostream URL and Flickr credentials. Queries public photo listings and photo sizes, writes images and JSON sidecars, and prints a summary. Returns 1 for configuration or account lookup failure, incomplete pagination, or failed or skipped downloads. Sidecar I/O errors are printed separately and do not affect that return code by themselves. |
| `extract_username_from_url(url)` | Extracts the first segment after `flickr.com/photos/` in the supplied string or returns `None`. It makes no request. |
| `get_user_id(flickr, username)` | Calls the Flickr client's `people.findByUsername` method and returns the NSID or `None` after a logged lookup error. |
| `get_user_id_from_url_path(flickr, url_path)` | Tries the path segment as an NSID with `people.getInfo`, then falls back to a username lookup. Returns an NSID or `None`. |
| `extract_nsid_from_html(url)` | Retrieves the fallback public page and searches the response for an identifier. Returns the candidate string or `None`. The main routine checks a candidate from HTML through `people.getInfo` before using it. |
| `download_photo(url, filepath)` | Streams the image into a temporary file in an existing destination directory. A successful transfer replaces the final path. Returns `True` on success and `False` for handled network or file I/O errors. |
| `save_metadata(photo_info, filepath)` | Writes the supplied JSON-serializable object as UTF-8 JSON and overwrites an existing file at that path. Returns `True` on success or `False` for a handled file I/O error. |

Import loads environment settings through `python-dotenv`. Run the archive
explicitly to make network requests and write files. Treat API credentials as
local configuration. Review the [sidecar schema](../README.md#output-and-verification),
including optional public location fields, before sharing any downloaded data.
The [manuscript](../manuscript/README.md) can be rendered offline with the
prepared Template runtime and its checked-in diagram.
