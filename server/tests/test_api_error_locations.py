"""A rule the schema's validators cannot check says where the body broke it,
as FastAPI's own validation errors do."""

import copy

from fastapi.testclient import TestClient
from support import body, collection_url, study_fields

GROUP = {"exposures": [], "observations": []}


def refusal(client: TestClient, url: str, sent: dict) -> list[str | int]:
    res = client.post(url, json=sent)
    assert res.status_code == 422, res.text
    [error] = res.json()["detail"]
    assert error["type"] == "schema_rule"
    assert error["msg"]
    return error["loc"]


def experiments(client: TestClient, group: int) -> str:
    study = client.post("/api/studies", json=body("Study", group))
    return collection_url("Experiment", study.json()["id"])


def test_a_term_is_refused_where_it_is_named(client: TestClient, group: int) -> None:
    stressor = {"chemical_id": "CHEBI:9999999"}
    last = GROUP | {"exposures": [{"stressors": [stressor]}]}
    sent = {"treatment_groups": [*[GROUP] * 11, last]}

    assert refusal(client, experiments(client, group), sent) == [
        "body",
        "treatment_groups",
        11,
        "exposures",
        0,
        "stressors",
        0,
        "chemical_id",
    ]


def test_a_shared_term_is_refused_at_its_uri(client: TestClient, group: int) -> None:
    phenotype = {"phenotype_term_id": {"term_uri": "ZP:9999999"}}
    sent = {"treatment_groups": [GROUP | {"observations": [{}, {"phenotypes": [phenotype]}]}]}

    assert refusal(client, experiments(client, group), sent) == [
        "body",
        "treatment_groups",
        0,
        "observations",
        1,
        "phenotypes",
        0,
        "phenotype_term_id",
        "term_uri",
    ]


def test_a_rule_about_several_fields_stops_at_their_object(client: TestClient, group: int) -> None:
    sent = {"treatment_groups": [GROUP | {"exposures": [{"stressors": [{}]}]}]}

    assert refusal(client, experiments(client, group), sent) == [
        "body",
        "treatment_groups",
        0,
        "exposures",
        0,
        "stressors",
        0,
    ]
    assert refusal(client, "/api/studies", study_fields(group) | {"status": "draft"}) == ["body"]


def test_a_stage_out_of_order_is_refused_at_the_end_stage(client: TestClient, group: int) -> None:
    sent = body("Experiment", group)
    [exposure] = sent["treatment_groups"][0]["exposures"]
    exposure["exposure_start_stage"], exposure["exposure_end_stage"] = (
        exposure["exposure_end_stage"],
        exposure["exposure_start_stage"],
    )

    assert refusal(client, experiments(client, group), sent)[-3:] == [
        "exposures",
        0,
        "exposure_end_stage",
    ]


def test_a_fishs_part_is_refused_where_it_is_named(client: TestClient, group: int) -> None:
    sent = body("Experiment", group)
    reagents = copy.deepcopy(sent["treatment_groups"][0]["fish"]["transient_reagents"])
    reagents.append(reagents[0] | {"affected_gene_zfin_id": "ZFIN:ZDB-GENE-000000-0"})
    sent["treatment_groups"][0]["fish"]["transient_reagents"] = reagents

    assert refusal(client, experiments(client, group), sent) == [
        "body",
        "treatment_groups",
        0,
        "fish",
        "transient_reagents",
        1,
        "affected_gene_zfin_id",
    ]


def test_a_cabinet_entry_is_refused_at_its_field(client: TestClient, group: int) -> None:
    cabinet = f"/api/research-groups/{group}/chemical-cabinet"

    assert refusal(client, cabinet, {"chemical_id": "CHEBI:9999999"}) == ["body", "chemical_id"]
    unlisted = {"chemical_id": "CHEBI:16236", "vehicle_type": "other_not_listed"}
    assert refusal(client, cabinet, unlisted) == ["body", "vehicle_type"]
    unnamed = {"chemical_id": "CHEBI:16236", "manufacturer": "other_not_listed"}
    assert refusal(client, cabinet, unnamed) == ["body", "unrecognized_manufacturer_name"]
