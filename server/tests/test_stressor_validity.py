"""Schema rules that the generated validators cannot enforce.

LinkML's pydanticgen does not turn class-level ``rules`` into validators, so
the chemical identifiability rule and the ``other_not_listed`` escape-hatch
rules are evaluated when a row is built (``api.tree``). Lock that in, and
check a violation surfaces as 422 rather than escaping as a 500.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from support import add_experiment, study_fields

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.api.tree import build
from zapp_atlas.schema.pydantic_crud import StressorChemicalInput, VehicleInput


def test_stressor_must_have_chemical_id_or_unrecognized_name(session: Session) -> None:
    with pytest.raises(SchemaRuleViolation):
        build(session, "StressorChemical", StressorChemicalInput())

    # The free-text fallback alone is enough to be valid.
    stressor = build(
        session,
        "StressorChemical",
        StressorChemicalInput(unrecognized_chemical_name="weird compound X"),
    )
    assert stressor.unrecognized_chemical_name == "weird compound X"


def test_other_not_listed_manufacturer_needs_a_name(session: Session) -> None:
    with pytest.raises(SchemaRuleViolation):
        build(
            session,
            "StressorChemical",
            StressorChemicalInput(chemical_id="CHEBI:16236", manufacturer="other_not_listed"),
        )

    stressor = build(
        session,
        "StressorChemical",
        StressorChemicalInput(
            chemical_id="CHEBI:16236",
            manufacturer="other_not_listed",
            unrecognized_manufacturer_name="Acme Reagents",
        ),
    )
    assert stressor.unrecognized_manufacturer_name == "Acme Reagents"


def test_other_not_listed_vehicle_needs_a_name(session: Session) -> None:
    with pytest.raises(SchemaRuleViolation):
        build(
            session,
            "Vehicle",
            VehicleInput(vehicle_type="other_not_listed"),
        )

    vehicle = build(
        session,
        "Vehicle",
        VehicleInput(vehicle_type="other_not_listed", unrecognized_chemical_name="odd buffer"),
    )
    assert vehicle.unrecognized_chemical_name == "odd buffer"


def _study(client: TestClient, group: int) -> int:
    study = client.post(
        "/api/studies",
        json={
            "publication": "PMID:1",
            "lab": "ZFIN:ZDB-LAB-1-1",
            **study_fields(group),
        },
    ).json()
    return study["id"]


@pytest.mark.parametrize(
    ("stressor", "vehicle"),
    [
        pytest.param({"cas_id": "80-05-7"}, None, id="no-identity"),
        pytest.param(
            {"chemical_id": "CHEBI:16236", "manufacturer": "other_not_listed"},
            None,
            id="unnamed-manufacturer",
        ),
        pytest.param(
            {"chemical_id": "CHEBI:16236"},
            {"vehicle_type": "other_not_listed"},
            id="unnamed-vehicle",
        ),
    ],
)
def test_rule_violations_are_422_not_500(
    client: TestClient, group: int, stressor: dict, vehicle: dict | None
) -> None:
    exposure: dict = {"stressors": [stressor]}
    if vehicle is not None:
        exposure["vehicles"] = [vehicle]

    res = add_experiment(client, _study(client, group), exposures=[exposure])

    assert res.status_code == 422, res.text


def test_a_fully_named_escape_hatch_entry_is_accepted(client: TestClient, group: int) -> None:
    exposure = {
        "vehicles": [
            {"vehicle_type": "other_not_listed", "unrecognized_chemical_name": "odd buffer"}
        ],
        "stressors": [
            {
                "chemical_id": "CHEBI:16236",
                "manufacturer": "other_not_listed",
                "unrecognized_manufacturer_name": "Acme Reagents",
            }
        ],
    }
    res = add_experiment(client, _study(client, group), exposures=[exposure])

    assert res.status_code == 201, res.text
