"""What a request body may say, and what is left to the server.

The ``Input`` models are generated from the API layout. These tests hold them
to it and try their rules over HTTP.
"""

import pytest
from fastapi.testclient import TestClient
from support import body, collection_url, experiment_body

from zapp_atlas.api.layout import BODIES, RECONCILED, layout
from zapp_atlas.schema import models

# Every class a generated body is made of.
IN_A_BODY = sorted({*BODIES, *(found for root in BODIES for found in layout().within(root))})

# What is not the id of a row, though some of it could be read as one, and
# the last is larger than any id the database can hold.
NOT_AN_ID = [0, True, 1.0, "1", 2**63]


def _model(class_name: str) -> type:
    """What a body gives for a class: its Input, or its own model where they are the same."""
    return getattr(models, f"{class_name}Input", getattr(models, class_name))


def _refused_at(res, *loc: object) -> bool:
    return res.status_code == 422 and ["body", *loc] in [e["loc"] for e in res.json()["detail"]]


@pytest.fixture
def experiments(tree: dict) -> str:
    return collection_url("Experiment", tree["Study"]["id"])


@pytest.mark.parametrize("class_name", IN_A_BODY)
def test_a_body_has_the_slots_the_layout_says_it_carries(class_name: str) -> None:
    model = _model(class_name)
    carried = {slot.name for slot in layout().body_slots(class_name)}

    assert set(model.model_fields) == carried | ({"id"} if class_name in RECONCILED else set())
    assert model.model_config["extra"] == "forbid"
    # A slot goes by its own name only, never by where a row keeps it.
    assert all(field.validation_alias is None for field in model.model_fields.values())


def test_a_class_has_an_input_only_where_its_body_differs_from_its_model() -> None:
    for class_name in IN_A_BODY:
        differs = set(getattr(models, class_name).model_fields) != set(
            _model(class_name).model_fields
        )
        assert hasattr(models, f"{class_name}Input") == (differs or class_name in RECONCILED)
    assert not hasattr(models, "FishTankEntryInput")


def test_a_group_is_saved_with_its_exposures_and_its_observations() -> None:
    assert {"exposures", "observations"} <= set(models.TreatmentGroupInput.model_fields)
    assert models.ExposureEventInput.model_fields["exposure_start_time"].annotation == (
        models.DevelopmentalTime | None
    )


@pytest.mark.parametrize(
    "path",
    [
        ("treatment_groups",),
        ("treatment_groups", 0, "exposures"),
        ("treatment_groups", 0, "observations"),
    ],
)
@pytest.mark.parametrize("left_out", [True, False])
def test_a_list_of_rows_that_keep_their_ids_is_always_given(
    client: TestClient, experiments: str, path: tuple, left_out: bool
) -> None:
    made = experiment_body()
    holder = made
    for step in path[:-1]:
        holder = holder[step]
    if left_out:
        del holder[path[-1]]
    else:
        holder[path[-1]] = None

    assert _refused_at(client.post(experiments, json=made), *path)


def test_a_list_of_rows_that_keep_their_ids_may_be_empty(
    client: TestClient, experiments: str
) -> None:
    assert client.post(experiments, json={"treatment_groups": []}).status_code == 201
    assert client.post(experiments, json=experiment_body()).status_code == 201


@pytest.mark.parametrize("value", [*NOT_AN_ID, -1])
def test_a_study_names_its_group_by_id(client: TestClient, group: int, value: object) -> None:
    res = client.post("/api/studies", json=body("Study", group) | {"research_group": value})
    assert _refused_at(res, "research_group")


@pytest.mark.parametrize("value", NOT_AN_ID)
def test_an_entry_says_which_row_it_is_by_id(
    client: TestClient, experiments: str, value: object
) -> None:
    for made, path in (
        (experiment_body(id=value), ("treatment_groups", 0, "id")),
        (experiment_body(exposures=[{"id": value}]), ("treatment_groups", 0, "exposures", 0, "id")),
        (
            experiment_body(observations=[{"id": value}]),
            ("treatment_groups", 0, "observations", 0, "id"),
        ),
        (
            experiment_body(observations=[{"controls": [value]}]),
            ("treatment_groups", 0, "observations", 0, "controls", 0),
        ),
    ):
        assert _refused_at(client.post(experiments, json=made), *path), path


def test_only_a_group_is_given_a_key(client: TestClient, experiments: str) -> None:
    """A group may be named as a control by the request that creates it."""
    keyed = client.post(experiments, json=experiment_body(id=-1))
    assert keyed.status_code == 201, keyed.text
    [saved] = keyed.json()["treatment_groups"]
    assert saved["id"] > 0

    assert _refused_at(
        client.post(experiments, json=experiment_body(exposures=[{"id": -1}])),
        *("treatment_groups", 0, "exposures", 0, "id"),
    )
    assert _refused_at(
        client.post(experiments, json=experiment_body(observations=[{"id": -1}])),
        *("treatment_groups", 0, "observations", 0, "id"),
    )


def test_only_the_rows_that_keep_their_ids_say_which_they_are(
    client: TestClient, experiments: str
) -> None:
    assert _refused_at(client.post(experiments, json=experiment_body() | {"id": 1}), "id")
    assert _refused_at(
        client.post(experiments, json=experiment_body(fish={"id": 1, "background_name": "AB"})),
        *("treatment_groups", 0, "fish", "id"),
    )
    assert _refused_at(
        client.post(experiments, json=experiment_body(exposures=[{"stressors": [{"id": 1}]}])),
        *("treatment_groups", 0, "exposures", 0, "stressors", 0, "id"),
    )


def test_a_body_sets_nothing_the_server_sets(
    client: TestClient, group: int, experiments: str
) -> None:
    study = body("Study", group)
    for name, value in (
        ("id", 1),
        ("annotators", ["ORCID:0000-0002-1825-0097"]),
        ("experiments", []),
        ("research_group_id", group),
    ):
        assert _refused_at(client.post("/api/studies", json=study | {name: value}), name), name

    assert _refused_at(
        client.post(experiments, json=experiment_body() | {"edit_version": 1}), "edit_version"
    )
    assert _refused_at(
        client.post(
            experiments,
            json=experiment_body(fish={"background_name": "AB", "genotype_zfin_id": "ZFIN:1"}),
        ),
        *("treatment_groups", 0, "fish", "genotype_zfin_id"),
    )
    for name in ("images", "controls_id"):
        assert _refused_at(
            client.post(experiments, json=experiment_body(observations=[{name: []}])),
            *("treatment_groups", 0, "observations", 0, name),
        ), name


def test_an_observation_may_say_it_has_no_controls(client: TestClient, experiments: str) -> None:
    res = client.post(experiments, json=experiment_body(observations=[{"controls": []}]))
    assert res.status_code == 201, res.text
    [saved] = res.json()["treatment_groups"]
    assert saved["observations"][0]["controls"] == []


def test_controls_cannot_be_set_yet(client: TestClient, experiments: str) -> None:
    made = experiment_body(observations=[{"controls": [-1]}])
    made["treatment_groups"].append(
        {"id": -1, "control_type": "negative_control", "exposures": [], "observations": []}
    )
    res = client.post(experiments, json=made)
    assert res.status_code == 422
    assert res.json()["detail"][0]["type"] == "schema_rule"
