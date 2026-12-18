"""Numbers are held to the types and ranges the schema gives them."""

import pytest
from fastapi.testclient import TestClient
from support import add_experiment


@pytest.mark.parametrize(
    ("prevalence", "status"),
    [(0, 201), (60.5, 201), (100, 201), (101, 422), (-1, 422), ("most", 422)],
)
def test_prevalence_is_a_percentage(
    client: TestClient, tree: dict, prevalence: object, status: int
) -> None:
    observation = {"phenotypes": [{"prevalence": prevalence}]}
    res = add_experiment(client, tree["Study"]["id"], observations=[observation])
    assert res.status_code == status, res.text


@pytest.mark.parametrize(
    ("concentration", "status"),
    [
        ({"numeric_value": 2.5, "unit": "µM"}, 201),
        ({"numeric_value": 0, "unit": "µM"}, 201),
        ({"numeric_value": -1, "unit": "µM"}, 422),
        ({"numeric_value": "ten", "unit": "µM"}, 422),
        # A unit alone measures nothing.
        ({"unit": "µM"}, 422),
    ],
)
def test_a_quantity_has_a_number_that_is_not_negative(
    client: TestClient, tree: dict, concentration: dict, status: int
) -> None:
    stressor = {"chemical_id": "CHEBI:16236", "concentration": concentration}
    res = add_experiment(client, tree["Study"]["id"], exposures=[{"stressors": [stressor]}])
    assert res.status_code == status, res.text


@pytest.mark.parametrize(("count", "status"), [(1, 201), (3, 201), (0, 422), (2.5, 422)])
def test_exposures_are_counted_in_whole_numbers_from_one(
    client: TestClient, tree: dict, count: object, status: int
) -> None:
    exposure = {"regimen": {"number_of_individual_exposure": count}}
    res = add_experiment(client, tree["Study"]["id"], exposures=[exposure])
    assert res.status_code == status, res.text


@pytest.mark.parametrize(
    ("time", "status"),
    [
        ({"numeric_value": 72, "unit": "hour"}, 201),
        ({"numeric_value": 2.5, "unit": "day"}, 201),
        ({"numeric_value": -1, "unit": "hour"}, 422),
        # A time is counted in one of the schema's units, and has to name it.
        ({"numeric_value": 72, "unit": "hpf"}, 422),
        ({"numeric_value": 72}, 422),
    ],
)
def test_an_age_is_a_number_of_one_of_the_schemas_units(
    client: TestClient, tree: dict, time: dict, status: int
) -> None:
    res = add_experiment(client, tree["Study"]["id"], observations=[{"time": time}])
    assert res.status_code == status, res.text
