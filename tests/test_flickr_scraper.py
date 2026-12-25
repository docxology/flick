import json

import flickrapi
import pytest
import requests

import flickr_scraper


class FakeResponse:
    def __init__(self, chunks=(), error=None, text='', status_code=200):
        self.chunks = chunks
        self.error = error
        self.text = text
        self.status_code = status_code

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=8192):
        for chunk in self.chunks:
            yield chunk
        if self.error is not None:
            raise self.error


class FakePeople:
    def __init__(self, client):
        self.client = client

    def findByUsername(self, username):
        return {'user': {'nsid': '12345@N00'}}

    def getPublicPhotos(self, **kwargs):
        if self.client.fail_page == kwargs['page']:
            raise flickrapi.exceptions.FlickrError('page failed')
        return {
            'photos': {
                'pages': self.client.pages,
                'photo': self.client.photos_by_page.get(kwargs['page'], []),
            }
        }


class FakePhotos:
    def __init__(self, client):
        self.client = client

    def getSizes(self, photo_id):
        sizes = self.client.sizes_by_photo.get(photo_id, [])
        if isinstance(sizes, Exception):
            raise sizes
        return {
            'sizes': {
                'size': [
                    {'label': label, 'source': source} for label, source in sizes
                ]
            }
        }


class FakeFlickr:
    def __init__(self, pages=1, photos_by_page=None, sizes_by_photo=None, fail_page=None):
        self.pages = pages
        self.photos_by_page = photos_by_page or {}
        self.sizes_by_photo = sizes_by_photo or {}
        self.fail_page = fail_page
        self.people = FakePeople(self)
        self.photos = FakePhotos(self)


class Recorder:
    def __init__(self):
        self.downloads = []
        self.flickr_kwargs = {}


def make_photo(photo_id, title='Photo'):
    return {
        'id': photo_id,
        'title': title,
        'description': {'_content': 'Description'},
        'tags': 'tag one two',
        'machine_tags': '',
        'datetaken': '2020-01-01 00:00:00',
        'ownername': 'Owner',
        'views': '3',
        'media': 'photo',
        'latitude': None,
        'longitude': None,
        'accuracy': None,
    }


def patch_main(monkeypatch, tmp_path, client):
    record = Recorder()
    monkeypatch.setattr(flickr_scraper, 'API_KEY', 'key')
    monkeypatch.setattr(flickr_scraper, 'API_SECRET', 'secret')
    monkeypatch.setattr(flickr_scraper, 'TARGET_USERNAME', 'tester')
    monkeypatch.setattr(flickr_scraper, 'OUTPUT_DIR', tmp_path)
    monkeypatch.setattr(flickr_scraper.time, 'sleep', lambda _seconds: None)

    def fake_flickr(api_key, api_secret, **kwargs):
        record.flickr_kwargs.update(kwargs)
        return client

    monkeypatch.setattr(flickr_scraper.flickrapi, 'FlickrAPI', fake_flickr)
    return record


def patch_download(monkeypatch, record, result=True):
    def fake_download(url, filepath):
        record.downloads.append((url, filepath))
        return result

    monkeypatch.setattr(flickr_scraper, 'download_photo', fake_download)


def test_extract_username_from_url():
    assert (
        flickr_scraper.extract_username_from_url(
            'https://www.flickr.com/photos/example/'
        )
        == 'example'
    )
    assert flickr_scraper.extract_username_from_url('https://example.com/') is None


def test_main_archives_pages_with_size_priority(monkeypatch, tmp_path, capsys):
    client = FakeFlickr(
        pages=2,
        photos_by_page={
            1: [make_photo('1', 'First')],
            2: [make_photo('2', 'Second')],
        },
        sizes_by_photo={
            '1': [
                ('Original', 'https://example.test/1_original.jpg'),
                ('X-Large 6K', 'https://example.test/1_xlarge6k.jpg'),
            ],
            '2': [
                ('Small', 'https://example.test/2_small.jpg'),
                ('Large 1600', 'https://example.test/2_large1600.jpg'),
            ],
        },
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 0
    assert record.flickr_kwargs['timeout'] == flickr_scraper.API_TIMEOUT
    assert [url for url, _ in record.downloads] == [
        'https://example.test/1_xlarge6k.jpg',
        'https://example.test/2_large1600.jpg',
    ]
    output_dir = tmp_path / 'tester'
    assert (output_dir / '1_First_metadata.json').exists()
    assert (output_dir / '2_Second_metadata.json').exists()
    assert '--- Scraping Complete ---' in capsys.readouterr().out


def test_main_prefers_real_x_large_size_labels(monkeypatch, tmp_path):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={
            '1': [
                ('Large 2048', 'https://example.test/large2048.jpg'),
                ('X-Large 3K', 'https://example.test/xlarge3k.jpg'),
                ('X-Large 6K', 'https://example.test/xlarge6k.jpg'),
                ('Original', 'https://example.test/original.jpg'),
            ]
        },
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 0
    assert [url for url, _ in record.downloads] == [
        'https://example.test/xlarge6k.jpg'
    ]


def test_main_skips_malformed_photo_entries_and_continues(
    monkeypatch, tmp_path, capsys
):
    client = FakeFlickr(
        pages=2,
        photos_by_page={
            1: [make_photo('1', 'First'), 'not-a-photo', make_photo('3', 'Third')],
            2: [make_photo('4', 'Fourth')],
        },
        sizes_by_photo={
            '1': [('X-Large 6K', 'https://example.test/1.jpg')],
            '3': [('X-Large 6K', 'https://example.test/3.jpg')],
            '4': [('X-Large 6K', 'https://example.test/4.jpg')],
        },
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 1
    assert [url for url, _ in record.downloads] == [
        'https://example.test/1.jpg',
        'https://example.test/3.jpg',
        'https://example.test/4.jpg',
    ]
    output = capsys.readouterr().out
    assert 'Photos failed/skipped: 1' in output
    assert '--- Scraping Complete ---' in output
    sidecar = tmp_path / 'tester' / 'entry_2_metadata.json'
    assert 'Error processing listing entry' in json.loads(
        sidecar.read_text()
    )['download_error']


def test_main_normalizes_nonstandard_description_and_tags(
    monkeypatch, tmp_path
):
    photo = make_photo('1', 'Plain')
    photo['description'] = 'plain string'
    photo['tags'] = None
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [photo]},
        sizes_by_photo={'1': [('X-Large 6K', 'https://example.test/1.jpg')]},
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 0
    sidecar = tmp_path / 'tester' / '1_Plain_metadata.json'
    metadata = json.loads(sidecar.read_text())
    assert metadata['description'] == 'plain string'
    assert metadata['tags'] == []


def test_main_falls_back_to_last_size(monkeypatch, tmp_path):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={
            '1': [
                ('Small', 'https://example.test/small.jpg'),
                ('Medium', 'https://example.test/medium.jpg'),
            ]
        },
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 0
    assert [url for url, _ in record.downloads] == ['https://example.test/medium.jpg']


def test_main_page_failure_is_incomplete_and_nonzero(monkeypatch, tmp_path, capsys):
    client = FakeFlickr(
        pages=2,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={'1': [('Large', 'https://example.test/1.jpg')]},
        fail_page=2,
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 1
    assert len(record.downloads) == 1
    assert '--- Scraping Incomplete ---' in capsys.readouterr().out


def test_main_size_lookup_failure_is_counted_once(monkeypatch, tmp_path, capsys):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={'1': flickrapi.exceptions.FlickrError('size lookup failed')},
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 1
    assert record.downloads == []
    assert 'Photos failed/skipped: 1' in capsys.readouterr().out
    sidecar = tmp_path / 'tester' / '1_Photo_metadata.json'
    assert 'size lookup failed' in json.loads(sidecar.read_text())['download_error']


def test_main_download_failure_resaves_sidecar_and_returns_nonzero(
    monkeypatch, tmp_path
):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={'1': [('Large', 'https://example.test/1.jpg')]},
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record, result=False)

    assert flickr_scraper.main() == 1
    sidecar = tmp_path / 'tester' / '1_Photo_metadata.json'
    assert 'Download failed.' in json.loads(sidecar.read_text())['download_error']


def test_main_sidecar_failure_returns_nonzero(monkeypatch, tmp_path, capsys):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={'1': [('Large', 'https://example.test/1.jpg')]},
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)
    monkeypatch.setattr(flickr_scraper, 'save_metadata', lambda info, path: False)

    assert flickr_scraper.main() == 1
    assert 'Sidecar writes failed: 1' in capsys.readouterr().out


def test_main_reports_download_timeout_and_returns_nonzero(
    monkeypatch, tmp_path, capsys
):
    client = FakeFlickr(
        pages=1,
        photos_by_page={1: [make_photo('1')]},
        sizes_by_photo={'1': [('Large', 'https://example.test/1.jpg')]},
    )
    patch_main(monkeypatch, tmp_path, client)

    def timeout_get(url, **kwargs):
        assert kwargs['timeout'] == flickr_scraper.HTTP_TIMEOUT
        raise requests.exceptions.Timeout('timed out')

    monkeypatch.setattr(flickr_scraper.requests, 'get', timeout_get)

    assert flickr_scraper.main() == 1
    output = capsys.readouterr().out
    assert 'timed out' in output
    assert 'Photos failed/skipped: 1' in output


def test_main_sanitizes_titles_and_derives_extensions(monkeypatch, tmp_path):
    client = FakeFlickr(
        pages=1,
        photos_by_page={
            1: [
                make_photo('1', 'A/B:C&D*E-F_G'),
                make_photo('2', 'B' * 60),
            ]
        },
        sizes_by_photo={
            '1': [('Large', 'https://example.test/1.png')],
            '2': [('Large', 'https://example.test/2')],
        },
    )
    record = patch_main(monkeypatch, tmp_path, client)
    patch_download(monkeypatch, record)

    assert flickr_scraper.main() == 0
    image_names = sorted(filepath.name for _, filepath in record.downloads)
    assert image_names == [
        '1_A_B_C_D_E-F_G.png',
        f"2_{'B' * 50}.jpg",
    ]
    sidecars = sorted(
        path.name for path in record.downloads[0][1].parent.glob('*_metadata.json')
    )
    assert sidecars == [
        '1_A_B_C_D_E-F_G_metadata.json',
        f"2_{'B' * 50}_metadata.json",
    ]


def test_save_metadata_replaces_existing_file_atomically(tmp_path):
    path = tmp_path / 'sidecar.json'
    path.write_text('{"old": true}', encoding='utf-8')

    assert flickr_scraper.save_metadata({'id': '1'}, path) is True
    assert json.loads(path.read_text(encoding='utf-8')) == {'id': '1'}
    assert list(tmp_path.iterdir()) == [path]


def test_save_metadata_preserves_existing_file_on_serialization_failure(
    tmp_path, monkeypatch
):
    path = tmp_path / 'sidecar.json'
    original = '{"id": "1"}'
    path.write_text(original, encoding='utf-8')

    def broken_dump(photo_info, stream, **kwargs):
        stream.write('{"id": "')
        raise OSError('disk full')

    monkeypatch.setattr(flickr_scraper.json, 'dump', broken_dump)

    assert flickr_scraper.save_metadata({'id': '2'}, path) is False
    assert path.read_text(encoding='utf-8') == original
    assert sorted(item.name for item in tmp_path.iterdir()) == ['sidecar.json']


def test_save_metadata_preserves_existing_file_on_interrupt(tmp_path, monkeypatch):
    path = tmp_path / 'sidecar.json'
    original = '{"id": "1"}'
    path.write_text(original, encoding='utf-8')

    def interrupting_dump(photo_info, stream, **kwargs):
        stream.write('{"id": "')
        raise KeyboardInterrupt

    monkeypatch.setattr(flickr_scraper.json, 'dump', interrupting_dump)

    with pytest.raises(KeyboardInterrupt):
        flickr_scraper.save_metadata({'id': '2'}, path)
    assert path.read_text(encoding='utf-8') == original
    assert sorted(item.name for item in tmp_path.iterdir()) == ['sidecar.json']


def test_download_photo_preserves_existing_file_on_interruption(
    tmp_path, monkeypatch
):
    destination = tmp_path / 'photo.jpg'
    destination.write_bytes(b'original')
    captured = {}

    def interrupted_get(url, **kwargs):
        captured.update(kwargs)
        return FakeResponse(
            chunks=[b'partial'],
            error=requests.exceptions.ConnectionError('connection reset'),
        )

    monkeypatch.setattr(flickr_scraper.requests, 'get', interrupted_get)

    assert (
        flickr_scraper.download_photo('https://example.test/photo.jpg', destination)
        is False
    )
    assert captured['timeout'] == flickr_scraper.HTTP_TIMEOUT
    assert destination.read_bytes() == b'original'
    assert list(tmp_path.iterdir()) == [destination]


def test_extract_nsid_from_html_passes_timeout_and_handles_timeout(monkeypatch):
    captured = {}

    def timeout_get(url, **kwargs):
        captured.update(kwargs)
        raise requests.exceptions.Timeout('timed out')

    monkeypatch.setattr(flickr_scraper.requests, 'get', timeout_get)

    assert flickr_scraper.extract_nsid_from_html('https://www.flickr.com/photos/x/') is None
    assert captured['timeout'] == flickr_scraper.HTTP_TIMEOUT


def test_extract_nsid_from_html_finds_nsid(monkeypatch):
    def success_get(url, **kwargs):
        assert kwargs['timeout'] == flickr_scraper.HTTP_TIMEOUT
        return FakeResponse(text='{"nsid":"12345@N00"}')

    monkeypatch.setattr(flickr_scraper.requests, 'get', success_get)

    assert (
        flickr_scraper.extract_nsid_from_html('https://www.flickr.com/photos/x/')
        == '12345@N00'
    )
