"""API tests for image upload/fetch.

Local-filesystem backend only; S3/Tigris path is env-gated and not
exercised here.
"""

import pytest
from fastapi.testclient import TestClient
from support import study_fields

# Tiny valid PNG: 1x1 pixel, red. Small enough to embed.
_PNG_1X1_RED = bytes.fromhex(
    "89504E470D0A1A0A0000000D49484452000000010000000108020000"
    "00907753DE0000000C4944415408D76368F8FF1F0000040100017F3F"
    "8F180000000049454E44AE426082"
)


def _create_observation(client: TestClient, group: int) -> int:
    study = client.post(
        "/api/studies",
        json={
            "publication": "PMID:1003",
            "lab": "ZFIN:ZDB-LAB-1-1",
            **study_fields(group),
        },
    ).json()
    exp = client.post(
        f"/api/studies/{study['id']}/experiments",
        json={
            "standard_rearing_condition": True,
            "fish": {"background_zfin_id": "ZFIN:ZDB-GENO-960809-7", "background_name": "AB"},
            "control": [],
        },
    ).json()
    exposure = client.post(
        f"/api/experiments/{exp['id']}/exposures",
        json={"stressor": []},
    ).json()
    obs = client.post(
        f"/api/exposures/{exposure['id']}/observations",
        json={"phenotype": [], "control_image": []},
    ).json()
    return obs["id"]


def test_upload_image_and_fetch_round_trip(client: TestClient, group: int) -> None:
    obs_id = _create_observation(client, group)

    upload = client.post(
        f"/api/observations/{obs_id}/images",
        files={"file": ("fish.png", _PNG_1X1_RED, "image/png")},
        data={"magnification": "40x", "resolution": "1024x1024", "scale_bar": "100um"},
    )
    assert upload.status_code == 201, upload.text
    created = upload.json()
    assert "id" in created
    assert created["magnification"] == "40x"

    fetch = client.get(f"/api/images/{created['id']}")
    assert fetch.status_code == 200
    assert fetch.headers["content-type"] == "image/png"
    assert fetch.content == _PNG_1X1_RED


def test_uploaded_image_appears_in_observation_read(client: TestClient, group: int) -> None:
    obs_id = _create_observation(client, group)
    upload = client.post(
        f"/api/observations/{obs_id}/images",
        files={"file": ("a.png", _PNG_1X1_RED, "image/png")},
    ).json()

    got = client.get(f"/api/observations/{obs_id}").json()
    assert len(got["image"]) == 1
    assert got["image"][0]["id"] == upload["id"]


def test_upload_rejects_a_file_that_is_not_an_image(client: TestClient, group: int) -> None:
    obs_id = _create_observation(client, group)
    res = client.post(
        f"/api/observations/{obs_id}/images",
        files={"file": ("fish.png", b"hello", "image/png")},
    )
    assert res.status_code == 415


@pytest.mark.parametrize(
    ("start", "served_as"),
    [
        (b"\xff\xd8\xff\xe0", "image/jpeg"),
        (b"II*\x00", "image/tiff"),
        (b"MM\x00*", "image/tiff"),
    ],
)
def test_upload_is_typed_by_its_bytes_not_its_header(
    client: TestClient, group: int, start: bytes, served_as: str
) -> None:
    """Some systems send a .tif with no type at all."""
    obs_id = _create_observation(client, group)
    upload = client.post(
        f"/api/observations/{obs_id}/images",
        files={"file": ("fish", start + b"...", "application/octet-stream")},
    )
    assert upload.status_code == 201, upload.text

    fetch = client.get(f"/api/images/{upload.json()['id']}")
    assert fetch.headers["content-type"] == served_as


class TestWithASmallUploadLimit:
    @pytest.fixture
    def settings(self, settings):
        return settings.model_copy(update={"max_upload_bytes": 64})

    def test_upload_rejects_oversized(self, client: TestClient, group: int) -> None:
        obs_id = _create_observation(client, group)
        big = b"\x89PNG\r\n\x1a\n" + (b"\x00" * 1024)
        res = client.post(
            f"/api/observations/{obs_id}/images",
            files={"file": ("big.png", big, "image/png")},
        )
        assert res.status_code == 413


def test_upload_missing_observation_404(client: TestClient, group: int) -> None:
    res = client.post(
        "/api/observations/999999/images",
        files={"file": ("a.png", _PNG_1X1_RED, "image/png")},
    )
    assert res.status_code == 404


def test_get_missing_image_404(client: TestClient, group: int) -> None:
    assert client.get("/api/images/999999").status_code == 404
