"""An experiment is created whole, with each observation linked to the
treatment groups it is compared against.

A group that is not saved yet is named by a key below zero that its own entry
declares. Nothing of a request that is refused is stored.
"""

import copy
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from support import collection_url, in_study, item_url

from zapp_atlas.schema.sqla import ExposureEvent, Observation, TreatmentGroup

ETHANOL = "CHEBI:16236"
SHIELD, DAY_5 = "ZFS:0000019", "ZFS:0000037"
EDEMA = {"phenotype_term_id": {"term_uri": "ZP:0105827"}, "prevalence": 0.4}

CONTROL = -1


def age(value: float, unit: str) -> dict[str, object]:
    return {"numeric_value": value, "unit": unit}


def dosed(concentration: float) -> dict[str, object]:
    """A group dosed twice in a row, observed before the first dose and at
    the end, and compared against the untreated group each time."""
    stressor = {
        "chemical_id": ETHANOL,
        "concentration": {"numeric_value": concentration, "unit": "mg/L"},
    }
    return {
        "exposures": [
            {
                "stressors": [stressor],
                "exposure_start_time": age(6, "hour"),
                "exposure_start_stage": SHIELD,
                "exposure_end_time": age(1, "day"),
            },
            {
                "stressors": [stressor],
                "exposure_start_time": age(24, "hour"),
                "exposure_end_time": age(5, "day"),
                "exposure_end_stage": DAY_5,
            },
        ],
        "observations": [
            {"time": age(4, "hour"), "controls": [CONTROL]},
            {"time": age(5, "day"), "stage": DAY_5, "phenotypes": [EDEMA], "controls": [CONTROL]},
        ],
    }


def untreated() -> dict[str, object]:
    """The control: no exposure, and an observation with nothing to report."""
    return {
        "id": CONTROL,
        "control_type": "negative_control",
        "exposures": [],
        "observations": [{"time": age(5, "day"), "stage": DAY_5}],
    }


def dose_response(doses: int) -> dict[str, object]:
    """An unnamed experiment of a group at each dose and, after them, the
    untreated group they all name."""
    return {"treatment_groups": [*(dosed(10.0 * (n + 1)) for n in range(doses)), untreated()]}


def ids_in(value: object) -> Iterator[int]:
    """Every id anywhere in a document, and every id a link names."""
    if isinstance(value, dict):
        for name, held in value.items():
            if name == "id":
                yield held
            elif name == "controls":
                yield from held
            else:
                yield from ids_in(held)
    elif isinstance(value, list):
        for held in value:
            yield from ids_in(held)


def stored(client: TestClient) -> dict[str, int]:
    """How many rows of the tree the database holds."""
    with client.app_state["session_factory"]() as session:
        return {
            model.__name__: session.scalar(select(func.count()).select_from(model))
            for model in (TreatmentGroup, ExposureEvent, Observation)
        }


def revisions(client: TestClient, study_id: int) -> list[dict]:
    return client.get(f"/api/studies/{study_id}/revisions").json()


@pytest.fixture
def study_id(tree: dict) -> int:
    return tree["Study"]["id"]


@pytest.fixture
def experiments(study_id: int) -> str:
    return collection_url("Experiment", study_id)


@pytest.mark.parametrize("doses", [3, 11])
def test_an_experiment_is_created_whole_in_one_request(
    client: TestClient, study_id: int, experiments: str, doses: int
) -> None:
    sent = dose_response(doses)
    before = revisions(client, study_id)

    res = client.post(experiments, json=sent)

    assert res.status_code == 201, res.text
    saved = res.json()
    assert saved["name"] is None
    *dosed_groups, control = saved["treatment_groups"]
    assert len(dosed_groups) == doses

    # In the order sent, with what was sent.
    for group, entry in zip(saved["treatment_groups"], sent["treatment_groups"], strict=True):
        for kind in ("exposures", "observations"):
            for row, given in zip(group[kind], entry[kind], strict=True):
                for name in given.keys() & {
                    "time",
                    "stage",
                    "exposure_start_time",
                    "exposure_start_stage",
                    "exposure_end_time",
                    "exposure_end_stage",
                }:
                    assert row[name] == given[name]
    concentrations = [
        [e["stressors"][0]["concentration"]["numeric_value"] for e in group["exposures"]]
        for group in dosed_groups
    ]
    assert concentrations == [[10.0 * (n + 1)] * 2 for n in range(doses)]

    # Every observation of a dosed group is linked to the control, by its id.
    assert control["control_type"] == "negative_control"
    assert [o["controls"] for o in control["observations"]] == [[]]
    assert control["observations"][0]["phenotypes"] == []
    for group in dosed_groups:
        assert [o["controls"] for o in group["observations"]] == [[control["id"]]] * 2

    # The database numbered everything: no key of the request is left.
    found = list(ids_in(saved))
    assert all(found_id > 0 for found_id in found)
    for kind in ("exposures", "observations"):
        numbered = [row["id"] for group in saved["treatment_groups"] for row in group[kind]]
        assert numbered == sorted(set(numbered))

    # Both ways of reading it give the same tree, and so does the one
    # revision the save made.
    assert client.get(item_url("Experiment", saved["id"])).json() == saved
    assert client.get(f"/api/studies/{study_id}").json()["experiments"][-1] == in_study(saved)
    after = revisions(client, study_id)
    assert len(after) == len(before) + 1
    latest = client.get(f"/api/studies/{study_id}/revisions/{after[-1]['version']}").json()
    assert latest["document"]["experiments"][-1] == in_study(saved)


def test_a_bad_final_row_leaves_nothing_behind(
    client: TestClient, study_id: int, experiments: str
) -> None:
    sent = dose_response(3)
    sent["treatment_groups"][-1]["observations"].append(
        {"phenotypes": [{"phenotype_term_id": {"term_uri": "ZP:9999999"}}]}
    )
    before = (client.get(f"/api/studies/{study_id}").json(), stored(client))
    history = revisions(client, study_id)

    res = client.post(experiments, json=sent)

    assert res.status_code == 422, res.text
    assert res.json()["detail"][0]["loc"] == [
        "body",
        "treatment_groups",
        3,
        "observations",
        1,
        "phenotypes",
        0,
        "phenotype_term_id",
        "term_uri",
    ]
    assert (client.get(f"/api/studies/{study_id}").json(), stored(client)) == before
    assert revisions(client, study_id) == history


def test_an_observation_may_have_several_controls_of_either_kind(
    client: TestClient, experiments: str
) -> None:
    sent = dose_response(1)
    vehicle = untreated() | {"id": -7, "control_type": "vehicle_control"}
    sent["treatment_groups"].insert(0, vehicle)
    sent["treatment_groups"][1]["observations"][0]["controls"] = [CONTROL, -7]

    saved = client.post(experiments, json=sent).json()

    first, dosed_group, last = saved["treatment_groups"]
    assert dosed_group["observations"][0]["controls"] == sorted([first["id"], last["id"]])
    assert dosed_group["observations"][1]["controls"] == [last["id"]]


def test_a_control_may_itself_be_compared_against_another(
    client: TestClient, experiments: str
) -> None:
    vehicle = untreated() | {"id": -2, "control_type": "vehicle_control"}
    vehicle["observations"] = [{"controls": [CONTROL]}]

    saved = client.post(experiments, json={"treatment_groups": [vehicle, untreated()]}).json()

    [compared, control] = saved["treatment_groups"]
    assert compared["observations"][0]["controls"] == [control["id"]]


FIRST_CONTROL = ("treatment_groups", 0, "observations", 0, "controls", 0)

# What makes a request one that is refused, and where the refusal says the
# problem is. Each is given the request's groups, a dosed one and then the
# control, and the id of a group saved in another experiment.
REFUSALS: dict[str, tuple[Callable[[list[dict], int], object], tuple[str | int, ...]]] = {
    "a key nothing declares": (
        lambda groups, _: groups[0]["observations"][0].update(controls=[-2]),
        FIRST_CONTROL,
    ),
    "the id of a group saved elsewhere": (
        lambda groups, elsewhere: groups[0]["observations"][0].update(controls=[elsewhere]),
        FIRST_CONTROL,
    ),
    "a group with no control role": (
        lambda groups, _: groups[1].pop("control_type"),
        FIRST_CONTROL,
    ),
    "a key declared twice": (
        lambda groups, _: groups[0].update(id=CONTROL),
        ("treatment_groups", 1, "id"),
    ),
    "a group named twice": (
        lambda groups, _: groups[0]["observations"][0].update(controls=[CONTROL, CONTROL]),
        (*FIRST_CONTROL[:-1], 1),
    ),
    "its own group": (
        lambda groups, _: groups[1]["observations"][0].update(controls=[CONTROL]),
        ("treatment_groups", 1, "observations", 0, "controls", 0),
    ),
    "a saved id on a new group": (
        lambda groups, elsewhere: groups[0].update(id=elsewhere),
        ("treatment_groups", 0, "id"),
    ),
    "an id on a new exposure": (
        lambda groups, _: groups[0]["exposures"][1].update(id=1),
        ("treatment_groups", 0, "exposures", 1, "id"),
    ),
    "an id on a new observation": (
        lambda groups, _: groups[1]["observations"][0].update(id=1),
        ("treatment_groups", 1, "observations", 0, "id"),
    ),
}


@pytest.mark.parametrize("name", list(REFUSALS))
def test_a_request_that_links_what_it_may_not_is_refused(
    client: TestClient, tree: dict, study_id: int, experiments: str, name: str
) -> None:
    spoil, loc = REFUSALS[name]
    sent = dose_response(1)
    spoil(sent["treatment_groups"], tree["TreatmentGroup"]["id"])
    before = (client.get(f"/api/studies/{study_id}").json(), stored(client))

    res = client.post(experiments, json=sent)

    assert res.status_code == 422, res.text
    [error] = res.json()["detail"]
    assert error["loc"] == ["body", *loc]
    assert (client.get(f"/api/studies/{study_id}").json(), stored(client)) == before


@pytest.mark.parametrize("key", [0, "-1", -1.5, True, None])
def test_a_control_is_named_by_a_whole_number_that_is_not_zero(
    client: TestClient, experiments: str, key: object
) -> None:
    sent = dose_response(1)
    sent["treatment_groups"][0]["observations"][0]["controls"] = [key]

    res = client.post(experiments, json=sent)

    assert res.status_code == 422, res.text
    assert res.json()["detail"][0]["loc"][-2:] == ["controls", 0]


def test_a_refusal_does_not_say_whether_another_group_exists(
    client: TestClient, tree: dict, experiments: str
) -> None:
    saved_elsewhere = tree["TreatmentGroup"]["id"]

    def refused(key: int) -> str:
        sent = dose_response(1)
        sent["treatment_groups"][0]["observations"][0]["controls"] = [key]
        [error] = client.post(experiments, json=sent).json()["detail"]
        return error["msg"].replace(str(key), "N")

    assert refused(saved_elsewhere) == refused(saved_elsewhere + 1000)


def test_a_key_is_the_requests_own(client: TestClient, experiments: str) -> None:
    sent = dose_response(1)

    first = client.post(experiments, json=copy.deepcopy(sent)).json()
    second = client.post(experiments, json=sent).json()

    for saved in (first, second):
        *_, control = saved["treatment_groups"]
        assert saved["treatment_groups"][0]["observations"][0]["controls"] == [control["id"]]
    assert first["treatment_groups"][-1]["id"] != second["treatment_groups"][-1]["id"]
