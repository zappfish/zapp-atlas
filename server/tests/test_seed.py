"""Tests for the dev seed script."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from zapp_atlas.schema.sqla import (
    ChemicalCabinetEntry,
    FishTankEntry,
    ResearchGroup,
    ResearchGroupMember,
)
from zapp_atlas.seed import DEV_GROUP_NAME, DEV_MEMBER, seed

SEEDED = (ResearchGroup, ResearchGroupMember, FishTankEntry, ChemicalCabinetEntry)


def _counts(session: Session) -> list[int]:
    return [session.scalar(select(func.count()).select_from(model)) for model in SEEDED]


def test_seed_creates_the_dev_group_with_its_tank_and_cabinet(session: Session) -> None:
    seed(session)

    group = session.scalars(select(ResearchGroup)).one()
    assert group.name == DEV_GROUP_NAME
    member = session.scalars(select(ResearchGroupMember)).one()
    assert (member.member, member.role) == (DEV_MEMBER, "admin")
    assert session.scalars(select(FishTankEntry)).one().fish.background_name == "AB"
    assert session.scalar(select(func.count()).select_from(ChemicalCabinetEntry)) == 4


def test_seed_is_idempotent(session: Session) -> None:
    seed(session)
    first = _counts(session)

    seed(session)

    assert _counts(session) == first
