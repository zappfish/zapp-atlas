"""The public atlas on the home page: the records of published studies."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from support import add_experiment, body, make_group, make_tree, only_group, signout

from zapp_atlas.html.atlas import PAGE_SIZE, describe_fish
from zapp_atlas.schema.sqla import Allele, Fish, TransientReagent


def _add_observations(client: TestClient, group: int, study_id: int, count: int) -> None:
    """Add an experiment to a study, with one group observed ``count`` times."""
    observation = only_group(body("Experiment", group))["observations"][0]
    res = add_experiment(client, study_id, observations=[observation] * count)
    assert res.status_code == 201, res.text


def test_an_empty_atlas_says_it_has_no_records(client: TestClient) -> None:
    res = client.get("/")

    assert res.status_code == 200
    assert "<strong>0</strong> records" in res.text
    assert "No records found" in res.text


def test_an_empty_list_is_not_an_empty_ul(client: TestClient) -> None:
    res = client.get("/?view=list")

    assert "No records found" in res.text
    assert '<ul class="atlas-list">' not in res.text


def test_a_published_observation_is_a_record(client: TestClient, tree: dict[str, dict]) -> None:
    signout(client)

    res = client.get("/")

    assert "<strong>1</strong> records" in res.text
    # Each part of the record, in words rather than ids.
    assert "edematous pericardial region" in res.text
    assert "<dd>ethanol</dd>" in res.text
    assert "<dd>ti282a; MO1-fgf8a (AB)</dd>" in res.text
    assert "<dd>PMID:22194820</dd>" in res.text
    assert "<dd>Larval:Protruding-mouth</dd>" in res.text


def test_a_record_names_the_chemicals_of_every_exposure_of_its_group(
    client: TestClient, tree: dict[str, dict]
) -> None:
    res = add_experiment(
        client,
        tree["Study"]["id"],
        exposures=[
            {"stressors": [{"chemical_id": "CHEBI:33216"}]},
            {"stressors": [{"chemical_id": "CHEBI:16236"}, {"chemical_id": "CHEBI:33216"}]},
        ],
        observations=[{}],
    )
    assert res.status_code == 201, res.text

    atlas = client.get("/").text
    assert "<dd>bisphenol A, ethanol</dd>" in atlas
    # The observation is one record, however many exposures its group had.
    assert "<strong>2</strong> records" in atlas


def test_an_observation_of_an_unexposed_group_is_a_record(
    client: TestClient, tree: dict[str, dict]
) -> None:
    res = add_experiment(client, tree["Study"]["id"], observations=[{}])
    assert res.status_code == 201, res.text

    assert "<strong>2</strong> records" in client.get("/").text


@pytest.mark.parametrize(
    ("time", "shown"),
    [((5, "day"), "5 days"), ((1, "day"), "1 day"), ((0.5, "hour"), "0.5 hours")],
)
def test_an_observation_with_no_stage_shows_its_age(
    client: TestClient, tree: dict[str, dict], time: tuple[float, str], shown: str
) -> None:
    value, unit = time
    res = add_experiment(
        client,
        tree["Study"]["id"],
        observations=[{"time": {"numeric_value": value, "unit": unit}}],
    )
    assert res.status_code == 201, res.text

    assert f"<dt>Age</dt><dd>{shown}</dd>" in client.get("/").text


def test_an_observation_with_neither_stage_nor_time_shows_a_dash(
    client: TestClient, tree: dict[str, dict]
) -> None:
    add_experiment(client, tree["Study"]["id"], observations=[{}])

    assert "<dt>Age</dt><dd>–</dd>" in client.get("/").text


def test_the_banner_counts_what_is_published(
    client: TestClient, group: int, tree: dict[str, dict]
) -> None:
    # A second group with only a draft is not a contributor yet.
    make_tree(client, make_group(client, "Other Lab"), status="draft")
    today = datetime.now(UTC).date()

    res = client.get("/")

    assert "<dt>Records</dt><dd>1</dd>" in res.text
    assert "<dd>1 lab</dd>" in res.text
    assert f"{today.day} {today:%B %Y}" in res.text


def test_with_nothing_published_the_banner_has_no_last_update(client: TestClient) -> None:
    res = client.get("/")

    assert "<dd>0 labs</dd>" in res.text
    assert "<dd>–</dd>" in res.text


def test_a_draft_is_not_in_the_atlas(client: TestClient, group: int) -> None:
    make_tree(client, group, status="draft")

    # Not even for a member of its group: the atlas is what is public.
    assert "<strong>0</strong> records" in client.get("/").text


def test_the_list_view_shows_the_same_records(client: TestClient, tree: dict[str, dict]) -> None:
    res = client.get("/?view=list")

    assert '<ul class="atlas-list">' in res.text
    assert '<li class="atlas-row">' in res.text
    assert "edematous pericardial region" in res.text


def test_records_come_a_page_at_a_time(
    client: TestClient, group: int, tree: dict[str, dict]
) -> None:
    _add_observations(client, group, tree["Study"]["id"], PAGE_SIZE)

    first = client.get("/").text
    second = client.get("/?page=2").text

    assert f"<strong>{PAGE_SIZE + 1}</strong> records" in first
    assert first.count('<article class="atlas-card">') == PAGE_SIZE
    assert second.count('<article class="atlas-card">') == 1
    assert 'aria-label="Results pages"' in first


def test_a_page_past_the_last_shows_the_last(
    client: TestClient, group: int, tree: dict[str, dict]
) -> None:
    _add_observations(client, group, tree["Study"]["id"], PAGE_SIZE)

    res = client.get("/?page=99")

    assert res.text.count('<article class="atlas-card">') == 1


def test_a_fish_is_described_as_the_client_describes_it() -> None:
    def fish(**kwargs: object) -> Fish:
        return Fish(**{"alleles": [], "transient_reagents": [], **kwargs})

    assert describe_fish(fish(background_name="AB")) == "AB"
    assert describe_fish(fish()) == "Fish"
    assert (
        describe_fish(
            fish(
                background_name="TU",
                alleles=[
                    Allele(allele_symbol="b1", zygosity="homozygous"),
                    Allele(allele_symbol="b2", zygosity="heterozygous"),
                ],
                transient_reagents=[TransientReagent(reagent_symbol="MO1-fgf8a")],
            )
        )
        == "b1/b1; b2/+; MO1-fgf8a (TU)"
    )
