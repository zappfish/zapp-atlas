"""Hand-written request/response models for the group-scoped API.

The generated ``schema.models`` classes match the *data model*, not this API
boundary: they carry ``research_group`` (which these nested routes take from
the path), and they lack the ``created_at``/``updated_at`` columns that
``schema.constraints`` injects after generation. These models are shaped for
the endpoints instead — path-derived ``research_group`` is never accepted in a
body, and responses expose the audit timestamps. ``ResearchGroup`` itself
reuses the generated ``ResearchGroupInput`` and ``ResearchGroup`` (they fit
as-is).

A cabinet entry may carry a ``nickname`` (#113): what the group calls the
chemical, and what it is listed under when picked. ``Nickname`` is the one
definition of what counts as one, shared with the study service. It may also
carry a ``manufacturer`` (#175) — part of the cabinet grain, so the same
chemical from two suppliers is two entries — and a ``vehicle_type`` default.

A membership may carry a ``title`` (#168): what the member does in the group.
It is free text beside ``role``, which is what grants permissions.
"""

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PositiveInt,
    StringConstraints,
    computed_field,
    create_model,
    field_validator,
)
from pydantic.json_schema import SkipJsonSchema

from zapp_atlas.api.layout import SlotKind, layout
from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.models import (
    Experiment,
    Fish,
    FishInput,
    ManufacturerEnum,
    ResearchGroupRoleEnum,
    SequenceAlterationTypeEnum,
    Study,
    VehicleEnum,
)
from zapp_atlas.schema.view import value_for_meaning

# Any ZFIN record id as a CURIE; the schema's per-kind slots are narrower.
_ZFIN_RE = re.compile(r"^ZFIN:ZDB-[A-Z]+-\d{6}-\d+$")


class _FromAttributes(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def blank_to_none(value: object) -> object:
    """Trim a piece of text; text that is blank is no text at all."""
    if isinstance(value, str):
        return value.strip() or None
    return value


# A group's own name for something it works with. Optional wherever it appears,
# and unique within the group when given. The length limit matches the
# ``nickname`` slot's pattern in the schema, which is what the generated models
# and the client enforce; a test holds the two together.
Nickname = Annotated[
    Annotated[str, StringConstraints(max_length=200)] | None,
    BeforeValidator(blank_to_none),
]

# What a member does in the group ("PI", "Lab manager"). Trimmed like a
# nickname, but not unique within the group. The length limit matches the
# ``title`` slot's pattern in the schema.
Title = Annotated[
    Annotated[str, StringConstraints(max_length=200)] | None,
    BeforeValidator(blank_to_none),
]

# Free text that collapses blank to absent, so a rule requiring it (the
# ``other_not_listed`` escape hatches) cannot be satisfied with whitespace.
FreeText = Annotated[str | None, BeforeValidator(blank_to_none)]


class MemberIn(BaseModel):
    """Add a member to a group. ``research_group`` comes from the path."""

    member: Annotated[
        str, StringConstraints(pattern=CLASSES["ResearchGroupMember"].slot("member").pattern)
    ]
    role: ResearchGroupRoleEnum
    title: Title = None


class MemberPatch(BaseModel):
    """Change a member's role, title, or both. A field left out stays as it is,
    and a blank or null title removes it. ``member`` is identity, so it isn't
    patchable."""

    # Optional so that it can be left out; a sent null is refused below, and
    # SkipJsonSchema keeps null out of the published schema.
    role: ResearchGroupRoleEnum | SkipJsonSchema[None] = None
    title: Title = None

    @field_validator("role")
    @classmethod
    def _role_is_kept(cls, value: ResearchGroupRoleEnum | None) -> ResearchGroupRoleEnum:
        if value is None:
            raise ValueError("A member must have a role")
        return value


class MemberOut(_FromAttributes):
    id: int
    member: str
    # Display name from the member's OrcidIdentity row; null until a name has
    # been prefetched from ORCID's public API or set by the person's own login.
    name: str | None = None
    role: ResearchGroupRoleEnum
    title: str | None
    created_at: datetime | None
    updated_at: datetime | None


class CabinetEntryIn(BaseModel):
    """Add a chemical to a group's cabinet. ``research_group`` is path-derived."""

    chemical_id: str
    nickname: Nickname = None
    manufacturer: ManufacturerEnum | None = None
    unrecognized_manufacturer_name: FreeText = None
    vehicle_type: VehicleEnum | None = None


class CabinetEntryPatch(BaseModel):
    """``None`` leaves a field as it is, so a nickname can be set or changed here
    but not removed."""

    chemical_id: str | None = None
    nickname: Nickname = None
    manufacturer: ManufacturerEnum | None = None
    unrecognized_manufacturer_name: FreeText = None
    vehicle_type: VehicleEnum | None = None


class CabinetEntryOut(_FromAttributes):
    id: int
    chemical_id: str
    nickname: str | None
    manufacturer: ManufacturerEnum | None
    unrecognized_manufacturer_name: str | None
    vehicle_type: VehicleEnum | None
    created_at: datetime | None
    updated_at: datetime | None


class TankEntryIn(BaseModel):
    """Add a fish line to a group's tank: the fish as the curator describes it,
    and optionally what the group calls it. ``research_group`` is path-derived."""

    fish: FishInput
    nickname: Nickname = None


class TankEntryOut(_FromAttributes):
    id: int
    fish: Fish
    nickname: str | None
    created_at: datetime | None
    updated_at: datetime | None


# --- ZFIN reference lookups (/api/zfin) -------------------------------------
#
# Read models over ``zapp_atlas.zfin``'s dataclasses. Ids are CURIEs
# (``ZFIN:ZDB-ALT-...``). Vocabulary is ZFIN's own -- ``so_id`` for the kind
# of alteration, its zygosity words, reagent kinds by id prefix -- with the
# schema's value alongside where a form card needs it (``alteration_type``).


class ZfinGeneOut(_FromAttributes):
    gene_id: str
    symbol: str


class ZfinConstructOut(_FromAttributes):
    construct_id: str
    name: str


class ZfinStageOut(_FromAttributes):
    """A developmental stage, and the hours post fertilization it covers:
    from ``start_hours`` up to, but not including, ``end_hours``."""

    stage_id: str
    name: str
    start_hours: float
    end_hours: float


class ZfinWildtypeOut(_FromAttributes):
    fish_id: str
    genotype_id: str
    name: str
    abbreviation: str


class ZfinBackgroundOut(_FromAttributes):
    background_id: str  # a wild-type genotype
    name: str


class ZfinAlleleOut(_FromAttributes):
    allele_id: str
    symbol: str
    name: str  # differs from the symbol for deficiencies and translocations
    so_id: str | None  # the Sequence Ontology term for the kind of alteration
    type_label: str  # ZFIN's words for it
    mutagen: str | None
    is_transgenic: bool
    genes: list[ZfinGeneOut]  # usually one; none for most transgenics
    constructs: list[ZfinConstructOut]  # usually one; more for co-injected lines

    @computed_field  # type: ignore[prop-decorator]
    @property
    def alteration_type(self) -> SequenceAlterationTypeEnum | None:
        """The schema's value for ``so_id``, for an allele card to store; None
        when ZFIN gave no SO term or one the schema does not list."""
        value = value_for_meaning("SequenceAlterationTypeEnum", self.so_id)
        return SequenceAlterationTypeEnum(value) if value else None


class ZfinAlleleSearchOut(BaseModel):
    query: str
    total_matches: int
    results: list[ZfinAlleleOut]


class ZfinGenotypeAlleleOut(_FromAttributes):
    allele_id: str
    symbol: str
    zygosity: str  # unknown | heterozygous | homozygous | complex
    # The parents' zygosity, also "wild type"; None when ZFIN's unique name
    # did not parse.
    mother_zygosity: str | None
    father_zygosity: str | None


class ZfinGenotypeRefOut(_FromAttributes):
    genotype_id: str
    name: str  # as ZFIN writes it, alleles in <sup>
    name_plain: str


class ZfinGenotypeOut(ZfinGenotypeRefOut):
    unique_name: str | None  # ZFIN's zygosity-encoded handle; None for wild types
    alleles: list[ZfinGenotypeAlleleOut]
    backgrounds: list[ZfinBackgroundOut]


class ZfinReagentOut(_FromAttributes):
    reagent_id: str
    symbol: str
    kind: str  # morpholino | crispr | talen
    genes: list[ZfinGeneOut]


class ZfinFishOut(_FromAttributes):
    fish_id: str
    name: str
    name_plain: str
    genotype: ZfinGenotypeRefOut
    backgrounds: list[ZfinBackgroundOut]
    reagents: list[ZfinReagentOut]


class ZfinFishRefOut(_FromAttributes):
    fish_id: str
    name: str
    name_plain: str


class ZfinDescribedAlleleIn(BaseModel):
    allele_id: str
    # ZFIN's words. "unknown" matches only genotypes ZFIN records as unknown.
    zygosity: Literal["unknown", "heterozygous", "homozygous", "complex"]

    @field_validator("allele_id")
    @classmethod
    def _valid_allele(cls, value: str) -> str:
        if not _ZFIN_RE.match(value):
            raise ValueError(f"Invalid ZFIN allele id: {value}")
        return value


class ZfinResolveIn(BaseModel):
    """A fish as the curator describes it. Field names follow the fish data
    model so a draft can be sent as-is."""

    background_id: str | None = None  # a wild-type genotype id
    alleles: list[ZfinDescribedAlleleIn] = []
    reagents: list[str] = []  # transient reagent ids injected into the fish

    @field_validator("background_id")
    @classmethod
    def _valid_background(cls, value: str | None) -> str | None:
        if value is not None and not _ZFIN_RE.match(value):
            raise ValueError(f"Invalid ZFIN genotype id: {value}")
        return value

    @field_validator("reagents")
    @classmethod
    def _valid_reagents(cls, value: list[str]) -> list[str]:
        for reagent_id in value:
            if not _ZFIN_RE.match(reagent_id):
                raise ValueError(f"Invalid ZFIN reagent id: {reagent_id}")
        return value

    @field_validator("alleles")
    @classmethod
    def _one_zygosity_per_allele(cls, value: list[ZfinDescribedAlleleIn]) -> list:
        ids = [a.allele_id for a in value]
        if len(set(ids)) != len(ids):
            raise ValueError("An allele may be listed once")
        return value


class ZfinResolveCandidateOut(_FromAttributes):
    genotype: ZfinGenotypeRefOut
    backgrounds: list[ZfinBackgroundOut]  # as ZFIN recorded them; often none
    fish: list[ZfinFishRefOut]  # of this genotype, carrying exactly the described reagents


class ZfinResolveOut(_FromAttributes):
    """``genotype`` is set when exactly one registered genotype matches the
    description, and ``fish`` when exactly one fish of it carries the
    described reagents; ``candidates`` lists every genotype that matched, so
    an ambiguous description can be shown for what it is."""

    genotype: ZfinGenotypeRefOut | None
    fish: ZfinFishRefOut | None
    candidates: list[ZfinResolveCandidateOut]


class ZfinStatusOut(BaseModel):
    zfin_date: str  # the archive snapshot the bundle was built from
    counts: dict[str, int]


def _alone(model: type[BaseModel], class_name: str) -> type[BaseModel]:
    """A class's model without the resources beneath it."""
    beneath = {s.name for s in layout().slots(class_name) if s.kind is SlotKind.RESOURCE}
    fields = {
        name: (field.annotation, field)
        for name, field in model.model_fields.items()
        if name not in beneath
    }
    return create_model(f"{class_name}Summary", __config__=model.model_config, **fields)


# A study as it is listed: reading one does not load its experiments.
StudySummary = _alone(Study, "Study")


class ExperimentOut(Experiment):
    """An experiment as its own routes return it. Within a study it is the
    schema's ``Experiment``."""

    edit_version: PositiveInt = Field(
        description="How many saves have been made to the experiment, counting the first."
    )


class RevisionSummary(_FromAttributes):
    """One entry in a study's history: which save it was, who made it, and when."""

    version: int
    saved_by: str
    created_at: datetime


class Revision(RevisionSummary):
    """A study as it stood after one save.

    The document is returned as it was stored. It was a ``Study`` when it was
    written, and may not match today's if the schema has changed since.
    """

    document: dict[str, object]
