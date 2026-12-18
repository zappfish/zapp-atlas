"""End-to-end test: GET /studies/{id} returns the full nested graph."""

from fastapi.testclient import TestClient
from support import add_experiment, only_group, study_fields


def test_get_study_returns_nested_experiments_groups_exposures_observations(
    client: TestClient,
    group: int,
) -> None:
    study = client.post(
        "/api/studies",
        json={
            "publication": "PMID:333",
            "lab": "ZFIN:ZDB-LAB-1-1",
            **study_fields(group),
        },
    ).json()

    created = add_experiment(
        client,
        study["id"],
        standard_rearing_condition=True,
        fish={"background_zfin_id": "ZFIN:ZDB-GENO-960809-7", "background_name": "AB"},
        exposures=[
            {
                "exposure_start_stage": "ZFS:0000011",
                "exposure_end_stage": "ZFS:0000039",
                "stressors": [
                    {
                        "chemical_id": "CHEBI:33216",
                        "cas_id": "80-05-7",
                        "synonyms": ["bisphenol A"],
                        "concentration": {"unit": "µg/L", "numeric_value": 100},
                    }
                ],
            }
        ],
        observations=[
            {
                "stage": "ZFS:0000035",
                "time": {"numeric_value": 72, "unit": "hour"},
                "phenotypes": [
                    {
                        "severity": "moderate",
                        "phenotype_term_id": {
                            "term_uri": "ZP:0105827",
                            "term_label": "pericardial region edematous, abnormal",
                        },
                    }
                ],
            }
        ],
    )
    assert created.status_code == 201, created.text

    res = client.get(f"/api/studies/{study['id']}")
    assert res.status_code == 200, res.text
    body = res.json()

    assert body["publication"] == "PMID:333"
    [got_exp] = body["experiments"]
    got_group = only_group(got_exp)
    assert got_group["fish"]["background_name"] == "AB"
    [got_ee] = got_group["exposures"]
    assert got_ee["exposure_start_stage"] == "ZFS:0000011"
    assert got_ee["stressors"][0]["chemical_id"] == "CHEBI:33216"
    [got_obs] = got_group["observations"]
    assert got_obs["time"] == {"numeric_value": 72, "unit": "hour"}
    assert got_obs["phenotypes"][0]["severity"] == "moderate"
