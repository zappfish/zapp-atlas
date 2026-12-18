"""Experiments: created beneath a study with everything they own, and read by id."""

from fastapi.testclient import TestClient
from support import add_experiment, in_study, only_group, study_fields

AB = {"background_zfin_id": "ZFIN:ZDB-GENO-960809-7", "background_name": "AB"}
BPA = {
    "chemical_id": "CHEBI:33216",
    "cas_id": "80-05-7",
    "synonyms": ["bisphenol A"],
    "concentration": {"unit": "µg/L", "numeric_value": 100},
}
EDEMA = {"term_uri": "ZP:0105827", "term_label": "edematous pericardial region"}


def _create_study(client: TestClient, group: int) -> int:
    payload = {
        "publication": "PMID:123456",
        "lab": "ZFIN:ZDB-LAB-1-1",
        **study_fields(group),
    }
    res = client.post("/api/studies", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_an_experiment_is_created_with_its_groups_and_what_they_hold(
    client: TestClient, group: int
) -> None:
    study_id = _create_study(client, group)
    payload = {
        "name": "Bisphenol A dose response",
        "treatment_groups": [
            {
                "control_type": "vehicle_control",
                "fish": AB,
                "standard_rearing_condition": True,
                "exposures": [{"vehicles": [{"vehicle_type": "dmso"}]}],
                "observations": [{"stage": "ZFS:0000035", "phenotypes": []}],
            },
            {
                "fish": AB,
                "standard_rearing_condition": True,
                "exposures": [
                    {
                        "exposure_start_stage": "ZFS:0000011",
                        "exposure_end_stage": "ZFS:0000039",
                        "stressors": [BPA],
                    }
                ],
                "observations": [
                    {
                        "stage": "ZFS:0000035",
                        "phenotypes": [{"severity": "moderate", "phenotype_term_id": EDEMA}],
                    }
                ],
            },
        ],
    }

    res = client.post(f"/api/studies/{study_id}/experiments", json=payload)

    assert res.status_code == 201, res.text
    created = res.json()
    assert created["name"] == "Bisphenol A dose response"
    control, treated = created["treatment_groups"]
    assert control["control_type"] == "vehicle_control"
    assert control["exposures"][0]["vehicles"][0]["vehicle_type"] == "dmso"
    assert treated["control_type"] is None
    assert treated["fish"]["background_name"] == "AB"
    [exposure] = treated["exposures"]
    assert exposure["exposure_start_stage"] == "ZFS:0000011"
    assert exposure["stressors"][0]["chemical_id"] == "CHEBI:33216"
    [observation] = treated["observations"]
    assert observation["phenotypes"][0]["severity"] == "moderate"
    # Every row has been given an id.
    assert all(row["id"] for row in (created, control, treated, exposure, observation))

    read = client.get(f"/api/experiments/{created['id']}")
    assert read.status_code == 200, read.text
    assert read.json() == created


def test_an_experiments_own_routes_count_its_saves(client: TestClient, group: int) -> None:
    study_id = _create_study(client, group)
    created = add_experiment(client, study_id).json()
    assert created["edit_version"] == 1
    assert client.get(f"/api/experiments/{created['id']}").json() == created

    # The count belongs to the experiment's routes, not to the study's tree.
    assert client.get(f"/api/studies/{study_id}").json()["experiments"] == [in_study(created)]
    revision = client.get(f"/api/studies/{study_id}/revisions/2").json()
    assert revision["document"]["experiments"] == [in_study(created)]


def test_an_experiment_needs_no_name(client: TestClient, group: int) -> None:
    study_id = _create_study(client, group)

    res = client.post(f"/api/studies/{study_id}/experiments", json={"treatment_groups": []})

    assert res.status_code == 201, res.text
    assert res.json()["name"] is None
    assert not res.json()["treatment_groups"]


def test_a_group_may_have_no_exposures(client: TestClient, group: int) -> None:
    """An untreated control is observed without having been exposed to anything."""
    res = add_experiment(
        client,
        _create_study(client, group),
        control_type="negative_control",
        observations=[{"stage": "ZFS:0000035"}],
    )

    assert res.status_code == 201, res.text
    untreated = only_group(res.json())
    assert not untreated["exposures"]
    assert len(untreated["observations"]) == 1


def test_experiment_create_missing_study_404(client: TestClient, group: int) -> None:
    res = client.post("/api/studies/999999/experiments", json={"treatment_groups": []})
    assert res.status_code == 404


def test_experiment_get_missing_404(client: TestClient, group: int) -> None:
    res = client.get("/api/experiments/999999")
    assert res.status_code == 404


# -- route and exposure type ----------------------------------------------------
# The route is one of the schema's own values. The exposure type is an
# ontology term, checked against the bundle (see test_api_terms.py).


def test_an_exposures_route_and_type_round_trip(client: TestClient, group: int) -> None:
    bpa_exposure = {"term_uri": "ECTO:9000057", "term_label": "exposure to bisphenol A"}
    res = add_experiment(
        client,
        _create_study(client, group),
        exposures=[{"route": "gavage", "exposure_type": bpa_exposure}],
    )
    assert res.status_code == 201, res.text
    [exposure] = only_group(res.json())["exposures"]
    assert exposure["route"] == "gavage"
    assert exposure["exposure_type"] == bpa_exposure

    got = client.get(f"/api/experiments/{res.json()['id']}").json()
    [exposure] = only_group(got)["exposures"]
    assert exposure["route"] == "gavage"
    assert exposure["exposure_type"]["term_label"] == "exposure to bisphenol A"


def test_a_route_outside_the_schema_is_refused(client: TestClient, group: int) -> None:
    res = add_experiment(client, _create_study(client, group), exposures=[{"route": "inhalation"}])
    assert res.status_code == 422
