"""Dev seed data. Idempotent — safe to run multiple times."""

from sqlalchemy.orm import Session

from zapp_atlas.db import get_engine, get_session_factory, init_db
from zapp_atlas.schema.sqla import (
    ChemicalCabinetEntry,
    Fish,
    FishTankEntry,
    ResearchGroup,
    ResearchGroupMember,
)
from zapp_atlas.settings import load_settings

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
    for chemical_id in ("CHEBI:33216", "CHEBI:15367", "CHEBI:6651", "CHEBI:9747"):
        entry = (
            session.query(ChemicalCabinetEntry)
            .filter_by(research_group_id=group.id, chemical_id=chemical_id)
            .one_or_none()
        )
        if entry is None:
            session.add(ChemicalCabinetEntry(research_group_id=group.id, chemical_id=chemical_id))

    return group


def seed(session: Session) -> None:
    """Seed the database with the dev group and what it keeps."""
    _build_dev_group(session)
    session.commit()


def main() -> None:
    engine = get_engine(load_settings().db_path)
    init_db(engine)
    Session = get_session_factory(engine, writes=True)
    with Session() as session:
        seed(session)
    print("Seeded.")


if __name__ == "__main__":
    main()
