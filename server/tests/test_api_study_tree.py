"""The study tree over HTTP: each resource is created, read and deleted as a unit."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from support import (
    CURATOR,
    JSON_RESOURCES,
    OUTSIDER,
    add_experiment,
    as_seen,
    body,
    carried,
    collection_url,
    comparable,
    experiment_body,
    in_study,
    item_url,
    make_group,
    make_tree,
    signin,
    signout,
)

from zapp_atlas.api.layout import RESOURCES


@pytest.mark.parametrize("resource", JSON_RESOURCES)
def test_a_resource_reads_back_as_it_was_created(
    client: TestClient, group: int, tree: dict, resource: str
) -> None:
    read = client.get(item_url(resource, tree[resource]["id"]))
    assert read.status_code == 200
    assert carried(resource, read.json()) == comparable(body(resource, group))


def test_reading_a_study_returns_the_whole_tree(client: TestClient, tree: dict) -> None:
    study = client.get(item_url("Study", tree["Study"]["id"])).json()
    [experiment] = study["experiments"]
    [treatment_group] = experiment["treatment_groups"]
    [exposure] = treatment_group["exposures"]
    [observation] = treatment_group["observations"]
    assert exposure["id"] == tree["ExposureEvent"]["id"]
    assert observation["id"] == tree["Observation"]["id"]
    assert observation["phenotypes"]


def test_put_replaces_a_study_and_leaves_its_experiments_alone(
    client: TestClient, group: int, tree: dict
) -> None:
    url = item_url("Study", tree["Study"]["id"])
    sparse = body("Study", group, full=False)

    res = client.put(url, json=sparse)

    assert res.status_code == 200, res.text
    stored = carried("Study", client.get(url).json())
    assert stored == dict.fromkeys(stored) | comparable(sparse)
    assert client.get(url).json()["experiments"] == [in_study(tree["Experiment"])]


@pytest.mark.parametrize("resource", JSON_RESOURCES)
def test_delete_takes_everything_beneath_a_resource(
    client: TestClient, tree: dict, resource: str
) -> None:
    res = client.delete(
        item_url(resource, tree[resource]["id"]), headers=as_seen(tree["Experiment"])
    )
    assert res.status_code == 204

    at_or_below = JSON_RESOURCES[JSON_RESOURCES.index(resource) :]
    for other in JSON_RESOURCES:
        expected = 404 if other in at_or_below else 200
        assert client.get(item_url(other, tree[other]["id"])).status_code == expected


def test_a_body_may_not_carry_the_resource_beneath_it(
    client: TestClient, group: int, tree: dict
) -> None:
    """A resource is saved through its own routes, never inside the one that holds it."""
    study = client.post("/api/studies", json={**body("Study", group), "experiments": []})
    assert study.status_code == 422

    experiment = client.post(
        collection_url("Experiment", tree["Study"]["id"]),
        json=experiment_body(observations=[{"images": []}]),
    )
    assert experiment.status_code == 422


def test_a_missing_row_is_a_404(client: TestClient, group: int) -> None:
    for resource in JSON_RESOURCES:
        assert client.get(item_url(resource, 999)).status_code == 404
        assert client.delete(item_url(resource, 999)).status_code == 404
    assert client.put(item_url("Study", 999), json=body("Study", group)).status_code == 404


# -- studies ---------------------------------------------------------------


def test_listing_studies_gives_summaries(client: TestClient, tree: dict) -> None:
    [listed] = client.get("/api/studies").json()
    study = client.get(item_url("Study", tree["Study"]["id"])).json()
    assert listed == {name: value for name, value in study.items() if name != "experiments"}


def test_listing_studies_does_not_read_their_experiments(client: TestClient, tree: dict) -> None:
    statements: list[str] = []

    def record(_connection, _cursor, statement: str, *_rest: object) -> None:
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        client.get("/api/studies")
        listing, statements = statements, []
        client.get(item_url("Study", tree["Study"]["id"]))
    finally:
        event.remove(Engine, "before_cursor_execute", record)

    assert listing
    assert not any('"Experiment"' in statement for statement in listing)
    assert any('"Experiment"' in statement for statement in statements)


def test_studies_can_be_listed_by_research_group(client: TestClient, tree: dict) -> None:
    other = make_group(client, "Other Lab")
    client.post("/api/studies", json=body("Study", other))

    listed = client.get("/api/studies", params={"research_group": other}).json()
    assert [study["research_group"] for study in listed] == [other]
    assert len(client.get("/api/studies").json()) == 2


def test_a_nickname_is_unique_within_a_research_group(client: TestClient, group: int) -> None:
    named = {"research_group": group, "status": "draft", "nickname": "BPA pilot"}
    assert client.post("/api/studies", json=named).status_code == 201

    again = client.post("/api/studies", json=named)
    assert again.status_code == 409
    assert "nickname" in again.json()["detail"]

    other = make_group(client, "Other Lab")
    assert client.post("/api/studies", json={**named, "research_group": other}).status_code == 201


def test_a_nickname_is_at_most_200_characters(client: TestClient, group: int) -> None:
    res = client.post("/api/studies", json={**body("Study", group), "nickname": "x" * 201})
    assert res.status_code == 422


def test_a_schema_rule_is_a_422(client: TestClient, group: int, tree: dict) -> None:
    unnamed = client.post("/api/studies", json={"research_group": group, "status": "draft"})
    assert unnamed.status_code == 422
    assert unnamed.json()["detail"][0]["type"] == "schema_rule"

    study_id = tree["Study"]["id"]
    unidentified = add_experiment(
        client, study_id, exposures=[{"stressors": [{"manufacturer": "sigma_aldrich"}]}]
    )
    assert unidentified.status_code == 422
    # And nothing of the experiment was kept.
    assert client.get(item_url("Study", study_id)).json()["experiments"] == [
        in_study(tree["Experiment"])
    ]


# -- who may do what -------------------------------------------------------


def test_anyone_may_read(client: TestClient, tree: dict) -> None:
    signout(client)
    for resource in JSON_RESOURCES:
        assert client.get(item_url(resource, tree[resource]["id"])).status_code == 200
    assert client.get("/api/studies").status_code == 200


@pytest.mark.parametrize(("who", "status"), [(None, 401), (OUTSIDER, 403)])
def test_only_a_member_of_the_studys_group_may_write(
    client: TestClient, group: int, tree: dict, who: str | None, status: int
) -> None:
    signout(client)
    if who is not None:
        signin(client, who)
    study = item_url("Study", tree["Study"]["id"])
    experiment = item_url("Experiment", tree["Experiment"]["id"])

    assert client.put(study, json=body("Study", group)).status_code == status
    assert client.delete(study).status_code == status
    assert add_experiment(client, tree["Study"]["id"]).status_code == status
    assert client.delete(experiment).status_code == status

    signin(client, CURATOR)
    assert client.get(study).status_code == 200
    assert client.get(experiment).status_code == 200


def test_a_study_can_only_be_created_in_a_group_the_caller_belongs_to(
    client: TestClient, group: int
) -> None:
    signin(client, OUTSIDER)
    assert client.post("/api/studies", json=body("Study", group)).status_code == 403
    signout(client)
    assert client.post("/api/studies", json=body("Study", group)).status_code == 401


def test_moving_a_study_takes_membership_of_both_groups(
    client: TestClient, group: int, tree: dict
) -> None:
    signin(client, OUTSIDER)
    theirs = make_group(client, "Their Lab")
    signin(client, CURATOR)
    url = item_url("Study", tree["Study"]["id"])

    assert client.put(url, json=body("Study", theirs)).status_code == 403
    assert client.get(url).json()["research_group"] == group

    mine = make_group(client, "My Other Lab")
    assert client.put(url, json=body("Study", mine)).status_code == 200


# -- annotators ------------------------------------------------------------


def test_a_study_names_whoever_has_saved_to_it(client: TestClient, group: int, tree: dict) -> None:
    url = item_url("Study", tree["Study"]["id"])
    assert client.get(url).json()["annotators"] == [f"ORCID:{CURATOR}"]

    added = client.post(
        f"/api/research-groups/{group}/members",
        json={"member": f"ORCID:{OUTSIDER}", "role": "member"},
    )
    assert added.status_code == 201, added.text
    signin(client, OUTSIDER)
    # A save anywhere in the study counts, and saving twice adds a person once.
    for _ in range(2):
        assert add_experiment(client, tree["Study"]["id"]).status_code == 201

    assert sorted(client.get(url).json()["annotators"]) == sorted(
        [f"ORCID:{CURATOR}", f"ORCID:{OUTSIDER}"]
    )


def test_a_request_cannot_say_who_annotated(client: TestClient, group: int) -> None:
    claimed = body("Study", group) | {"annotators": ["ORCID:0000-0000-0000-0000"]}
    assert client.post("/api/studies", json=claimed).status_code == 422


# -- drafts ----------------------------------------------------------------


@pytest.fixture
def draft(client: TestClient, group: int) -> dict[str, dict]:
    """A draft study with an experiment in it, and an image at the bottom."""
    made = make_tree(client, group, status="draft")
    upload = client.post(
        f"/api/observations/{made['Observation']['id']}/images",
        files={"file": ("fish.png", b"\x89PNG\r\n\x1a\n a picture", "image/png")},
    )
    assert upload.status_code == 201, upload.text
    return made | {"Image": upload.json()}


@pytest.mark.parametrize("who", [None, OUTSIDER])
def test_nothing_in_a_draft_study_can_be_read_from_outside_its_group(
    client: TestClient, group: int, draft: dict, who: str | None
) -> None:
    signout(client)
    if who is not None:
        signin(client, who)

    for resource in RESOURCES:
        assert client.get(item_url(resource, draft[resource]["id"])).status_code == 404, resource
    assert client.get("/api/studies").json() == []
    assert client.get("/api/studies", params={"research_group": group}).json() == []


def test_an_outsider_cannot_tell_a_draft_exists_by_writing_to_it(
    client: TestClient, group: int, draft: dict
) -> None:
    signin(client, OUTSIDER)
    for resource in RESOURCES:
        assert client.delete(item_url(resource, draft[resource]["id"])).status_code == 404, resource
    study = item_url("Study", draft["Study"]["id"])
    assert client.put(study, json=body("Study", group)).status_code == 404
    assert add_experiment(client, draft["Study"]["id"]).status_code == 404
    assert client.put(item_url("Image", draft["Image"]["id"]), json={}).status_code == 404
    upload = client.post(
        f"/api/observations/{draft['Observation']['id']}/images",
        files={"file": ("fish.png", b"\x89PNG\r\n\x1a\n a picture", "image/png")},
    )
    assert upload.status_code == 404


def test_members_see_and_edit_their_drafts(client: TestClient, group: int, draft: dict) -> None:
    for resource in RESOURCES:
        assert client.get(item_url(resource, draft[resource]["id"])).status_code == 200, resource
    assert [study["id"] for study in client.get("/api/studies").json()] == [draft["Study"]["id"]]
    assert add_experiment(client, draft["Study"]["id"]).status_code == 201


def test_publishing_a_study_opens_everything_beneath_it(
    client: TestClient, group: int, draft: dict
) -> None:
    url = item_url("Study", draft["Study"]["id"])
    assert client.put(url, json=body("Study", group, status="published")).status_code == 200

    signout(client)
    for resource in RESOURCES:
        assert client.get(item_url(resource, draft[resource]["id"])).status_code == 200, resource
    assert len(client.get("/api/studies").json()) == 1
