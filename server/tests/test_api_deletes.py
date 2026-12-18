"""Cascade delete tests across the study → image hierarchy."""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from support import add_experiment, as_seen, only_group, study_fields

from zapp_atlas.schema.sqla import (
    Experiment,
    ExposureEvent,
    Image,
    Observation,
    StressorChemicalSynonyms,
    TreatmentGroup,
    VehicleSynonyms,
)

_PNG_1X1_RED = bytes.fromhex(
    "89504E470D0A1A0A0000000D49484452000000010000000108020000"
    "00907753DE0000000C4944415408D76368F8FF1F0000040100017F3F"
    "8F180000000049454E44AE426082"
)


def _rows(client: TestClient, *models: type) -> int:
    """How many rows the given tables hold between them."""
    with client.app_state["session_factory"]() as session:
        return sum(session.scalar(select(func.count()).select_from(model)) for model in models)


def _build_study_graph(client: TestClient, group: int) -> dict:
    """Create a full study → experiment → group → observation + image
    for delete-cascade testing. Returns the ids."""
    study = client.post(
        "/api/studies",
        json={
            "publication": "PMID:1001",
            "lab": "ZFIN:ZDB-LAB-1-1",
            **study_fields(group),
        },
    ).json()
    exp = add_experiment(
        client,
        study["id"],
        standard_rearing_condition=True,
        fish={"background_zfin_id": "ZFIN:ZDB-GENO-960809-7", "background_name": "AB"},
        exposures=[{"stressors": []}],
        observations=[{"phenotypes": []}],
    ).json()
    [obs] = only_group(exp)["observations"]
    image = client.post(
        f"/api/observations/{obs['id']}/images",
        files={"file": ("a.png", _PNG_1X1_RED, "image/png")},
    ).json()
    return {
        "study_id": study["id"],
        "experiment_id": exp["id"],
        "experiment_seen": as_seen(exp),
        "observation_id": obs["id"],
        "image_id": image["id"],
    }


def test_delete_image_removes_row_and_blob(client: TestClient, group: int, tmp_path: Path) -> None:
    ids = _build_study_graph(client, group)
    blob = tmp_path / "images" / str(ids["image_id"])
    assert blob.is_file()

    res = client.delete(f"/api/images/{ids['image_id']}")
    assert res.status_code == 204

    assert client.get(f"/api/images/{ids['image_id']}").status_code == 404
    assert not blob.exists()


def test_delete_experiment_cascades(client: TestClient, group: int, tmp_path: Path) -> None:
    ids = _build_study_graph(client, group)

    res = client.delete(f"/api/experiments/{ids['experiment_id']}", headers=ids["experiment_seen"])
    assert res.status_code == 204

    assert client.get(f"/api/experiments/{ids['experiment_id']}").status_code == 404
    assert client.get(f"/api/images/{ids['image_id']}").status_code == 404
    assert not (tmp_path / "images" / str(ids["image_id"])).exists()
    assert _rows(client, TreatmentGroup, ExposureEvent, Observation, Image) == 0


def test_delete_study_cascades_all_the_way_down(
    client: TestClient, group: int, tmp_path: Path
) -> None:
    ids = _build_study_graph(client, group)

    res = client.delete(f"/api/studies/{ids['study_id']}")
    assert res.status_code == 204

    assert client.get(f"/api/studies/{ids['study_id']}").status_code == 404
    assert client.get(f"/api/experiments/{ids['experiment_id']}").status_code == 404
    assert client.get(f"/api/images/{ids['image_id']}").status_code == 404
    assert not (tmp_path / "images" / str(ids["image_id"])).exists()
    assert _rows(client, Experiment, TreatmentGroup, ExposureEvent, Observation, Image) == 0


def test_delete_missing_entities_404(client: TestClient, group: int) -> None:
    for path in (
        "/api/studies/999999",
        "/api/experiments/999999",
        "/api/images/999999",
    ):
        assert client.delete(path).status_code == 404


def _experiment_with_synonyms(client: TestClient, group: int) -> dict:
    """An experiment whose stressor and vehicle both carry synonym rows."""
    study = client.post(
        "/api/studies",
        json={
            "publication": "PMID:1002",
            "lab": "ZFIN:ZDB-LAB-1-1",
            **study_fields(group),
        },
    ).json()
    res = add_experiment(
        client,
        study["id"],
        exposures=[
            {
                "stressors": [{"chemical_id": "CHEBI:33216", "synonyms": ["bisphenol A", "BPA"]}],
                "vehicles": [{"vehicle_type": "dmso", "synonyms": ["DMSO", "methyl sulfoxide"]}],
            }
        ],
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_delete_experiment_takes_synonym_rows_with_it(client: TestClient, group: int) -> None:
    """Synonyms are the mainline way a chemical carries its readable names.

    Their rows key on the parent's id *and* the value, so nothing can detach
    them from a deleted parent -- without a cascade the delete raises and the
    experiment becomes undeletable, and a bulk delete instead strands the rows.
    """
    experiment = _experiment_with_synonyms(client, group)

    res = client.delete(f"/api/experiments/{experiment['id']}", headers=as_seen(experiment))
    assert res.status_code == 204

    assert _rows(client, StressorChemicalSynonyms, VehicleSynonyms) == 0


def test_delete_study_takes_nested_synonym_rows_with_it(client: TestClient, group: int) -> None:
    _experiment_with_synonyms(client, group)
    study_id = client.get("/api/studies").json()[0]["id"]

    assert client.delete(f"/api/studies/{study_id}").status_code == 204

    assert _rows(client, StressorChemicalSynonyms, VehicleSynonyms) == 0
