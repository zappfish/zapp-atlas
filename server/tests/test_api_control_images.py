"""An image is shown beside images of a control, which it names by their ids."""

from collections.abc import Callable

import pytest
from doses import dosed, untreated
from fastapi.testclient import TestClient
from sqlalchemy import select
from support import as_body, as_seen, collection_url, item_url, put_experiment, upload

from zapp_atlas.schema.sqla import ImageControlImages


@pytest.fixture
def study_id(tree: dict) -> int:
    return tree["Study"]["id"]


@pytest.fixture
def experiment(client: TestClient, study_id: int) -> dict:
    """A dosed group and two controls, A and B. Its observations name both."""
    groups = [dosed(10.0), untreated(), untreated() | {"id": -2}]
    for observation in groups[0]["observations"]:
        observation["controls"] = [-1, -2]
    res = client.post(collection_url("Experiment", study_id), json={"treatment_groups": groups})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.fixture
def observed(experiment: dict) -> dict[str, int]:
    """The observations images are uploaded to: the dosed group's two, and each control's."""
    dose, a, b = experiment["treatment_groups"]
    early, late = dose["observations"]
    return {
        "early": early["id"],
        "late": late["id"],
        "a": a["observations"][0]["id"],
        "b": b["observations"][0]["id"],
    }


@pytest.fixture
def images(client: TestClient, observed: dict[str, int]) -> dict[str, int]:
    """Two images of control A and one of B, and one of the dosed group to pair."""
    return {
        name: upload(client, observed[where]).json()["id"]
        for name, where in (("a1", "a"), ("a2", "a"), ("b1", "b"), ("dosed", "late"))
    }


def paired_in(experiment: dict, image_id: int) -> list[int]:
    """What an image is paired with, in an experiment as it was read."""
    [image] = [
        image
        for group in experiment["treatment_groups"]
        for observation in group["observations"]
        for image in observation["images"]
        if image["id"] == image_id
    ]
    return image["control_images"]


def pairings(client: TestClient, image_id: int, experiment: dict) -> list[int]:
    """What an image is paired with, as its experiment reads now."""
    return paired_in(client.get(item_url("Experiment", experiment["id"])).json(), image_id)


def test_an_upload_names_its_control_images_a_field_each(
    client: TestClient, study_id: int, experiment: dict, observed: dict, images: dict
) -> None:
    sent = [str(images[name]) for name in ("b1", "a2", "a1")]

    res = upload(client, observed["late"], control_images=sent, magnification="40x")

    assert res.status_code == 201, res.text
    image = res.json()
    # In the order of their ids, however they were sent.
    expected = sorted(images[name] for name in ("a1", "a2", "b1"))
    assert (image["control_images"], image["magnification"]) == (expected, "40x")
    assert pairings(client, image["id"], experiment) == expected
    latest = client.get(f"/api/studies/{study_id}/revisions").json()[-1]["version"]
    snapshot = client.get(f"/api/studies/{study_id}/revisions/{latest}").json()["document"]
    assert paired_in(snapshot["experiments"][-1], image["id"]) == expected


@pytest.mark.parametrize("named", [[], ["a1"]], ids=["none", "one"])
def test_an_upload_names_no_control_image_or_one(
    client: TestClient, observed: dict, images: dict, named: list[str]
) -> None:
    sent = [str(images[name]) for name in named]

    res = upload(client, observed["late"], control_images=sent)

    assert res.status_code == 201, res.text
    assert res.json()["control_images"] == [images[name] for name in named]


@pytest.mark.parametrize("text", ["abc", "1.0", "-1", "0", "", " 1", "+1", "１"])
def test_an_id_in_a_form_field_is_decimal_digits(
    client: TestClient, experiment: dict, observed: dict, images: dict, text: str
) -> None:
    before = client.get(item_url("Experiment", experiment["id"])).json()

    res = upload(client, observed["late"], control_images=[str(images["a1"]), text])

    assert res.status_code == 422, res.text
    assert res.json()["detail"][0]["loc"] == ["body", "control_images", 1]
    assert client.get(item_url("Experiment", experiment["id"])).json() == before


def test_a_put_replaces_an_images_pairings(
    client: TestClient, experiment: dict, images: dict
) -> None:
    url = item_url("Image", images["dosed"])

    first = client.put(url, json={"control_images": [images["b1"], images["a1"]]})
    assert first.status_code == 200, first.text
    assert first.json()["control_images"] == sorted([images["a1"], images["b1"]])

    second = client.put(url, json={"control_images": [images["a2"]]})
    assert second.json()["control_images"] == [images["a2"]]
    assert pairings(client, images["dosed"], experiment) == [images["a2"]]
    # A pairing goes one way.
    assert pairings(client, images["a2"], experiment) == []


@pytest.mark.parametrize("sent", [{}, {"control_images": []}], ids=["left out", "empty"])
def test_naming_none_clears_the_pairings_and_not_the_observations_controls(
    client: TestClient, experiment: dict, images: dict, sent: dict
) -> None:
    url = item_url("Image", images["dosed"])
    client.put(url, json={"control_images": [images["a1"]]})

    res = client.put(url, json=sent)

    assert res.status_code == 200, res.text
    assert res.json()["control_images"] == []
    read = client.get(item_url("Experiment", experiment["id"])).json()
    _, a, b = read["treatment_groups"]
    assert read["treatment_groups"][0]["observations"][1]["controls"] == [a["id"], b["id"]]


def test_two_images_of_one_observation_are_each_paired_with_their_own(
    client: TestClient, experiment: dict, observed: dict, images: dict
) -> None:
    other = upload(client, observed["late"], control_images=[str(images["a2"])]).json()
    client.put(item_url("Image", images["dosed"]), json={"control_images": [images["a1"]]})

    assert pairings(client, images["dosed"], experiment) == [images["a1"]]
    assert pairings(client, other["id"], experiment) == [images["a2"]]


@pytest.fixture
def elsewhere(client: TestClient, study_id: int) -> int:
    """An image of a control in another experiment."""
    res = client.post(
        collection_url("Experiment", study_id), json={"treatment_groups": [untreated()]}
    )
    [group] = res.json()["treatment_groups"]
    return upload(client, group["observations"][0]["id"]).json()["id"]


# What an image may not be shown beside, given the images by name and one of
# another experiment.
REFUSED: dict[str, Callable[[dict, int], list[int]]] = {
    "itself": lambda images, _: [images["dosed"]],
    "an image nothing has": lambda *_: [99999],
    "an image of another experiment": lambda _, elsewhere: [elsewhere],
    "an image of its own group": lambda images, _: [images["early"]],
    "the same image twice": lambda images, _: [images["a1"], images["a1"]],
}


@pytest.mark.parametrize("name", list(REFUSED))
def test_what_an_image_may_not_be_shown_beside(
    client: TestClient, experiment: dict, observed: dict, images: dict, elsewhere: int, name: str
) -> None:
    images["early"] = upload(client, observed["early"]).json()["id"]
    url = item_url("Image", images["dosed"])
    client.put(url, json={"control_images": [images["b1"]]})
    named = REFUSED[name](images, elsewhere)

    res = client.put(url, json={"control_images": named, "magnification": "40x"})

    assert res.status_code == 422, res.text
    [error] = res.json()["detail"]
    assert error["loc"] == ["body", "control_images", len(named) - 1]
    # Nothing of the refused body is kept.
    assert pairings(client, images["dosed"], experiment) == [images["b1"]]


def test_a_refusal_does_not_say_whether_an_image_exists(
    client: TestClient, images: dict, elsewhere: int
) -> None:
    def refused(image_id: int) -> str:
        res = client.put(item_url("Image", images["dosed"]), json={"control_images": [image_id]})
        return res.json()["detail"][0]["msg"].replace(str(image_id), "N")

    assert refused(elsewhere) == refused(99999)


def test_an_image_of_a_group_that_is_no_control_is_not_a_control_image(
    client: TestClient, images: dict
) -> None:
    res = client.put(item_url("Image", images["a1"]), json={"control_images": [images["dosed"]]})

    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "control_images", 0]


class TestOnceAnObservationNamesItsControls:
    """Its images are shown beside images of those controls and no others."""

    @pytest.fixture
    def narrowed(self, client: TestClient, experiment: dict) -> dict:
        """The experiment with the dosed group compared against B alone."""
        sent = as_body("Experiment", experiment)
        *_, b = experiment["treatment_groups"]
        for observation in sent["treatment_groups"][0]["observations"]:
            observation["controls"] = [b["id"]]
        res = put_experiment(client, experiment, sent)
        assert res.status_code == 200, res.text
        return res.json()

    def test_an_image_of_another_control_is_refused(
        self, client: TestClient, observed: dict, images: dict, narrowed: dict
    ) -> None:
        put = client.put(
            item_url("Image", images["dosed"]), json={"control_images": [images["a1"]]}
        )
        sent = upload(client, observed["late"], control_images=[str(images["a1"])])

        for res in (put, sent):
            assert res.status_code == 422, res.text
            assert res.json()["detail"][0]["loc"] == ["body", "control_images", 0]
        assert pairings(client, images["dosed"], narrowed) == []
        # The refused upload left no image.
        read = client.get(item_url("Experiment", narrowed["id"])).json()
        assert [i["id"] for i in read["treatment_groups"][0]["observations"][1]["images"]] == [
            images["dosed"]
        ]

    def test_an_image_of_a_named_control_is_taken(
        self, client: TestClient, images: dict, narrowed: dict
    ) -> None:
        res = client.put(
            item_url("Image", images["dosed"]), json={"control_images": [images["b1"]]}
        )

        assert res.status_code == 200, res.text
        assert pairings(client, images["dosed"], narrowed) == [images["b1"]]

    def test_with_none_named_any_controls_image_is_taken(
        self, client: TestClient, images: dict, narrowed: dict
    ) -> None:
        sent = as_body("Experiment", narrowed)
        for observation in sent["treatment_groups"][0]["observations"]:
            observation["controls"] = []
        assert put_experiment(client, narrowed, sent).status_code == 200

        res = client.put(
            item_url("Image", images["dosed"]),
            json={"control_images": [images["a1"], images["b1"]]},
        )

        assert res.status_code == 200, res.text


class TestDeletingAnImageOthersAreShownBeside:
    @pytest.fixture
    def paired(self, client: TestClient, images: dict) -> dict:
        """The dosed image beside A's first, which is itself beside B's."""
        for image, beside in (("dosed", "a1"), ("a1", "b1")):
            res = client.put(
                item_url("Image", images[image]), json={"control_images": [images[beside]]}
            )
            assert res.status_code == 200, res.text
        return images

    def test_it_is_refused_with_the_images_paired_with_it(
        self, client: TestClient, study_id: int, experiment: dict, paired: dict
    ) -> None:
        before = client.get(item_url("Experiment", experiment["id"])).json()
        history = client.get(f"/api/studies/{study_id}/revisions").json()

        res = client.delete(item_url("Image", paired["a1"]))

        assert res.status_code == 409
        assert res.json() == {
            "detail": {"code": "image_referenced", "referenced_by": [paired["dosed"]]}
        }
        assert client.get(item_url("Experiment", experiment["id"])).json() == before
        assert client.get(f"/api/studies/{study_id}/revisions").json() == history
        assert client.get(item_url("Image", paired["a1"])).status_code == 200

    def test_told_to_it_unpairs_every_image_paired_by_then(
        self, client: TestClient, study_id: int, experiment: dict, observed: dict, paired: dict
    ) -> None:
        url = item_url("Image", paired["a1"])
        assert client.delete(url).json()["detail"]["referenced_by"] == [paired["dosed"]]
        # Another image is paired with it after the refusal, and with A's second.
        later = upload(
            client, observed["late"], control_images=[str(paired["a1"]), str(paired["a2"])]
        ).json()["id"]
        history = client.get(f"/api/studies/{study_id}/revisions").json()

        res = client.delete(url, params={"remove_references": "true"})

        assert res.status_code == 204, res.text
        assert client.get(url).status_code == 404
        read = client.get(item_url("Experiment", experiment["id"])).json()
        # Both images that named it are still there, without it.
        assert paired_in(read, paired["dosed"]) == []
        assert paired_in(read, later) == [paired["a2"]]
        # What it named is untouched, and so is who is compared against whom.
        assert paired_in(read, paired["b1"]) == []
        dose, a, b = read["treatment_groups"]
        assert dose["observations"][1]["controls"] == [a["id"], b["id"]]
        assert len(client.get(f"/api/studies/{study_id}/revisions").json()) == len(history) + 1
        with client.app_state["session_factory"]() as session:
            links = session.execute(select(ImageControlImages)).scalars().all()
        assert [(link.Image_id, link.control_images_id) for link in links] == [
            (later, paired["a2"])
        ]

    def test_an_image_nothing_is_paired_with_needs_no_telling(
        self, client: TestClient, paired: dict
    ) -> None:
        # The dosed image names another, and nothing names it.
        assert client.delete(item_url("Image", paired["dosed"])).status_code == 204
        # With it gone nothing names A's first either, which names B's.
        assert client.delete(item_url("Image", paired["a1"])).status_code == 204
        assert client.get(item_url("Image", paired["b1"])).status_code == 200

    @pytest.mark.parametrize("resource", ["Experiment", "Study"])
    def test_deleting_what_holds_the_images_takes_their_pairings(
        self, client: TestClient, tree: dict, experiment: dict, paired: dict, resource: str
    ) -> None:
        held = {"Experiment": experiment, "Study": tree["Study"]}[resource]

        res = client.delete(item_url(resource, held["id"]), headers=as_seen(experiment))

        assert res.status_code == 204, res.text
        with client.app_state["session_factory"]() as session:
            assert session.execute(select(ImageControlImages)).all() == []
        assert not [path for path in (client.app_state["settings"].upload_dir / "images").iterdir()]
