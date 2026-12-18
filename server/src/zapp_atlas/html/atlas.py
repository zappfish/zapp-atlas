"""The public atlas's records: one per observation in a published study,
newest first, a page at a time.

A record carries what its card shows, already in words: the phenotypes'
labels, the chemicals its treatment group was exposed to, the fish, the study
and the stage the observation was made at or, where it gives none, the age.
"""

from dataclasses import dataclass
from datetime import datetime
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from zapp_atlas.db.revisions import StudyRevision
from zapp_atlas.labels import Labels
from zapp_atlas.schema.models import StudyStatusEnum
from zapp_atlas.schema.sqla import (
    DevelopmentalTime,
    Experiment,
    ExposureEvent,
    Fish,
    Observation,
    Phenotype,
    StressorChemical,
    Study,
    TreatmentGroup,
)

PAGE_SIZE = 12

PUBLISHED = Study.status == StudyStatusEnum.published.value


@dataclass(frozen=True)
class Stats:
    labs: int
    """Research groups with a published study."""
    last_updated: datetime | None
    """When a published study was last saved; None while there are none."""


def stats(session: Session) -> Stats:
    return Stats(
        labs=session.scalar(
            select(func.count(func.distinct(Study.research_group_id))).where(PUBLISHED)
        )
        or 0,
        # Every save of a study, the first included, is one of its revisions.
        last_updated=session.scalar(
            select(func.max(StudyRevision.created_at))
            .join(Study, StudyRevision.study_id == Study.id)
            .where(PUBLISHED)
        ),
    )


@dataclass(frozen=True)
class Record:
    id: int
    image: str | None
    """Where the first of its images is served, if it has one."""
    phenotypes: list[str]
    chemical: str
    fish: str
    study: str
    age: str


@dataclass(frozen=True)
class Page:
    records: list[Record]
    total: int
    """Records on every page, not just this one."""
    number: int
    count: int
    """How many pages there are; one, even when there are no records."""


def page(session: Session, labels: Labels, number: int) -> Page:
    """One page of records. A number outside the pages there are is taken as
    the nearest page that exists."""
    published = (
        select(Observation, TreatmentGroup, Study)
        .join(TreatmentGroup, Observation.TreatmentGroup_id == TreatmentGroup.id)
        .join(Experiment, TreatmentGroup.Experiment_id == Experiment.id)
        .join(Study, Experiment.Study_id == Study.id)
        .where(PUBLISHED)
    )
    total = session.scalar(select(func.count()).select_from(published.subquery())) or 0
    count = max(1, ceil(total / PAGE_SIZE))
    number = max(1, min(number, count))
    rows = session.execute(
        published.options(
            selectinload(Observation.phenotypes).selectinload(Phenotype.phenotype_term_id),
            selectinload(Observation.images),
            selectinload(Observation.time),
            selectinload(TreatmentGroup.exposures).selectinload(ExposureEvent.stressors),
            selectinload(TreatmentGroup.fish).selectinload(Fish.alleles),
            selectinload(TreatmentGroup.fish).selectinload(Fish.transient_reagents),
        )
        .order_by(Observation.id.desc())
        .offset((number - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    records = [_record(labels, observation, group, study) for observation, group, study in rows]
    return Page(records=records, total=total, number=number, count=count)


def _record(
    labels: Labels, observation: Observation, group: TreatmentGroup, study: Study
) -> Record:
    # Each chemical once, in the order the group's exposures give them.
    chemicals = dict.fromkeys(
        _chemical(labels, stressor)
        for exposure in group.exposures
        for stressor in exposure.stressors
    )
    return Record(
        id=observation.id,
        image=f"/api/images/{observation.images[0].id}" if observation.images else None,
        phenotypes=[
            p.phenotype_term_id.term_label for p in observation.phenotypes if p.phenotype_term_id
        ],
        chemical=", ".join(chemicals),
        fish=describe_fish(group.fish) if group.fish else "",
        study=study.publication or study.nickname or "",
        age=_age(labels, observation),
    )


def _age(labels: Labels, observation: Observation) -> str:
    if observation.stage:
        return labels.label_or_curie(observation.stage)
    if observation.time:
        return describe_age(observation.time)
    return ""


def describe_age(age: DevelopmentalTime) -> str:
    """An age in words: "5 days", "1 hour", "0.5 days"."""
    unit = age.unit if age.numeric_value == 1 else f"{age.unit}s"
    return f"{age.numeric_value:g} {unit}"


def _chemical(labels: Labels, stressor: StressorChemical) -> str:
    if stressor.chemical_id:
        return labels.label_or_curie(stressor.chemical_id)
    return stressor.unrecognized_chemical_name or ""


def describe_fish(fish: Fish) -> str:
    """A fish in one line, as the editing client's ``describeFish`` gives it:
    its alleles and injected reagents on their background, or the wild-type
    line alone when it carries none."""
    parts = [_allele(a.allele_symbol, a.zygosity) for a in fish.alleles]
    parts += [r.reagent_symbol for r in fish.transient_reagents]
    if not parts:
        return fish.background_name or "Fish"
    alleles = "; ".join(parts)
    return f"{alleles} ({fish.background_name})" if fish.background_name else alleles


def _allele(symbol: str, zygosity: str) -> str:
    match zygosity:
        case "homozygous":
            return f"{symbol}/{symbol}"
        case "heterozygous":
            return f"{symbol}/+"
        case _:
            return symbol
