"""The public atlas's records: one per phenotype observation set in a
published study, newest first, a page at a time.

A record carries what its card shows, already in words: the phenotypes'
labels, the chemicals the fish were exposed to, the fish, the study and the
stages the phenotypes were seen at.
"""

from dataclasses import dataclass
from datetime import datetime
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from zapp_atlas.db.revisions import StudyRevision
from zapp_atlas.labels import Labels
from zapp_atlas.schema.pydantic_crud import StudyStatusEnum
from zapp_atlas.schema.sqla import (
    Experiment,
    ExposureEvent,
    Fish,
    Phenotype,
    PhenotypeObservationSet,
    StressorChemical,
    Study,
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
    saved = [
        session.scalar(
            select(func.max(StudyRevision.created_at))
            .join(Study, StudyRevision.study_id == Study.id)
            .where(PUBLISHED)
        ),
        # A study the seed wrote has no revisions; its own row's time stands in.
        session.scalar(select(func.max(Study.updated_at)).where(PUBLISHED)),
    ]
    times = [time for time in saved if time is not None]
    return Stats(
        labs=session.scalar(
            select(func.count(func.distinct(Study.research_group_id))).where(PUBLISHED)
        )
        or 0,
        last_updated=max(times) if times else None,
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
        select(PhenotypeObservationSet, ExposureEvent, Experiment, Study)
        .join(ExposureEvent, PhenotypeObservationSet.ExposureEvent_id == ExposureEvent.id)
        .join(Experiment, ExposureEvent.Experiment_id == Experiment.id)
        .join(Study, Experiment.Study_id == Study.id)
        .where(PUBLISHED)
    )
    total = session.scalar(select(func.count()).select_from(published.subquery())) or 0
    count = max(1, ceil(total / PAGE_SIZE))
    number = max(1, min(number, count))
    rows = session.execute(
        published.options(
            selectinload(PhenotypeObservationSet.phenotype).selectinload(
                Phenotype.phenotype_term_id
            ),
            selectinload(PhenotypeObservationSet.image),
            selectinload(ExposureEvent.stressor),
            selectinload(Experiment.fish).selectinload(Fish.allele),
            selectinload(Experiment.fish).selectinload(Fish.transient_reagent),
        )
        .order_by(PhenotypeObservationSet.id.desc())
        .offset((number - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    records = [
        _record(labels, observations, exposure, experiment, study)
        for observations, exposure, experiment, study in rows
    ]
    return Page(records=records, total=total, number=number, count=count)


def _record(
    labels: Labels,
    observations: PhenotypeObservationSet,
    exposure: ExposureEvent,
    experiment: Experiment,
    study: Study,
) -> Record:
    phenotypes = observations.phenotype
    return Record(
        id=observations.id,
        image=f"/api/images/{observations.image[0].id}" if observations.image else None,
        phenotypes=[p.phenotype_term_id.term_label for p in phenotypes if p.phenotype_term_id],
        chemical=", ".join(_chemical(labels, stressor) for stressor in exposure.stressor),
        fish=describe_fish(experiment.fish) if experiment.fish else "",
        study=study.publication or study.nickname or "",
        # The stages in the order the phenotypes give them, each once.
        age=", ".join(
            labels.label_or_curie(stage)
            for stage in dict.fromkeys(p.stage for p in phenotypes if p.stage)
        ),
    )


def _chemical(labels: Labels, stressor: StressorChemical) -> str:
    if stressor.chemical_id:
        return labels.label_or_curie(stressor.chemical_id)
    return stressor.unrecognized_chemical_name or ""


def describe_fish(fish: Fish) -> str:
    """A fish in one line, as the editing client's ``describeFish`` gives it:
    its alleles and injected reagents on their background, or the wild-type
    line alone when it carries none."""
    parts = [_allele(a.allele_symbol, a.zygosity) for a in fish.allele]
    parts += [r.reagent_symbol for r in fish.transient_reagent]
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
