"""Every save beneath a study is recorded as a snapshot of the whole study."""

from fastapi.testclient import TestClient
from support import (
    CURATOR,
    OUTSIDER,
    add_experiment,
    as_seen,
    body,
    item_url,
    make_tree,
    signin,
    signout,
)


def _revisions(client: TestClient, study_id: int) -> list[dict]:
    res = client.get(f"/api/studies/{study_id}/revisions")
    assert res.status_code == 200, res.text
    return res.json()


def _document(client: TestClient, study_id: int, version: int) -> dict:
    res = client.get(f"/api/studies/{study_id}/revisions/{version}")
    assert res.status_code == 200, res.text
    return res.json()["document"]


def test_each_save_adds_a_revision_saying_who_made_it(client: TestClient, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    # One for the study, and one for the experiment created in it.
    revisions = _revisions(client, study_id)
    assert [r["version"] for r in revisions] == [1, 2]
    assert {r["saved_by"] for r in revisions} == {f"ORCID:{CURATOR}"}
    assert all(r["created_at"] for r in revisions)


def test_a_revision_holds_the_whole_study_as_it_stood(client: TestClient, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    assert _document(client, study_id, 1)["experiments"] in (None, [])
    assert _document(client, study_id, 2) == client.get(item_url("Study", study_id)).json()


def test_a_save_beneath_a_study_is_a_revision_of_the_study(client: TestClient, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    added = add_experiment(client, study_id, rearing_condition_comment="kept at 30 degrees")
    assert added.status_code == 201, added.text

    _, second = _document(client, study_id, 3)["experiments"]
    assert second["treatment_groups"][0]["rearing_condition_comment"] == "kept at 30 degrees"
    # And the earlier snapshot still says what was true then.
    assert len(_document(client, study_id, 2)["experiments"]) == 1


def test_deleting_an_experiment_is_a_revision_without_it(client: TestClient, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    experiment = tree["Experiment"]
    client.delete(item_url("Experiment", experiment["id"]), headers=as_seen(experiment))

    assert _document(client, study_id, 3)["experiments"] in (None, [])


def test_uploading_an_image_is_a_revision(client: TestClient, tree: dict) -> None:
    client.post(
        f"/api/observations/{tree['Observation']['id']}/images",
        files={"file": ("fish.png", b"\x89PNG\r\n\x1a\n a picture", "image/png")},
    )
    study_id = tree["Study"]["id"]
    assert len(_revisions(client, study_id)) == 3
    [experiment] = _document(client, study_id, 3)["experiments"]
    assert len(experiment["treatment_groups"][0]["observations"][0]["images"]) == 1


def test_a_refused_save_leaves_no_revision(client: TestClient, group: int, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    refused = add_experiment(client, study_id, exposures=[{"stressors": [{}]}])
    assert refused.status_code == 422

    client.post("/api/studies", json=body("Study", group) | {"nickname": "taken"})
    clash = client.put(
        item_url("Study", study_id), json=body("Study", group) | {"nickname": "taken"}
    )
    assert clash.status_code == 409

    assert len(_revisions(client, study_id)) == 2


def test_an_unknown_revision_is_a_404(client: TestClient, tree: dict) -> None:
    assert client.get(f"/api/studies/{tree['Study']['id']}/revisions/99").status_code == 404


def test_a_deleted_studys_history_goes_with_it(client: TestClient, group: int, tree: dict) -> None:
    study_id = tree["Study"]["id"]
    client.delete(item_url("Study", study_id))
    assert client.get(f"/api/studies/{study_id}/revisions").status_code == 404

    # A study created afterwards starts its own history from 1.
    again = client.post("/api/studies", json=body("Study", group)).json()
    assert [r["version"] for r in _revisions(client, again["id"])] == [1]


def test_the_history_of_a_draft_is_as_private_as_the_draft(client: TestClient, group: int) -> None:
    study_id = make_tree(client, group, status="draft")["Study"]["id"]
    assert len(_revisions(client, study_id)) == 2

    for who in (None, OUTSIDER):
        signout(client)
        if who is not None:
            signin(client, who)
        assert client.get(f"/api/studies/{study_id}/revisions").status_code == 404
        assert client.get(f"/api/studies/{study_id}/revisions/1").status_code == 404
