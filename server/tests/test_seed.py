"""Tests for the dev seed script."""

import logging
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from support import CURATOR, signin

from zapp_atlas import seed as seeding
from zapp_atlas.db import get_engine, get_session_factory
from zapp_atlas.db.revisions import StudyRevision
from zapp_atlas.reference import open_reference_data
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import (
    ChemicalCabinetEntry,
    Experiment,
    FishTankEntry,
    ResearchGroup,
    ResearchGroupMember,
    Study,
)
from zapp_atlas.seed import DEV_GROUP_NAME, DEV_MEMBER, seed, seed_database
from zapp_atlas.settings import AppSettings

SEEDED = (
    ResearchGroup,
    ResearchGroupMember,
    FishTankEntry,
    ChemicalCabinetEntry,
    Study,
    Experiment,
    StudyRevision,
)
PUBLICATIONS = {"PMID:22194820", "PMID:40359302", "PMID:41812223"}


def _counts(session: Session) -> list[int]:
    return [session.scalar(select(func.count()).select_from(model)) for model in SEEDED]


@pytest.fixture
def no_bundle(session: Session, tmp_path: Path) -> None:
    """Leave the session with nowhere to look a term or a fish up."""
    session.info.update(open_reference_data(tmp_path / "absent"))


def test_seed_creates_the_dev_group_with_its_tank_and_cabinet(session: Session) -> None:
    seed(session)

    group = session.scalars(select(ResearchGroup)).one()
    assert group.name == DEV_GROUP_NAME
    member = session.scalars(select(ResearchGroupMember)).one()
    assert (member.member, member.role) == (DEV_MEMBER, "admin")
    assert session.scalars(select(FishTankEntry)).one().fish.background_name == "AB"
    assert session.scalar(select(func.count()).select_from(ChemicalCabinetEntry)) == 4


def test_the_cabinet_holds_what_the_sample_studies_use(session: Session) -> None:
    seed(session)

    stocked = set(session.scalars(select(ChemicalCabinetEntry.chemical_id)))
    used = {
        stressor.chemical_id
        for study in session.scalars(select(Study))
        for experiment in study.experiments
        for group in experiment.treatment_groups
        for exposure in group.exposures
        for stressor in exposure.stressors
    }
    assert used == stocked
    # Trichlorfon, by the id the reference data has for it.
    assert session.info["labels"].label("CHEBI:6908") == "trichlorfon"
    assert "CHEBI:6908" in used


def test_seed_stores_the_sample_studies_as_the_dev_members(session: Session) -> None:
    seed(session)

    studies = list(session.scalars(select(Study).order_by(Study.id)))
    assert {study.publication for study in studies} == PUBLICATIONS
    group = session.scalars(select(ResearchGroup)).one()
    for study in studies:
        assert (study.status, study.research_group_id) == ("published", group.id)
        assert study.annotators == [DEV_MEMBER]
        [group_row] = study.experiments[0].treatment_groups
        assert group_row.fish.background_name == "AB"
        assert group_row.fish.fish_zfin_id
        assert group_row.exposures[0].exposure_type.term_label
        assert group_row.observations[0].phenotypes[0].phenotype_term_id.term_label

        # One revision, of the whole study as the API returns it.
        [revision] = session.scalars(
            select(StudyRevision).where(StudyRevision.study_id == study.id)
        )
        assert (revision.version, revision.saved_by) == (1, DEV_MEMBER)
        whole = models.Study.model_validate(study, from_attributes=True)
        assert revision.document == whole.model_dump(mode="json")
        assert revision.document["experiments"][0]["treatment_groups"][0]["observations"]


def test_seed_is_idempotent(session: Session) -> None:
    seed(session)
    first = _counts(session)

    seed(session)

    assert _counts(session) == first
    assert first[SEEDED.index(Study)] == 3


def test_seeding_again_leaves_an_edited_study_as_it_is(session: Session) -> None:
    seed(session)
    study = session.scalars(select(Study).where(Study.publication == "PMID:22194820")).one()
    study.description = "Edited since."
    session.delete(study.experiments[0])
    session.commit()

    seed(session)

    session.expire_all()
    assert (study.description, study.experiments) == ("Edited since.", [])
    assert session.scalar(select(func.count()).select_from(Study)) == 3


@pytest.mark.usefixtures("no_bundle")
def test_without_reference_data_only_the_dev_group_is_seeded(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="zapp_atlas.seed"):
        seed(session)
        seed(session)

    assert "the sample studies are not seeded" in caplog.text
    assert _counts(session) == [1, 1, 1, 4, 0, 0, 0]


def test_a_sample_study_the_schema_refuses_is_an_error(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    invalid = tmp_path / "invalid.yaml"
    invalid.write_text("publication: PMID:1\nstatus: published\nexperiments:\n  - name: 3\n")
    monkeypatch.setattr(seeding, "SAMPLE_STUDIES", [invalid])

    with pytest.raises(ValidationError):
        seed(session)

    session.rollback()
    assert session.scalar(select(func.count()).select_from(Study)) == 0


def test_the_app_seeds_as_it_starts(make_client: Callable[..., TestClient]) -> None:
    client = make_client(skip_seed=False)

    studies = client.get("/api/studies").json()
    assert {study["publication"] for study in studies} == PUBLICATIONS
    assert all(study["annotators"] == [DEV_MEMBER] for study in studies)
    # A study's history is its group's to read, and the curator is the group's member.
    signin(client, CURATOR)
    [revision] = client.get(f"/api/studies/{studies[0]['id']}/revisions").json()
    assert revision["saved_by"] == DEV_MEMBER
    # Every sample study's observation is a record of the Atlas.
    atlas = client.get("/").text
    assert "<strong>3</strong> records" in atlas
    assert "<dd>malathion, trichlorfon</dd>" in atlas


def test_the_app_starts_without_reference_data(
    make_client: Callable[..., TestClient], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="zapp_atlas.seed"):
        client = make_client(skip_seed=False, extdata_dir=tmp_path / "absent")

    assert "the sample studies are not seeded" in caplog.text
    assert client.get("/api/studies").json() == []
    signin(client, CURATOR)
    [group] = client.get("/api/research-groups").json()
    assert group["name"] == DEV_GROUP_NAME
    assert len(client.get(f"/api/research-groups/{group['id']}/chemical-cabinet").json()) == 4
    assert len(client.get(f"/api/research-groups/{group['id']}/fish-tank").json()) == 1


@pytest.mark.parametrize("bundled", [True, False])
def test_the_command_seeds_the_database_it_is_pointed_at(
    settings: AppSettings, tmp_path: Path, bundled: bool
) -> None:
    pointed = settings.model_copy(
        update={
            "db_path": tmp_path / "seeded" / "zapp.db",
            "extdata_dir": settings.extdata_dir if bundled else tmp_path / "absent",
        }
    )

    seed_database(pointed)
    seed_database(pointed)

    with get_session_factory(get_engine(pointed.db_path))() as session:
        assert _counts(session) == [1, 1, 1, 4, *([3, 3, 3] if bundled else [0, 0, 0])]
