# API index — flick

Flick is an importable script (`flickr_scraper.py`), not an installed package.
The public interface table in [README.md](README.md) documents inputs, results,
and side effects. Entry points in `flickr_scraper.py`:

| Function | Purpose |
| --- | --- |
| `extract_username_from_url(url)` | Extract the Flickr username/path segment from a profile URL |
| `get_user_id(flickr, username)` | Resolve a username to a Flickr NSID through the API |
| `get_user_id_from_url_path(flickr, url_path)` | Resolve a profile URL path to an NSID |
| `extract_nsid_from_html(url)` | Extract an NSID from public profile HTML |
| `download_photo(url, filepath)` | Download one image to the archive path |
| `save_metadata(photo_info, filepath)` | Write the JSON metadata sidecar for a photo |
| `main()` | CLI: archive a public photostream with size preference and `.env` credentials |

Implementation detail and configuration are in [../README.md](../README.md), and
archive output verification is described in [../manuscript/03_verification.md](../manuscript/03_verification.md).
