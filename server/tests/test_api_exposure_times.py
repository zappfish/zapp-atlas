"""An exposure does not end at an age before the one it started at, whatever
units the two ages are in."""

import pytest
from fastapi.testclient import TestClient
from support import add_experiment, only_group

from zapp_atlas.api.stages import MINUTES
from zapp_atlas.schema.models import DevelopmentalTimeUnitEnum


def age(value: float, unit: str) -> dict[str, object]:
    return {"numeric_value": value, "unit": unit}


def exposure(start: tuple[float, str], end: tuple[float, str]) -> dict[str, object]:
    return {"exposure_start_time": age(*start), "exposure_end_time": age(*end)}


def test_every_unit_of_age_can_be_compared() -> None:
    assert set(MINUTES) == set(DevelopmentalTimeUnitEnum)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ((6, "hour"), (5, "day")),
        ((24, "hour"), (1, "day")),
        ((3, "day"), (3, "day")),
        ((90, "minute"), (1.5, "hour")),
        # Compared as written, not as the nearest binary fractions.
        ((0.1, "day"), (2.4, "hour")),
        ((2.4, "hour"), (0.1, "day")),
        ((2, "week"), (1, "month")),
        # A month is 30 days and a year 365.
        ((30, "day"), (1, "month")),
        ((1, "month"), (30, "day")),
        ((365, "day"), (1, "year")),
        ((12, "month"), (1, "year")),
    ],
)
def test_an_exposure_that_ends_no_earlier_than_it_started_is_stored_as_sent(
    client: TestClient, tree: dict, start: tuple[float, str], end: tuple[float, str]
) -> None:
    sent = exposure(start, end)

    res = add_experiment(client, tree["Study"]["id"], exposures=[sent])

    assert res.status_code == 201, res.text
    [stored] = only_group(res.json())["exposures"]
    assert {name: stored[name] for name in sent} == sent


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ((5, "day"), (6, "hour")),
        ((1.5, "hour"), (89, "minute")),
        ((31, "day"), (1, "month")),
        ((366, "day"), (1, "year")),
        ((1, "year"), (12, "month")),
    ],
)
def test_an_exposure_that_ends_before_it_started_is_refused(
    client: TestClient, tree: dict, start: tuple[float, str], end: tuple[float, str]
) -> None:
    study_id = tree["Study"]["id"]
    before = client.get(f"/api/studies/{study_id}").json()
    history = client.get(f"/api/studies/{study_id}/revisions").json()

    res = add_experiment(client, study_id, exposures=[{}, exposure(start, end)])

    assert res.status_code == 422, res.text
    [error] = res.json()["detail"]
    assert error["loc"] == ["body", "treatment_groups", 0, "exposures", 1, "exposure_end_time"]
    assert "is before" in error["msg"]
    assert client.get(f"/api/studies/{study_id}").json() == before
    assert client.get(f"/api/studies/{study_id}/revisions").json() == history


def test_ages_and_stages_are_each_checked_whatever_the_other_says(
    client: TestClient, tree: dict
) -> None:
    study_id = tree["Study"]["id"]
    shield, day_5 = "ZFS:0000019", "ZFS:0000037"
    forward = {"exposure_start_stage": shield, "exposure_end_stage": day_5}
    backward = {"exposure_start_stage": day_5, "exposure_end_stage": shield}

    ages = add_experiment(client, study_id, exposures=[forward | exposure((5, "day"), (6, "hour"))])
    assert ages.json()["detail"][0]["loc"][-1] == "exposure_end_time"

    stages = add_experiment(
        client, study_id, exposures=[backward | exposure((6, "hour"), (5, "day"))]
    )
    assert stages.json()["detail"][0]["loc"][-1] == "exposure_end_stage"

    # One of a pair says nothing of order.
    lone = {"exposure_end_time": age(1, "minute"), "exposure_start_stage": day_5}
    assert add_experiment(client, study_id, exposures=[lone]).status_code == 201
