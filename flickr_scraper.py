import argparse
import flickrapi
import os
import json
import requests
import tempfile
import time
import re
import sys
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# --- Configuration ---
# API keys are read from the environment (.env file or the process env)
API_KEY = os.getenv('FLICKR_API_KEY')
API_SECRET = os.getenv('FLICKR_API_SECRET')

TARGET_USERNAME = 'daniel_friedman'
# Photostream URL, used as a fallback source for the user ID
TARGET_URL = 'https://www.flickr.com/photos/daniel_friedman/'
OUTPUT_DIR = Path('flickr_output')
SIZE_PRIORITY = [
    'X-Large 6K',
    'X-Large 5K',
    'X-Large 4K',
    'X-Large 3K',
    'Large 2048',
    'Large 1600',
    'Large',
    'Original',
]
API_TIMEOUT = 30 # Seconds before a Flickr API request times out
HTTP_TIMEOUT = (10, 60) # Connect and read timeouts in seconds for direct HTTP requests
RETRY_ATTEMPTS = 3 # Attempts for transient Flickr errors (429/5xx)
RETRY_BASE_DELAY = 1.0 # Base seconds for exponential backoff between retries

__version__ = '2026.12.29'

# --- Helper Functions ---
def extract_username_from_url(url):
    """Extract the username from a Flickr URL"""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ''
    except ValueError:
        return None
    if host != 'flickr.com' and not host.endswith('.flickr.com'):
        return None
    match = re.match(r'/photos/([^/\\<>:"|?*\x00-\x1f]+)(?:/|$)', parsed.path)
    if match and not match[1].endswith(('.', ' ')):
        return match[1]
    return None

def get_user_id(flickr, username):
    """Get the Flickr user ID for a given username."""
    try:
        print(f"Looking up user: {username}")
        user = flickr.people.findByUsername(username=username)
        nsid = user['user']['nsid']
        print(f"Found user {username} with ID: {nsid}")
        return nsid
    except Exception as e:
        print(f"Error: {e}")
        return None

def get_user_id_from_url_path(flickr, url_path):
    """Try using the URL path component as the NSID or lookup."""
    try:
        # First try if the path is directly a valid NSID
        try:
            print(f"Trying URL path as NSID: {url_path}")
            user_info = flickr.people.getInfo(user_id=url_path)
            if user_info:
                nsid = user_info['person']['nsid']
                print(f"URL path is a valid NSID: {nsid}")
                return nsid
        except Exception as e:
            print(f"URL path is not directly a valid NSID: {e}")
        
        # Try looking up as username
        try:
            return get_user_id(flickr, url_path)
        except Exception as e:
            print(f"Could not find user with URL path as username: {e}")
            
        return None
    except Exception as e:
        print(f"Error trying URL path methods: {e}")
        return None

def extract_nsid_from_html(url):
    """Extract NSID from the HTML content of a Flickr page."""
    try:
        print(f"Trying to extract NSID from HTML of {url}")
        response = requests.get(url, timeout=HTTP_TIMEOUT)
        if response.status_code == 200:
            # Look for pattern like "nsid":"NSID" in the HTML - this is more reliable
            nsid_pattern = r'"nsid":"([^"]+)"'
            matches = re.findall(nsid_pattern, response.text)
            if matches:
                for potential_nsid in matches:
                    if re.fullmatch(r'[0-9]+@N[0-9]+', potential_nsid):
                        print(f"Found potential NSID in HTML: {potential_nsid}")
                        return potential_nsid
            
            # Fall back to older patterns
            nsid_pattern = r'"owner":"([^"]+)"'
            matches = re.findall(nsid_pattern, response.text)
            if matches:
                for potential_nsid in matches:
                    if re.fullmatch(r'[0-9]+@N[0-9]+', potential_nsid):
                        print(f"Found potential NSID in HTML: {potential_nsid}")
                        return potential_nsid
                print(f"Found potential owner but not in NSID format: {matches[0]}")
                return None
            
            # Try another pattern for albums
            nsid_pattern = r'data-user="([^"]+)"'
            matches = re.findall(nsid_pattern, response.text)
            for potential_nsid in matches:
                if re.fullmatch(r'[0-9]+@N[0-9]+', potential_nsid):
                    print(f"Found potential NSID from data-user: {potential_nsid}")
                    return potential_nsid
                
            print("Could not find NSID pattern in HTML")
        else:
            print(f"Failed to fetch HTML: {response.status_code}")
        return None
    except Exception as e:
        print(f"Error extracting NSID from HTML: {e}")
        return None

def download_photo(url, filepath):
    """Downloads a photo from a URL to a specified filepath."""
    temporary = None
    try:
        with requests.get(url, stream=True, timeout=HTTP_TIMEOUT) as response:
            response.raise_for_status()
            content_type = ''
            headers = getattr(response, 'headers', None) or {}
            content_type = headers.get('Content-Type', '')
            media_type = content_type.split(';', 1)[0].strip().lower()
            if not media_type.startswith('image/'):
                print(
                    f"Error downloading {url}: unexpected Content-Type "
                    f"{content_type!r} (expected image/*)"
                )
                return False
            with tempfile.NamedTemporaryFile(dir=filepath.parent, delete=False) as stream:
                temporary = Path(stream.name)
                for chunk in response.iter_content(chunk_size=8192):
                    stream.write(chunk)
                if stream.tell() == 0:
                    print(f"Error downloading {url}: empty image response")
                    return False
        temporary.replace(filepath)
        print(f"Downloaded: {filepath.name}")
        return True
    except (requests.exceptions.RequestException, OSError) as e:
        print(f"Error downloading {url}: {e}")
        return False
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save_metadata(photo_info, filepath):
    """Saves photo metadata as a JSON file atomically."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', dir=filepath.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(photo_info, stream, indent=4, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(filepath)
        print(f"Saved metadata: {filepath.name}")
        return True
    except OSError as e:
        print(f"Error saving metadata {filepath.name}: {e}")
        return False
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def is_retryable_flickr_error(error):
    """Return True for transient Flickr errors worth retrying (429 or 5xx)."""
    code = getattr(error, 'code', None)
    if isinstance(code, int) and (code == 429 or 500 <= code <= 599):
        return True
    message = str(error)
    return bool(re.search(r'\b(?:429|5\d\d)\b', message))


def call_with_retry(func, *args, **kwargs):
    """Call a Flickr API operation with bounded exponential backoff.

    Non-retryable errors propagate immediately. Retryable errors are retried
    up to ``RETRY_ATTEMPTS`` total attempts, sleeping ``RETRY_BASE_DELAY``
    seconds, doubling each time.
    """
    last_error = None
    for attempt in range(RETRY_ATTEMPTS):
        try:
            return func(*args, **kwargs)
        except flickrapi.exceptions.FlickrError as error:
            last_error = error
            if not is_retryable_flickr_error(error) or attempt == RETRY_ATTEMPTS - 1:
                raise
            delay = RETRY_BASE_DELAY * (2 ** attempt)
            print(
                f"Transient Flickr error: {error}; retrying in {delay:g}s "
                f"(attempt {attempt + 2}/{RETRY_ATTEMPTS})"
            )
            time.sleep(delay)
    raise last_error


def build_parser():
    """Build the command-line parser for the archiver."""
    parser = argparse.ArgumentParser(
        description='Archive a public Flickr photostream as images and JSON sidecars.'
    )
    parser.add_argument(
        '--username',
        default=os.getenv('FLICKR_TARGET_USERNAME'),
        help='Flickr username to archive (FLICKR_TARGET_USERNAME)',
    )
    parser.add_argument(
        '--url',
        default=os.getenv('FLICKR_TARGET_URL'),
        help='Flickr photostream URL, used on its own or as a username fallback (FLICKR_TARGET_URL)',
    )
    parser.add_argument(
        '--output-dir',
        default=os.getenv('FLICKR_OUTPUT_DIR', str(OUTPUT_DIR)),
        help='Parent output directory (default: %(default)s)',
    )
    parser.add_argument(
        '--size-priority',
        default=os.getenv('FLICKR_SIZE_PRIORITY', ','.join(SIZE_PRIORITY)),
        help='Comma-separated preferred Flickr size labels (default: %(default)s)',
    )
    return parser


def parse_args(argv=None):
    """Parse CLI arguments and return a normalized configuration namespace."""
    args = build_parser().parse_args([] if argv is None else list(argv))
    if args.username is None and args.url is None:
        args.username = TARGET_USERNAME
        args.url = TARGET_URL
    args.output_dir = Path(args.output_dir)
    args.size_priority = [
        item.strip() for item in args.size_priority.split(',') if item.strip()
    ]
    return args


# --- Main Script ---
def main(argv=None):
    args = parse_args(argv)
    # Check if API keys were loaded successfully
    if not API_KEY or not API_SECRET:
        print("ERROR: FLICKR_API_KEY or FLICKR_API_SECRET not found.")
        print("       Ensure they are set in your .env file or environment variables.")
        return 1

    # Authenticate
    # Using non-OAuth for public data access, adjust if private data is needed
    try:
        flickr = flickrapi.FlickrAPI(
            API_KEY, API_SECRET, format='parsed-json', timeout=API_TIMEOUT
        )
        print("Flickr API authentication successful (public access).")
    except Exception as e:
        print(f"Error authenticating with Flickr API: {e}")
        return 1

    url_username = extract_username_from_url(args.url) if args.url else None
    user_id = get_user_id(flickr, args.username) if args.username else None

    if not user_id and url_username and url_username != args.username:
        print(f"Trying URL extracted username: {url_username}")
        user_id = get_user_id(flickr, url_username)

    if not user_id and url_username:
        user_id = get_user_id_from_url_path(flickr, url_username)

    if not user_id and args.url:
        user_id = extract_nsid_from_html(args.url)
        if user_id:
            # Verify this NSID works
            try:
                user_info = flickr.people.getInfo(user_id=user_id)
                print(f"Verified NSID from HTML: {user_id}")
                username = user_info['person']['username']['_content']
                print(f"Username for this NSID: {username}")
            except Exception as e:
                print(f"Could not verify NSID from HTML: {e}")
                user_id = None
    
    if not user_id:
        print("ERROR: Could not find a valid Flickr user ID by any method.")
        print("Please check the username or URL and try again.")
        return 1

    # Create output directory
    account_folder = args.username or url_username or user_id
    user_output_dir = args.output_dir / account_folder
    user_output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {user_output_dir}")

    # Get photos for the user
    page = 1
    total_pages = 1 # Will be updated after first call
    photos_processed = 0
    photos_downloaded = 0
    photos_failed = 0
    sidecars_failed = 0

    while page <= total_pages:
        print(f"Fetching page {page}...")
        try:
            # Fetch photos list for the current page
            # extras: the metadata fields copied into each sidecar. The download URL
            # itself comes from photos.getSizes below, not from extras.
            photos_data = call_with_retry(
                flickr.people.getPublicPhotos,
                user_id=user_id,
                extras='description,tags,date_taken,geo,owner_name,machine_tags,o_dims,views,media',
                per_page=100, # Max 500
                page=page
            )

            total_pages = photos_data['photos']['pages']
            current_photos = photos_data['photos']['photo']
            print(f"Found {len(current_photos)} photos on page {page}/{total_pages}.")

            for photo in current_photos:
                photos_processed += 1
                photo_id = photo.get('id') if isinstance(photo, dict) else None
                try:
                    if not isinstance(photo, dict):
                        raise ValueError(
                            f"photo entry is {type(photo).__name__}, expected a mapping"
                        )
                    if photo_id is None:
                        raise ValueError("photo entry has no id")

                    raw_title = photo.get('title', 'untitled')
                    photo_title = raw_title if isinstance(raw_title, str) else str(raw_title)
                    safe_title = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in photo_title) # Sanitize title for filename
                    base_filename = f"{photo_id}_{safe_title[:50]}" # Limit filename length

                    print(f"Processing photo {photos_processed}: {photo_id} ('{photo_title}')")

                    description = photo.get('description') or {}
                    if isinstance(description, dict):
                        description = description.get('_content', '')
                    tags = photo.get('tags') or ''
                    if not isinstance(tags, str):
                        tags = str(tags)

                    # Prepare metadata to save
                    metadata = {
                        'id': photo_id,
                        'title': photo_title,
                        'description': description,
                        'tags': tags.split(),
                        'machine_tags': photo.get('machine_tags', ''),
                        'date_taken': photo.get('datetaken', ''),
                        'owner_name': photo.get('ownername', ''),
                        'views': photo.get('views', 0),
                        'media': photo.get('media', ''),
                        'latitude': photo.get('latitude'),
                        'longitude': photo.get('longitude'),
                        'accuracy': photo.get('accuracy'),
                        'flickr_url': f"https://www.flickr.com/photos/{user_id}/{photo_id}"
                    }

                    # --- Find desired photo size URL ---
                    photo_url = None
                    try:
                        sizes = call_with_retry(flickr.photos.getSizes, photo_id=photo_id)
                        available_sizes = {s['label']: s['source'] for s in sizes['sizes']['size']}
                        metadata['available_sizes'] = available_sizes # Add sizes info to metadata

                        # Prioritize real Flickr extra-large labels, then the next largest
                        for label in args.size_priority:
                            if label in available_sizes:
                                photo_url = available_sizes[label]
                                print(f"Found '{label}' size URL.")
                                break
                        if not photo_url:
                            # Fallback to largest available if specific labels not found
                            largest_size = sizes['sizes']['size'][-1] # Assume last is largest
                            photo_url = largest_size['source']
                            print(f"Desired sizes not found. Falling back to largest available: '{largest_size['label']}'.")

                    except flickrapi.exceptions.FlickrError as e:
                        print(f"Error getting sizes for photo {photo_id}: {e}")
                        metadata['download_error'] = f"Could not get sizes: {e}"
                    except Exception as e:
                        print(f"Unexpected error getting sizes for photo {photo_id}: {e}")
                        metadata['download_error'] = f"Unexpected error getting sizes: {e}"


                    # Save metadata regardless of download success
                    metadata_filepath = user_output_dir / f"{base_filename}_metadata.json"
                    if not save_metadata(metadata, metadata_filepath):
                        sidecars_failed += 1

                    # Download the photo if URL was found
                    if photo_url:
                        # Determine file extension
                        file_extension = Path(urlparse(photo_url).path).suffix or '.jpg' # Default to .jpg if no extension
                        photo_filepath = user_output_dir / f"{base_filename}{file_extension}"

                        if download_photo(photo_url, photo_filepath):
                            photos_downloaded += 1
                        else:
                            photos_failed += 1
                            metadata['download_error'] = metadata.get('download_error', '') + " Download failed."
                            # Re-save metadata with download error
                            if not save_metadata(metadata, metadata_filepath):
                                sidecars_failed += 1
                    else:
                        print(f"Could not find suitable download URL for photo {photo_id}.")
                        photos_failed += 1
                except Exception as e:
                    photos_failed += 1
                    identifier = photo_id if photo_id is not None else f"entry_{photos_processed}"
                    print(f"Error processing photo {identifier}: {e}")
                    metadata = {
                        'id': photo_id,
                        'download_error': f"Error processing listing entry: {e}",
                    }
                    metadata_filepath = user_output_dir / f"{identifier}_metadata.json"
                    if not save_metadata(metadata, metadata_filepath):
                        sidecars_failed += 1
                finally:
                    # Respect Flickr API usage limits
                    time.sleep(1) # Add a small delay between API calls

            page += 1

        except flickrapi.exceptions.FlickrError as e:
            print(f"Error fetching photos page {page}: {e}")
            # Consider adding retry logic or stopping
            break # Stop processing if a page fetch fails
        except Exception as e:
            print(f"Unexpected error fetching photos page {page}: {e}")
            break

    incomplete = page <= total_pages
    print("--- Scraping Incomplete ---" if incomplete else "--- Scraping Complete ---")
    print(f"Total photos processed: {photos_processed}")
    print(f"Photos downloaded successfully: {photos_downloaded}")
    print(f"Photos failed/skipped: {photos_failed}")
    print(f"Sidecar writes failed: {sidecars_failed}")
    print(f"Data saved in: {user_output_dir.resolve()}")

    return int(incomplete or photos_failed > 0 or sidecars_failed > 0)

def cli():
    """Console-script entry point: parse process argv and run the archiver."""
    return main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(cli())
