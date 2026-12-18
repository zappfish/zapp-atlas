"""Images: a file uploaded beneath an observation, and a row describing it."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sampling import sample
from support import (
    OUTSIDER,
    PNG,
    as_body,
    comparable,
    item_url,
    only_group,
    put_experiment,
    signin,
    signout,
    upload,
)

from zapp_atlas.db.image_storage import LocalFilesystemStorage


@pytest.fixture
def image(client: TestClient, tree: dict) -> dict:
    res = upload(client, tree["Observation"]["id"], **sample("Image", full=True))
    assert res.status_code == 201, res.text
    return res.json()


def _stored_files(client: TestClient) -> list[Path]:
    return [p for p in Path(client.app_state["settings"].upload_dir).rglob("*") if p.is_file()]


def test_an_upload_stores_the_file_and_every_field_describing_it(
    client: TestClient, tree: dict, image: dict
) -> None:
    assert comparable(image) == sample("Image", full=True)

    fetched = client.get(item_url("Image", image["id"]))
    assert fetched.content == PNG
    assert fetched.headers["content-type"] == "image/png"

    experiment = client.get(item_url("Experiment", tree["Experiment"]["id"])).json()
    [observation] = only_group(experiment)["observations"]
    assert [listed["id"] for listed in observation["images"]] == [image["id"]]


def test_an_images_description_can_be_replaced(client: TestClient, image: dict) -> None:
    res = client.put(item_url("Image", image["id"]), json={"magnification": "40x"})
    assert res.status_code == 200
    assert comparable(res.json()) == {
        "magnification": "40x",
        "resolution": None,
        "scale_bar": None,
        "image_scope": None,
    }
    assert client.get(item_url("Image", image["id"])).content == PNG


def test_deleting_an_image_deletes_its_file(client: TestClient, image: dict) -> None:
    assert _stored_files(client)
    assert client.delete(item_url("Image", image["id"])).status_code == 204
    assert client.get(item_url("Image", image["id"])).status_code == 404
    assert not _stored_files(client)


def test_deleting_a_study_deletes_the_files_of_its_images(
    client: TestClient, tree: dict, image: dict
) -> None:
    assert client.delete(item_url("Study", tree["Study"]["id"])).status_code == 204
    assert not _stored_files(client)


def test_only_images_are_accepted(client: TestClient, tree: dict) -> None:
    res = client.post(
        f"/api/observations/{tree['Observation']['id']}/images",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 415


class TestWithASmallUploadLimit:
    @pytest.fixture
    def settings(self, settings):
        return settings.model_copy(update={"max_upload_bytes": 4})

    def test_an_oversized_file_is_refused(self, client: TestClient, tree: dict) -> None:
        assert upload(client, tree["Observation"]["id"]).status_code == 413
        assert not _stored_files(client)


@pytest.mark.parametrize(
    ("start", "served_as"),
    [
        (b"\xff\xd8\xff\xe0", "image/jpeg"),
        (b"II*\x00", "image/tiff"),
        (b"MM\x00*", "image/tiff"),
    ],
)
def test_an_upload_is_typed_by_its_bytes_not_its_header(
    client: TestClient, tree: dict, start: bytes, served_as: str
) -> None:
    """Some systems send a .tif with no type at all."""
    res = client.post(
        f"/api/observations/{tree['Observation']['id']}/images",
        files={"file": ("fish", start + b"...", "application/octet-stream")},
    )
    assert res.status_code == 201, res.text

    fetched = client.get(item_url("Image", res.json()["id"]))
    assert fetched.headers["content-type"] == served_as


@pytest.mark.usefixtures("group")
def test_an_observation_or_image_that_is_not_there_is_a_404(client: TestClient) -> None:
    assert upload(client, 999999).status_code == 404
    assert client.get(item_url("Image", 999999)).status_code == 404


def test_an_upload_the_storage_refuses_leaves_no_image(
    client: TestClient, tree: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    study, experiment = tree["Study"]["id"], tree["Experiment"]
    observation = tree["Observation"]["id"]
    history = client.get(f"/api/studies/{study}/revisions").json()

    def full(*_args: object) -> None:
        raise OSError("No space left on device")

    with monkeypatch.context() as patched:
        patched.setattr(LocalFilesystemStorage, "put", full)
        with pytest.raises(OSError, match="No space left"):
            upload(client, observation)

    read = client.get(item_url("Experiment", experiment["id"])).json()
    assert only_group(read)["observations"][0]["images"] == []
    assert client.get(f"/api/studies/{study}/revisions").json() == history

    # Sent again, it is stored, and the experiment did not have to be saved first.
    again = upload(client, observation)
    assert again.status_code == 201, again.text
    assert client.get(item_url("Image", again.json()["id"])).content == PNG
    assert put_experiment(client, experiment, as_body("Experiment", experiment)).status_code == 200


def test_an_unknown_field_is_refused(client: TestClient, tree: dict) -> None:
    assert upload(client, tree["Observation"]["id"], colour="red").status_code == 422


@pytest.mark.parametrize("value", [0, -1, True, 1.0, "1", 2**63])
def test_a_control_image_is_named_by_the_id_of_a_saved_image(
    client: TestClient, image: dict, value: object
) -> None:
    res = client.put(item_url("Image", image["id"]), json={"control_images": [value]})
    assert res.status_code == 422
    assert ["body", "control_images", 0] in [error["loc"] for error in res.json()["detail"]]


def test_an_image_may_say_it_has_no_control_images(client: TestClient, image: dict) -> None:
    res = client.put(item_url("Image", image["id"]), json={"control_images": []})
    assert res.status_code == 200, res.text
    assert res.json()["control_images"] == []


def test_an_image_is_not_paired_under_the_name_its_ids_are_kept_in(
    client: TestClient, tree: dict, image: dict
) -> None:
    put = client.put(item_url("Image", image["id"]), json={"control_images_id": []})
    assert put.status_code == 422
    assert upload(client, tree["Observation"]["id"], control_images_id="1").status_code == 422


@pytest.mark.parametrize(("who", "status"), [(None, 401), (OUTSIDER, 403)])
def test_only_a_member_may_change_images(
    client: TestClient, tree: dict, image: dict, who: str | None, status: int
) -> None:
    signout(client)
    if who is not None:
        signin(client, who)
    assert upload(client, tree["Observation"]["id"]).status_code == status
    assert client.put(item_url("Image", image["id"]), json={}).status_code == status
    assert client.delete(item_url("Image", image["id"])).status_code == status
    assert client.get(item_url("Image", image["id"])).status_code == 200
