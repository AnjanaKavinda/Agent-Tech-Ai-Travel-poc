"""Photo links must work without revealing the Google API key. No network needed."""
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
import utils  # noqa: E402

KEY = "secret-key"
NAME = "places/ChIJ_a-1/photos/AbC_d-2"


@pytest.fixture
def google(monkeypatch):
    """Stands in for Google. Set reply to choose its answer; requests are recorded."""
    class Google:
        requests = []
        reply = httpx.Response(200, json={"photoUri": "https://lh3.googleusercontent.com/x"})

        def handle(self, request):
            self.requests.append(request)
            return self.reply

    fake = Google()
    fake.requests = []
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        utils.httpx, "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(fake.handle), **kw),
    )
    monkeypatch.setattr(main, "GOOGLE_MAPS_API_KEY", KEY)
    return fake


@pytest.fixture
def client():
    return TestClient(main.app, root_path="", follow_redirects=False)


def test_links_point_to_our_endpoint(monkeypatch):
    monkeypatch.setenv("PHOTO_BASE_URL", "https://example.com/sightseeing/photos/")
    urls = utils.build_photo_urls([{"name": NAME}, {}, "bad"])
    assert urls == [f"https://example.com/sightseeing/photos/{NAME}"]


def test_photo_redirects_without_the_key(client, google):
    res = client.get(f"/photos/{NAME}")
    assert res.status_code == 302
    assert res.headers["location"] == "https://lh3.googleusercontent.com/x"
    sent = google.requests[0]
    assert sent.url.path == f"/v1/{NAME}/media"
    assert sent.headers["X-Goog-Api-Key"] == KEY
    assert KEY not in str(sent.url)


@pytest.mark.parametrize(
    "name", ["places/x", "places/x/photos/y/media", "places/x/photos/y%3Fkey=1", "places/..%2F..%2Fv1/photos/y"]
)
def test_other_google_paths_are_refused(client, google, name):
    assert client.get(f"/photos/{name}").status_code == 404
    assert google.requests == []


@pytest.mark.parametrize("status, expected", [(400, 404), (404, 404), (403, 502), (500, 502)])
def test_google_errors_do_not_reveal_details(client, google, status, expected):
    google.reply = httpx.Response(status, text=f"bad key {KEY}")
    res = client.get(f"/photos/{NAME}")
    assert res.status_code == expected
    assert KEY not in res.text
