"""Image files are private: nothing gives one out but the route that first
asks whether the caller may read its study."""

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from starlette.routing import Mount
from support import OUTSIDER, item_url, make_tree, signin, signout, upload

from zapp_atlas.api.deps import get_image_storage
from zapp_atlas.db.image_storage import (
    SIGNED_URL_SECONDS,
    LocalFilesystemStorage,
    get_storage,
)
from zapp_atlas.settings import AppSettings


def test_a_bucket_gives_out_only_urls_that_are_signed_and_soon_expire(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in (
        ("AWS_ACCESS_KEY_ID", "test"),
        ("AWS_SECRET_ACCESS_KEY", "test"),
        ("AWS_DEFAULT_REGION", "auto"),
        # No setting makes a bucket's files public.
        ("ZAPP_BUCKET_PUBLIC_URL_PREFIX", "https://public.example"),
    ):
        monkeypatch.setenv(name, value)
    settings = AppSettings(
        _env_file=None, aws_endpoint_url_s3="https://storage.example", bucket_name="images"
    )

    url = urlsplit(get_storage(settings).url_for("images/7"))

    assert url.hostname.endswith("storage.example")
    query = parse_qs(url.query)
    assert query["X-Amz-Expires"] == [str(SIGNED_URL_SECONDS)]
    assert query["X-Amz-Signature"]
    assert SIGNED_URL_SECONDS <= 300


class Signing(LocalFilesystemStorage):
    """Keeps files as the local storage does and, like a bucket, answers a
    fetch with a URL to them. It counts the URLs it has given out."""

    given = 0

    def url_for(self, key: str) -> str:
        self.given += 1
        return f"https://storage.example/{key}?signature=once"


@pytest.mark.parametrize("who", [None, OUTSIDER])
def test_no_url_is_signed_for_a_caller_who_may_not_read_the_study(
    client: TestClient, group: int, tmp_path: Path, who: str | None
) -> None:
    storage = Signing(tmp_path / "bucket")
    client.app.dependency_overrides[get_image_storage] = lambda: storage
    tree = make_tree(client, group, status="draft")
    url = item_url("Image", upload(client, tree["Observation"]["id"]).json()["id"])

    member = client.get(url, follow_redirects=False)
    assert member.status_code == 302
    assert member.headers["location"].startswith("https://storage.example/images/")
    assert storage.given == 1

    signout(client)
    if who is not None:
        signin(client, who)
    assert client.get(url, follow_redirects=False).status_code == 404
    assert storage.given == 1


def test_uploads_are_in_no_directory_the_app_serves(client: TestClient, tree: dict) -> None:
    image = upload(client, tree["Observation"]["id"]).json()
    uploads = Path(client.app_state["settings"].upload_dir).resolve()
    [stored] = [path for path in uploads.rglob("*") if path.is_file() and not path.suffix]

    served = [
        Path(route.app.directory).resolve()
        for route in client.app.routes
        if isinstance(route, Mount) and isinstance(route.app, StaticFiles)
    ]
    assert served
    assert not any(stored.is_relative_to(directory) for directory in served)
    for prefix in ("/images", "/static/images", "/assets/images", "/uploads/images"):
        assert client.get(f"{prefix}/{image['id']}").status_code == 404
