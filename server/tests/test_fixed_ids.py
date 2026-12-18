"""A fixture is stored under the ids it gives, as a request's body would be
stored, or not at all."""

from collections.abc import Callable

import pytest
import yaml
from fastapi.testclient import TestClient
from fixed_ids import EXPERIMENTS, FixtureIds, load_experiment
from pydantic import ValidationError
from support import as_body, body, collection_url, in_study, item_url, put_experiment

from zapp_atlas.api.errors import SchemaRuleViolation

SOURCE = (EXPERIMENTS / "ethanol_dose_response.yaml").read_text()

# What is done to the fixture's document to make another of it.
type Change = Callable[[dict], object]


def changed(change: Change) -> str:
    document = yaml.safe_load(SOURCE)
    change(document)
    return yaml.safe_dump(document)


def dosed(document: dict) -> dict:
    """The fixture's second group, which has an exposure and an observation."""
    return document["treatment_groups"][1]


@pytest.fixture
def study_id(client: TestClient, group: int) -> int:
    """A study with no experiments."""
    return client.post("/api/studies", json=body("Study", group)).json()["id"]


def test_a_fixture_is_stored_under_its_own_ids(client: TestClient, study_id: int) -> None:
    load_experiment(client, study_id, SOURCE)

    saved = client.get(item_url("Experiment", 1)).json()
    assert (saved["name"], saved["edit_version"]) == ("Ethanol dose response", 1)
    control, dosed_group = saved["treatment_groups"]
    assert (control["id"], dosed_group["id"]) == (101, 102)
    assert control["control_type"] == "negative_control"
    [exposure] = dosed_group["exposures"]
    assert exposure["id"] == 301
    assert exposure["stressors"][0]["chemical_id"] == "CHEBI:16236"
    [observation] = dosed_group["observations"]
    assert (observation["id"], observation["controls"]) == (201, [101])
    assert observation["time"] == {"numeric_value": 120.0, "unit": "hour"}


def test_a_fixture_is_saved_as_any_experiment_is(client: TestClient, study_id: int) -> None:
    before = client.get(f"/api/studies/{study_id}/revisions").json()

    load_experiment(client, study_id, SOURCE)

    saved = client.get(item_url("Experiment", 1)).json()
    study = client.get(f"/api/studies/{study_id}").json()
    assert study["experiments"] == [in_study(saved)]
    after = client.get(f"/api/studies/{study_id}/revisions").json()
    assert len(after) == len(before) + 1
    latest = client.get(f"/api/studies/{study_id}/revisions/{after[-1]['version']}").json()
    assert latest["document"] == study


def test_what_is_stored_after_a_fixture_is_numbered_past_it(
    client: TestClient, study_id: int
) -> None:
    load_experiment(client, study_id, SOURCE)

    res = client.post(
        collection_url("Experiment", study_id),
        json={"treatment_groups": [{"exposures": [{}], "observations": [{}]}]},
    )

    assert res.json()["id"] > 1
    [group] = res.json()["treatment_groups"]
    assert group["id"] > 102
    assert group["exposures"][0]["id"] > 301
    assert group["observations"][0]["id"] > 201


def test_the_api_takes_no_such_ids(client: TestClient, study_id: int) -> None:
    res = client.post(collection_url("Experiment", study_id), json=yaml.safe_load(SOURCE))

    assert res.status_code == 422
    assert ["body", "id"] in [error["loc"] for error in res.json()["detail"]]

    del (unnumbered := yaml.safe_load(SOURCE))["id"]
    res = client.post(collection_url("Experiment", study_id), json=unnumbered)

    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "treatment_groups", 0, "id"]
    assert client.get(f"/api/studies/{study_id}").json()["experiments"] == []


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        (lambda d: d.pop("id"), "Every Experiment in a fixture needs an id"),
        (lambda d: dosed(d).pop("id"), "Every TreatmentGroup in a fixture needs an id"),
        (
            lambda d: dosed(d)["exposures"][0].pop("id"),
            "Every ExposureEvent in a fixture needs an id",
        ),
        (
            lambda d: dosed(d)["observations"][0].pop("id"),
            "Every Observation in a fixture needs an id",
        ),
        (lambda d: dosed(d).update(id=-1), "needs an id above zero, not -1"),
        (lambda d: dosed(d).update(id=101), "TreatmentGroup 101 is in the fixture 2 times"),
        (
            lambda d: dosed(d)["observations"].append({"id": 201}),
            "Observation 201 is in the fixture 2 times",
        ),
    ],
)
def test_a_fixture_numbers_everything_once(
    client: TestClient, study_id: int, change: Change, refusal: str
) -> None:
    with pytest.raises(FixtureIds, match=refusal):
        load_experiment(client, study_id, changed(change))

    assert client.get(f"/api/studies/{study_id}").json()["experiments"] == []


@pytest.mark.parametrize("control", [-1, -2, 0, 101.0, "101", True])
def test_a_fixtures_control_is_the_id_of_a_group(
    client: TestClient, study_id: int, control: object
) -> None:
    """Not the key the loader gives the group, nor a number that only equals its id."""
    source = changed(lambda d: dosed(d)["observations"][0].update(controls=[control]))

    with pytest.raises(FixtureIds, match="A control is named by a group's id"):
        load_experiment(client, study_id, source)

    assert client.get(f"/api/studies/{study_id}").json()["experiments"] == []


def test_an_id_of_one_class_may_be_anothers_too(client: TestClient, study_id: int) -> None:
    load_experiment(client, study_id, changed(lambda d: dosed(d)["exposures"][0].update(id=101)))

    [_, dosed_group] = client.get(item_url("Experiment", 1)).json()["treatment_groups"]
    assert dosed_group["exposures"][0]["id"] == 101


@pytest.mark.parametrize(
    ("taken", "renumber"),
    [
        ("Experiment", lambda d, taken: d.update(id=taken)),
        ("TreatmentGroup", lambda d, taken: dosed(d).update(id=taken)),
        ("ExposureEvent", lambda d, taken: dosed(d)["exposures"][0].update(id=taken)),
        ("Observation", lambda d, taken: dosed(d)["observations"][0].update(id=taken)),
    ],
)
def test_a_fixture_takes_no_id_that_is_in_use(
    client: TestClient, tree: dict, taken: str, renumber: Callable[[dict, int], object]
) -> None:
    """Loaded as experiment 7 beside a tree whose rows are all numbered 1."""
    study_id = tree["Study"]["id"]
    in_use = tree[taken]["id"]
    before = client.get(f"/api/studies/{study_id}").json()

    def change(document: dict) -> None:
        document["id"] = 7
        renumber(document, in_use)

    with pytest.raises(FixtureIds, match=f"{taken} {in_use} is already stored"):
        load_experiment(client, study_id, changed(change))

    assert client.get(f"/api/studies/{study_id}").json() == before
    assert client.get(item_url("Experiment", 7)).status_code == 404


@pytest.mark.parametrize(
    ("change", "error"),
    [
        # The last row of the fixture names a term the bundle does not have.
        (
            lambda d: dosed(d)["observations"].append(
                {"id": 202, "phenotypes": [{"phenotype_term_id": {"term_uri": "ZP:9999999"}}]}
            ),
            SchemaRuleViolation,
        ),
        (lambda d: dosed(d)["observations"][0].update(controls=[999]), SchemaRuleViolation),
        (lambda d: d["treatment_groups"][0].pop("control_type"), SchemaRuleViolation),
        (lambda d: d["treatment_groups"][0].pop("observations"), ValidationError),
    ],
)
def test_a_fixture_is_held_to_the_rules_of_a_request(
    client: TestClient, study_id: int, change: Change, error: type[Exception]
) -> None:
    before = client.get(f"/api/studies/{study_id}").json()
    history = client.get(f"/api/studies/{study_id}/revisions").json()

    with pytest.raises(error):
        load_experiment(client, study_id, changed(change))

    assert client.get(f"/api/studies/{study_id}").json() == before
    assert client.get(f"/api/studies/{study_id}/revisions").json() == history
    assert client.get(item_url("Experiment", 1)).status_code == 404


def test_a_fixture_is_edited_by_the_ids_it_gave(client: TestClient, study_id: int) -> None:
    load_experiment(client, study_id, SOURCE)
    saved = client.get(item_url("Experiment", 1)).json()
    sent = as_body("Experiment", saved)
    control, dosed_group = sent["treatment_groups"]
    # A second dose with no id, between the two that have one, and the order turned round.
    another = {"exposures": [{}], "observations": [{"controls": [101]}, {}]}
    sent["treatment_groups"] = [dosed_group, another, control]

    res = put_experiment(client, saved, sent)

    assert res.status_code == 200, res.text
    assert res.json()["edit_version"] == 2
    kept, added, kept_control = client.get(item_url("Experiment", 1)).json()["treatment_groups"]
    assert (kept["id"], kept_control["id"]) == (102, 101)
    assert [row["id"] for row in kept["exposures"]] == [301]
    assert [(row["id"], row["controls"]) for row in kept["observations"]] == [(201, [101])]
    # What had no id is numbered past everything the fixture numbered.
    assert added["id"] > 102
    assert added["exposures"][0]["id"] > 301
    first, second = added["observations"]
    assert 201 < first["id"] < second["id"]
    assert (first["controls"], second["controls"]) == ([101], [])

    # The ids are this experiment's: another cannot be created with them.
    again = client.post(collection_url("Experiment", study_id), json=sent)
    assert again.status_code == 422
    assert again.json()["detail"][0]["loc"] == ["body", "treatment_groups", 0, "id"]
