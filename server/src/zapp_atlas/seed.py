"""Dev seed data. Idempotent — safe to run multiple times.

The dev group, with its member, tank and cabinet, is made here row by row.
The sample studies are documents in ``sample_studies/``: a study's own fields
with its experiments nested in it, each as a request would send it. They are
built as a request's body is, so they are held to the same rules and need
the reference data to be checked against.
"""

import logging
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from zapp_atlas.api.services import study_tree
from zapp_atlas.api.tree import build
from zapp_atlas.db import get_engine, get_session_factory, init_db
from zapp_atlas.reference import open_reference_data
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import (
    ChemicalCabinetEntry,
    Fish,
    FishTankEntry,
    ResearchGroup,
    ResearchGroupMember,
    Study,
)
from zapp_atlas.settings import AppSettings, load_settings

logger = logging.getLogger(__name__)

SAMPLE_STUDIES = sorted((Path(__file__).parent / "sample_studies").glob("*.yaml"))

# The dev sign-in's identity (ZAPP_DEV_AUTH), so a preview opens on a group
# that already holds a tank and a cabinet rather than an empty dashboard.
DEV_GROUP_NAME = "Zebrafish Toxicology Lab"
DEV_MEMBER = "ORCID:0000-0002-1825-0097"

AB_GENOTYPE = "ZFIN:ZDB-GENO-960809-7"
AB_FISH = "ZFIN:ZDB-FISH-150901-27842"


def _ab_fish() -> Fish:
    """Wild-type AB: the background is the line itself, with ZFIN's genotype
    and fish ids for it."""
    return Fish(
        background_zfin_id=AB_GENOTYPE,
        background_name="AB",
        genotype_zfin_id=AB_GENOTYPE,
        fish_zfin_id=AB_FISH,
    )


def _build_dev_group(session: Session) -> ResearchGroup:
    """A group for the dev identity, with a fish in its tank and chemicals in
    its cabinet.

    Previews have no volume, so this runs again on every restart; each piece
    is looked up before it is added.
    """
    group = session.query(ResearchGroup).filter_by(name=DEV_GROUP_NAME).one_or_none()
    if group is None:
        group = ResearchGroup(name=DEV_GROUP_NAME)
        session.add(group)
        session.flush()

    membership = (
        session.query(ResearchGroupMember)
        .filter_by(research_group_id=group.id, member=DEV_MEMBER)
        .one_or_none()
    )
    if membership is None:
        session.add(
            ResearchGroupMember(research_group_id=group.id, member=DEV_MEMBER, role="admin")
        )

    # Under the nickname the group would pick the line by.
    entry = (
        session.query(FishTankEntry)
        .filter_by(research_group_id=group.id, nickname="AB")
        .one_or_none()
    )
    if entry is None:
        session.add(FishTankEntry(research_group_id=group.id, nickname="AB", fish=_ab_fish()))

    # Bisphenol A, retinoic acid, malathion and trichlorfon.
    for chemical_id in ("CHEBI:33216", "CHEBI:15367", "CHEBI:6651", "CHEBI:6908"):
        entry = (
            session.query(ChemicalCabinetEntry)
            .filter_by(research_group_id=group.id, chemical_id=chemical_id)
            .one_or_none()
        )
        if entry is None:
            session.add(ChemicalCabinetEntry(research_group_id=group.id, chemical_id=chemical_id))

    return group


def _add_sample_study(session: Session, group_id: int, document: dict) -> None:
    """Store a sample study as the dev member's, unless its publication is here.

    One that is here is left as it is, whatever has been done to it since.
    """
    experiments = document.pop("experiments")
    body = models.StudyInput.model_validate(document | {"research_group": group_id})
    here = select(Study.id).where(Study.publication == body.publication)
    if session.scalars(here).first() is not None:
        return
    study = build(session, "Study", body)
    study.experiments = [
        build(session, "Experiment", models.ExperimentInput.model_validate(experiment))
        for experiment in experiments
    ]
    study_tree.store(
        session, "Study", study, parent=None, saved_by=DEV_MEMBER, returning=models.Study
    )


def seed(session: Session) -> None:
    """Seed the database with the dev group, what it keeps, and the sample studies.

    The session carries the reference data, as a request's does. Without it
    no study can be checked, so the sample studies are left out.
    """
    group_id = _build_dev_group(session).id
    session.commit()

    if not (session.info["labels"].available and session.info["zfin"].available):
        logger.warning(
            "The reference data is not installed, so the sample studies are not seeded. "
            "Build the extdata bundle with `just extdata`."
        )
        return
    for path in SAMPLE_STUDIES:
        _add_sample_study(session, group_id, yaml.safe_load(path.read_text()))


def seed_database(settings: AppSettings) -> None:
    engine = get_engine(settings.db_path)
    init_db(engine)
    reference = open_reference_data(settings.extdata_dir)
    with get_session_factory(engine, reference, writes=True)() as session:
        seed(session)


def main() -> None:
    seed_database(load_settings())
    print("Seeded.")


if __name__ == "__main__":
    main()
