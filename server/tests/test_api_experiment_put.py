"""An experiment is replaced whole: what the body keeps is changed in place,
what it adds is created, and what it leaves out is deleted.

The caller says which save of the experiment it last read. A request that is
refused changes nothing.
"""

import copy
from collections.abc import Callable

import pytest
from doses import CONTROL, age, dose_response, dosed, untreated
from fastapi.testclient import TestClient
from sqlalchemy import select
from support import (
    PNG,
    as_body,
    as_seen,
    collection_url,
    in_study,
    item_url,
    put_experiment,
    upload,
)
from test_api_controls import ids_in

from zapp_atlas.schema.sqla import ObservationControls


@pytest.fixture
def study_id(tree: dict) -> int:
    return tree["Study"]["id"]


@pytest.fixture
def saved(client: TestClient, study_id: int) -> dict:
    """Two dosed groups and the untreated group their observations name."""
    res = client.post(collection_url("Experiment", study_id), json=dose_response(2))
    assert res.status_code == 201, res.text
    return res.json()


def read(client: TestClient, experiment: dict) -> dict:
    return client.get(item_url("Experiment", experiment["id"])).json()


def revisions(client: TestClient, study_id: int) -> list[dict]:
    return client.get(f"/api/studies/{study_id}/revisions").json()


def pair(client: TestClient, image_id: int, *beside: int) -> None:
    """Have an image shown beside others, and no more."""
    res = client.put(item_url("Image", image_id), json={"control_images": list(beside)})
    assert res.status_code == 200, res.text


def numbered(experiment: dict) -> dict[str, list[int]]:
    """The ids of an experiment's rows, by what they are, in the order held."""
    groups = experiment["treatment_groups"]
    return {
        "groups": [group["id"] for group in groups],
        "exposures": [row["id"] for group in groups for row in group["exposures"]],
        "observations": [row["id"] for group in groups for row in group["observations"]],
    }


def test_saving_an_experiment_as_it_was_read_changes_only_its_count(
    client: TestClient, study_id: int, saved: dict
) -> None:
    before = revisions(client, study_id)

    res = put_experiment(client, saved, as_body("Experiment", saved))

    assert res.status_code == 200, res.text
    after = res.json()
    assert after["edit_version"] == 2
    # The same rows, saying what they said. What a row owns outright (a
    # stressor, a phenotype) is stored again, under an id of its own.
    assert numbered(after) == numbered(saved)
    assert as_body("Experiment", after) == as_body("Experiment", saved)
    assert read(client, saved) == after
    assert len(revisions(client, study_id)) == len(before) + 1


def test_one_save_can_reorder_add_edit_and_remove(
    client: TestClient, study_id: int, saved: dict
) -> None:
    first, second, control = saved["treatment_groups"]
    photographed = first["observations"][1]
    image = upload(client, photographed["id"]).json()
    saved = read(client, saved)

    sent = as_body("Experiment", saved)
    one, two, untreated_group = sent["treatment_groups"]
    # A copy of the first dose, with nothing to say which rows it is.
    duplicate = dosed(10.0)
    for observation in duplicate["observations"]:
        observation["controls"] = [control["id"]]
    # The first group's exposures swap, and it loses its first observation's time.
    one["exposures"].reverse()
    one["observations"].reverse()
    del one["observations"][1]["time"]
    one["observations"][0]["phenotypes"][0]["prevalence"] = 80
    # The second group keeps one exposure, and gains an observation at a time
    # another already has.
    del two["exposures"][0]
    two["observations"].insert(1, {"time": age(5, "day"), "controls": [control["id"]]})
    sent |= {"name": "Ethanol", "treatment_groups": [untreated_group, one, duplicate, two]}

    res = put_experiment(client, saved, sent)

    assert res.status_code == 200, res.text
    after = res.json()
    assert (after["name"], after["edit_version"]) == ("Ethanol", 2)
    moved_control, kept_first, added, kept_second = after["treatment_groups"]

    # Groups: reordered, with a new one between the two that were there.
    assert [moved_control["id"], kept_first["id"], kept_second["id"]] == [
        control["id"],
        first["id"],
        second["id"],
    ]
    assert added["id"] > max(numbered(saved)["groups"])

    # The first group's rows are the same rows, the other way round.
    assert numbered({"treatment_groups": [kept_first]}) == {
        "groups": [first["id"]],
        "exposures": [row["id"] for row in reversed(first["exposures"])],
        "observations": [row["id"] for row in reversed(first["observations"])],
    }
    edited, untimed = kept_first["observations"]
    assert edited["phenotypes"][0]["prevalence"] == 80
    assert untimed["time"] is None

    # The photographed observation still holds its image, and the file.
    assert edited["id"] == photographed["id"]
    assert [held["id"] for held in edited["images"]] == [image["id"]]
    assert client.get(item_url("Image", image["id"])).content == PNG

    # The second group lost an exposure and gained an observation in the middle.
    assert [row["id"] for row in kept_second["exposures"]] == [second["exposures"][1]["id"]]
    old, new, older = kept_second["observations"]
    assert [old["id"], older["id"]] == [row["id"] for row in second["observations"]]
    assert new["id"] > max(numbered(saved)["observations"])
    assert new["time"] == older["time"]

    # The copy is rows of its own, linked to the same control.
    assert not set(numbered({"treatment_groups": [added]})["exposures"]) & set(
        numbered(saved)["exposures"]
    )
    assert [o["controls"] for o in added["observations"]] == [[control["id"]]] * 2

    # Read again, in the study and in the save's revision, it is the same.
    assert read(client, saved) == after
    assert client.get(f"/api/studies/{study_id}").json()["experiments"][-1] == in_study(after)
    latest = revisions(client, study_id)[-1]["version"]
    snapshot = client.get(f"/api/studies/{study_id}/revisions/{latest}").json()["document"]
    assert snapshot["experiments"][-1] == in_study(after)
    assert all(found > 0 for found in ids_in(after))


def test_an_empty_list_removes_everything_in_it(client: TestClient, saved: dict) -> None:
    res = put_experiment(client, saved, {"treatment_groups": []})

    assert res.status_code == 200, res.text
    assert res.json()["treatment_groups"] == []
    assert read(client, saved)["treatment_groups"] == []


def test_a_new_control_and_a_saved_one_are_named_together(client: TestClient, saved: dict) -> None:
    *_, control = saved["treatment_groups"]
    sent = as_body("Experiment", saved)
    sent["treatment_groups"][0]["observations"][0]["controls"] = [control["id"], -1]
    sent["treatment_groups"].append(untreated() | {"id": -1, "control_type": "vehicle_control"})

    res = put_experiment(client, saved, sent)

    assert res.status_code == 200, res.text
    *_, vehicle = res.json()["treatment_groups"]
    assert vehicle["id"] > control["id"]
    observations = res.json()["treatment_groups"][0]["observations"]
    assert observations[0]["controls"] == [control["id"], vehicle["id"]]
    assert observations[1]["controls"] == [control["id"]]
    assert all(found > 0 for found in ids_in(res.json()))


def links(client: TestClient) -> list[tuple[int, int]]:
    """Every observation and control the database holds linked, as it is stored."""
    with client.app_state["session_factory"]() as session:
        rows = session.execute(select(ObservationControls)).scalars().all()
    return sorted((row.Observation_id, row.controls_id) for row in rows)


def test_a_control_can_be_removed_once_nothing_names_it(client: TestClient, saved: dict) -> None:
    first, second, control = saved["treatment_groups"]
    observations = [o["id"] for group in (first, second) for o in group["observations"]]
    assert links(client) == [(observation, control["id"]) for observation in observations]
    sent = as_body("Experiment", saved)
    # Every observation is compared against a new control, and the old one goes.
    for group in sent["treatment_groups"][:2]:
        for observation in group["observations"]:
            observation["controls"] = [-3]
    sent["treatment_groups"][2] = untreated() | {"id": -3}

    res = put_experiment(client, saved, sent)

    assert res.status_code == 200, res.text
    *_, replacement = res.json()["treatment_groups"]
    assert replacement["id"] > control["id"]
    # No link to the group that is gone is left behind.
    assert links(client) == sorted(
        [(observation, replacement["id"]) for observation in observations]
    )

    deleted = client.delete(item_url("Experiment", saved["id"]), headers=as_seen(res.json()))
    assert deleted.status_code == 204
    assert links(client) == []


def test_controls_a_body_leaves_out_are_cleared(client: TestClient, saved: dict) -> None:
    sent = as_body("Experiment", saved)
    del sent["treatment_groups"][0]["observations"][0]["controls"]
    sent["treatment_groups"][0]["observations"][1]["controls"] = []

    after = put_experiment(client, saved, sent).json()

    first, second, _ = after["treatment_groups"]
    assert [o["controls"] for o in first["observations"]] == [[], []]
    assert [o["controls"] for o in second["observations"]] == [
        o["controls"] for o in saved["treatment_groups"][1]["observations"]
    ]


class TestTheVersionACallerSaw:
    def test_each_save_counts_one(self, client: TestClient, saved: dict) -> None:
        sent = as_body("Experiment", saved)

        assert put_experiment(client, saved, sent, seen=1).json()["edit_version"] == 2
        assert put_experiment(client, saved, sent, seen=2).json()["edit_version"] == 3
        assert read(client, saved)["edit_version"] == 3

    @pytest.mark.parametrize("method", ["PUT", "DELETE"])
    def test_a_version_that_has_been_saved_over_is_refused(
        self, client: TestClient, study_id: int, saved: dict, method: str
    ) -> None:
        sent = as_body("Experiment", saved)
        current = put_experiment(client, saved, sent | {"name": "Saved first"}).json()
        history = revisions(client, study_id)

        res = client.request(
            method,
            item_url("Experiment", saved["id"]),
            json=sent | {"name": "Saved late"},
            headers=as_seen(saved),
        )

        assert res.status_code == 412
        assert res.json() == {"detail": {"code": "edit_version_stale"}}
        assert read(client, saved) == current
        assert revisions(client, study_id) == history

    @pytest.mark.parametrize("method", ["PUT", "DELETE"])
    def test_a_request_that_names_no_version_is_refused(
        self, client: TestClient, study_id: int, saved: dict, method: str
    ) -> None:
        history = revisions(client, study_id)

        res = client.request(
            method, item_url("Experiment", saved["id"]), json=as_body("Experiment", saved)
        )

        assert res.status_code == 428
        assert res.json() == {"detail": {"code": "edit_version_required"}}
        assert read(client, saved) == saved
        assert revisions(client, study_id) == history

    @pytest.mark.parametrize("seen", ["0", "-1", "two", "1.5"])
    def test_a_version_is_a_count(self, client: TestClient, saved: dict, seen: str) -> None:
        res = client.put(
            item_url("Experiment", saved["id"]),
            json=as_body("Experiment", saved),
            headers={"If-Experiment-Version": seen},
        )

        assert res.status_code == 422
        assert res.json()["detail"][0]["loc"] == ["header", "If-Experiment-Version"]
        assert read(client, saved) == saved

    @pytest.mark.usefixtures("group")
    def test_an_experiment_that_is_not_there_is_a_404_whatever_is_sent(
        self, client: TestClient
    ) -> None:
        url = item_url("Experiment", 999)
        assert client.put(url, json={"treatment_groups": []}).status_code == 404
        assert client.delete(url).status_code == 404

    def test_deleting_takes_the_version_last_read(self, client: TestClient, saved: dict) -> None:
        url = item_url("Experiment", saved["id"])

        assert client.delete(url, headers=as_seen(saved)).status_code == 204
        assert client.get(url).status_code == 404

    def test_an_upload_is_not_a_save_of_the_experiment(
        self, client: TestClient, study_id: int, saved: dict
    ) -> None:
        before = len(revisions(client, study_id))
        observation = saved["treatment_groups"][0]["observations"][0]["id"]

        image = upload(client, observation).json()
        res = put_experiment(client, saved, as_body("Experiment", saved), seen=1)

        assert res.status_code == 200, res.text
        assert res.json()["edit_version"] == 2
        held = res.json()["treatment_groups"][0]["observations"][0]["images"]
        assert [found["id"] for found in held] == [image["id"]]
        # A revision for the upload and one for the save.
        assert len(revisions(client, study_id)) == before + 2


class TestAnObservationWithImages:
    """A save never deletes an image: it is refused if it would."""

    @pytest.fixture
    def photographed(self, client: TestClient, saved: dict) -> dict:
        """The experiment once the first group's second observation and the
        second group's first each hold an image."""
        first, second, _ = saved["treatment_groups"]
        for observation in (first["observations"][1], second["observations"][0]):
            assert upload(client, observation["id"]).status_code == 201
        return read(client, saved)

    @pytest.mark.parametrize(
        ("leave_out", "holding"),
        [
            (lambda groups: groups[0]["observations"].pop(1), [(0, 1)]),
            (lambda groups: groups.pop(1), [(1, 0)]),
            (lambda groups: groups[0].update(observations=[]), [(0, 1)]),
            (lambda groups: groups.clear(), [(0, 1), (1, 0)]),
        ],
        ids=["an observation", "its group", "every observation", "every group"],
    )
    def test_leaving_it_out_is_refused(
        self,
        client: TestClient,
        study_id: int,
        photographed: dict,
        leave_out: Callable[[list], object],
        holding: list[tuple[int, int]],
    ) -> None:
        sent = as_body("Experiment", photographed)
        # Nothing is left naming a group that goes.
        for group in sent["treatment_groups"]:
            for observation in group["observations"]:
                observation["controls"] = []
        leave_out(sent["treatment_groups"])
        history = revisions(client, study_id)

        res = put_experiment(client, photographed, sent)

        groups = photographed["treatment_groups"]
        assert res.status_code == 409, res.text
        assert res.json() == {
            "detail": {
                "code": "images_would_be_deleted",
                "observation_ids": [groups[g]["observations"][o]["id"] for g, o in holding],
            }
        }
        assert read(client, photographed) == photographed
        assert revisions(client, study_id) == history
        for g, o in holding:
            [image] = groups[g]["observations"][o]["images"]
            assert client.get(item_url("Image", image["id"])).content == PNG

    def test_an_image_uploaded_since_the_caller_read_is_kept_too(
        self, client: TestClient, saved: dict
    ) -> None:
        """The body was made before the upload, and the version has not moved."""
        sent = as_body("Experiment", saved)
        observation = sent["treatment_groups"][2]["observations"].pop()
        assert upload(client, observation["id"]).status_code == 201

        res = put_experiment(client, saved, sent)

        assert res.status_code == 409
        assert res.json()["detail"]["observation_ids"] == [observation["id"]]

    def test_once_its_images_are_deleted_it_can_be_left_out(
        self, client: TestClient, photographed: dict
    ) -> None:
        sent = as_body("Experiment", photographed)
        observation = sent["treatment_groups"][0]["observations"].pop(1)
        [image] = photographed["treatment_groups"][0]["observations"][1]["images"]

        assert client.delete(item_url("Image", image["id"])).status_code == 204
        res = put_experiment(client, photographed, sent)

        assert res.status_code == 200, res.text
        assert observation["id"] not in numbered(res.json())["observations"]

    def test_an_upload_to_an_observation_a_save_removed_finds_nothing(
        self, client: TestClient, saved: dict
    ) -> None:
        sent = as_body("Experiment", saved)
        observation = sent["treatment_groups"][2]["observations"].pop()

        assert put_experiment(client, saved, sent).status_code == 200

        assert upload(client, observation["id"]).status_code == 404

    def test_the_experiment_can_still_be_deleted_whole(
        self, client: TestClient, photographed: dict
    ) -> None:
        url = item_url("Experiment", photographed["id"])
        images = [
            image["id"]
            for group in photographed["treatment_groups"]
            for observation in group["observations"]
            for image in observation["images"]
        ]
        files = client.app_state["settings"].upload_dir / "images"

        def stored() -> list[int]:
            # Each file has its content type in another beside it.
            return sorted(int(path.name) for path in files.iterdir() if not path.suffix)

        assert stored() == images

        stale = client.delete(url, headers={"If-Experiment-Version": "7"})
        assert stale.status_code == 412
        assert stored() == images

        assert client.delete(url, headers=as_seen(photographed)).status_code == 204
        assert list(files.iterdir()) == []
        for image in images:
            assert client.get(item_url("Image", image)).status_code == 404

    def test_what_is_made_afterwards_is_numbered_past_what_was_deleted(
        self, client: TestClient, study_id: int, photographed: dict
    ) -> None:
        gone = numbered(photographed)
        images = [
            image["id"]
            for group in photographed["treatment_groups"]
            for observation in group["observations"]
            for image in observation["images"]
        ]
        client.delete(item_url("Experiment", photographed["id"]), headers=as_seen(photographed))

        again = client.post(collection_url("Experiment", study_id), json=dose_response(2)).json()

        assert again["id"] > photographed["id"]
        for kind, ids in numbered(again).items():
            assert min(ids) > max(gone[kind]), kind
        # An upload still on its way to an observation that is gone lands nowhere.
        assert upload(client, gone["observations"][0]).status_code == 404
        fresh = upload(client, numbered(again)["observations"][0]).json()
        assert fresh["id"] > max(images)
        # Nor does a late request for a deleted image reach the new one.
        for image in images:
            assert client.delete(item_url("Image", image)).status_code == 404
        assert client.get(item_url("Image", fresh["id"])).content == PNG


class TestAnImagePairedWithAControlsImage:
    """An image shown beside a control's image stays paired through a save,
    and a save that would make the pairing a wrong one is refused."""

    @pytest.fixture
    def paired(self, client: TestClient, study_id: int) -> dict:
        """A dosed group and two controls, the dosed group's image paired with
        the first control's."""
        groups = [dosed(10.0), untreated(), untreated() | {"id": -2}]
        for observation in groups[0]["observations"]:
            observation["controls"] = [-1, -2]
        res = client.post(collection_url("Experiment", study_id), json={"treatment_groups": groups})
        assert res.status_code == 201, res.text
        treated, *controls = res.json()["treatment_groups"]
        image, *beside = (
            upload(client, group["observations"][-1]["id"]).json()["id"]
            for group in (treated, *controls)
        )
        pair(client, image, beside[0])
        return read(client, res.json())

    @staticmethod
    def pairing(experiment: dict) -> dict[str, int]:
        treated, first, *_ = experiment["treatment_groups"]
        [image] = treated["observations"][-1]["images"]
        [beside] = first["observations"][-1]["images"]
        assert image["control_images"] == [beside["id"]]
        return {"image_id": image["id"], "control_image_id": beside["id"]}

    def refused(self, client: TestClient, study_id: int, paired: dict, sent: dict) -> None:
        history = revisions(client, study_id)

        res = put_experiment(client, paired, sent)

        assert res.status_code == 409, res.text
        assert res.json() == {
            "detail": {"code": "control_pairing_invalid", "pairings": [self.pairing(paired)]}
        }
        assert read(client, paired) == paired
        assert revisions(client, study_id) == history

    def test_a_save_leaves_the_pairing_as_it_is(self, client: TestClient, paired: dict) -> None:
        res = put_experiment(client, paired, as_body("Experiment", paired))

        assert res.status_code == 200, res.text
        assert self.pairing(res.json()) == self.pairing(paired)

    def test_the_controls_cannot_be_narrowed_to_leave_its_control_out(
        self, client: TestClient, study_id: int, paired: dict
    ) -> None:
        *_, second = paired["treatment_groups"]
        sent = as_body("Experiment", paired)
        sent["treatment_groups"][0]["observations"][-1]["controls"] = [second["id"]]

        self.refused(client, study_id, paired, sent)

        # With the pairing gone, the same save is taken.
        image = self.pairing(paired)["image_id"]
        pair(client, image)
        after = put_experiment(client, paired, sent)
        assert after.status_code == 200, after.text
        assert after.json()["treatment_groups"][0]["observations"][-1]["controls"] == [second["id"]]

    @pytest.mark.parametrize("cleared", [[], None], ids=["empty", "left out"])
    def test_clearing_the_controls_keeps_the_pairing(
        self, client: TestClient, paired: dict, cleared: list | None
    ) -> None:
        sent = as_body("Experiment", paired)
        for observation in sent["treatment_groups"][0]["observations"]:
            if cleared is None:
                del observation["controls"]
            else:
                observation["controls"] = cleared

        res = put_experiment(client, paired, sent)

        assert res.status_code == 200, res.text
        assert [o["controls"] for o in res.json()["treatment_groups"][0]["observations"]] == [
            [],
            [],
        ]
        assert self.pairing(res.json()) == self.pairing(paired)

    def test_its_control_cannot_stop_being_one(
        self, client: TestClient, study_id: int, paired: dict
    ) -> None:
        sent = as_body("Experiment", paired)
        # Nothing names the first control, so only the pairing holds it to being one.
        for observation in sent["treatment_groups"][0]["observations"]:
            observation["controls"] = []
        sent["treatment_groups"][1]["control_type"] = None

        self.refused(client, study_id, paired, sent)

    def test_another_control_may_come_and_go(self, client: TestClient, paired: dict) -> None:
        sent = as_body("Experiment", paired)
        sent["treatment_groups"][0]["observations"][-1]["controls"].append(-3)
        sent["treatment_groups"].append(untreated() | {"id": -3})

        res = put_experiment(client, paired, sent)

        assert res.status_code == 200, res.text
        assert self.pairing(res.json()) == self.pairing(paired)


FIRST = ("treatment_groups", 0)

# What makes a request one that is refused, and where the refusal says the
# problem is. Each is given the body that would save the experiment as it
# stands, and the id of a group saved in another experiment.
REFUSALS: dict[str, tuple[Callable[[dict, int], object], tuple[str | int, ...]]] = {
    "only the experiment's own fields": (
        lambda sent, _: sent.pop("treatment_groups"),
        ("treatment_groups",),
    ),
    "no list of groups": (
        lambda sent, _: sent.update(treatment_groups=None),
        ("treatment_groups",),
    ),
    "a group with no list of observations": (
        lambda sent, _: sent["treatment_groups"][0].pop("observations"),
        (*FIRST, "observations"),
    ),
    "a group with no list of exposures": (
        lambda sent, _: sent["treatment_groups"][0].update(exposures=None),
        (*FIRST, "exposures"),
    ),
    "a group saved in another experiment": (
        lambda sent, elsewhere: sent["treatment_groups"][0].update(id=elsewhere),
        (*FIRST, "id"),
    ),
    "a group that was never saved": (
        lambda sent, _: sent["treatment_groups"][2].update(id=99999),
        ("treatment_groups", 2, "id"),
    ),
    "a group twice": (
        lambda sent, _: sent["treatment_groups"].append(sent["treatment_groups"][0]),
        ("treatment_groups", 3, "id"),
    ),
    "an exposure moved to another group": (
        lambda sent, _: sent["treatment_groups"][1]["exposures"].append(
            sent["treatment_groups"][0]["exposures"].pop()
        ),
        ("treatment_groups", 1, "exposures", 2, "id"),
    ),
    "an observation moved to another group": (
        lambda sent, _: sent["treatment_groups"][2]["observations"].insert(
            0, sent["treatment_groups"][0]["observations"].pop(0)
        ),
        ("treatment_groups", 2, "observations", 0, "id"),
    ),
    "an observation twice": (
        lambda sent, _: sent["treatment_groups"][0]["observations"].append(
            sent["treatment_groups"][0]["observations"][0]
        ),
        (*FIRST, "observations", 2, "id"),
    ),
    "a control that is removed": (
        lambda sent, _: sent["treatment_groups"].pop(),
        (*FIRST, "observations", 0, "controls", 0),
    ),
    "a control that stops being one": (
        lambda sent, _: sent["treatment_groups"][2].update(control_type=None),
        (*FIRST, "observations", 0, "controls", 0),
    ),
    "a control saved in another experiment": (
        lambda sent, elsewhere: sent["treatment_groups"][0]["observations"][0].update(
            controls=[elsewhere]
        ),
        (*FIRST, "observations", 0, "controls", 0),
    ),
    "a key nothing declares": (
        lambda sent, _: sent["treatment_groups"][0]["observations"][0].update(controls=[CONTROL]),
        (*FIRST, "observations", 0, "controls", 0),
    ),
    "an exposure that ends before it starts": (
        lambda sent, _: sent["treatment_groups"][1]["exposures"][1].update(
            exposure_start_time=age(5, "day"), exposure_end_time=age(6, "hour")
        ),
        ("treatment_groups", 1, "exposures", 1, "exposure_end_time"),
    ),
    "a term no ontology has, in the last row": (
        lambda sent, _: sent["treatment_groups"][2]["observations"][0].update(
            phenotypes=[{"phenotype_term_id": {"term_uri": "ZP:9999999"}}]
        ),
        (
            "treatment_groups",
            2,
            "observations",
            0,
            "phenotypes",
            0,
            "phenotype_term_id",
            "term_uri",
        ),
    ),
}


@pytest.mark.parametrize("name", list(REFUSALS))
def test_a_body_that_is_refused_changes_nothing(
    client: TestClient, tree: dict, study_id: int, saved: dict, name: str
) -> None:
    spoil, loc = REFUSALS[name]
    sent = as_body("Experiment", saved)
    # An edit beside the fault, which must not be kept either.
    sent["name"] = "Renamed"
    sent["treatment_groups"][1]["rearing_condition_comment"] = "Edited"
    spoil(sent, tree["TreatmentGroup"]["id"])
    history = revisions(client, study_id)

    res = put_experiment(client, saved, sent)

    assert res.status_code == 422, res.text
    assert res.json()["detail"][0]["loc"] == ["body", *loc]
    assert read(client, saved) == saved
    assert revisions(client, study_id) == history
    # The version the caller read is still the one to save with.
    assert put_experiment(client, saved, as_body("Experiment", saved)).status_code == 200


@pytest.mark.parametrize(("start", "end"), [((6, "hour"), (5, "day")), ((24, "hour"), (1, "day"))])
def test_an_exposures_ages_are_checked_when_it_is_saved_again(
    client: TestClient, saved: dict, start: tuple[float, str], end: tuple[float, str]
) -> None:
    sent = as_body("Experiment", saved)
    exposure = sent["treatment_groups"][0]["exposures"][0]
    exposure |= {"exposure_start_time": age(*start), "exposure_end_time": age(*end)}
    del exposure["exposure_start_stage"]

    res = put_experiment(client, saved, sent)

    assert res.status_code == 200, res.text
    stored = res.json()["treatment_groups"][0]["exposures"][0]
    assert (stored["exposure_start_time"], stored["exposure_end_time"]) == (age(*start), age(*end))


def test_saving_a_study_leaves_its_experiments_as_they_are(
    client: TestClient, tree: dict, study_id: int, saved: dict
) -> None:
    study = client.get(f"/api/studies/{study_id}").json()
    sent = as_body("Study", study) | {"description": "Described again."}

    res = client.put(f"/api/studies/{study_id}", json=sent)

    assert res.status_code == 200, res.text
    assert res.json()["experiments"] == study["experiments"]
    assert read(client, saved) == saved


def test_a_refused_id_does_not_say_whether_the_row_exists(
    client: TestClient, tree: dict, saved: dict
) -> None:
    def refused(group_id: int) -> str:
        sent = copy.deepcopy(as_body("Experiment", saved))
        sent["treatment_groups"][0]["id"] = group_id
        [error] = put_experiment(client, saved, sent).json()["detail"]
        return error["msg"].replace(str(group_id), "N")

    assert refused(tree["TreatmentGroup"]["id"]) == refused(99999)
