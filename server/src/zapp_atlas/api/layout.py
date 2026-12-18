"""How the API divides the data model into what is saved together.

The model nests: a study contains experiments, an experiment contains
treatment groups, a group holds its exposure events beside its observations,
and an observation has images. Three of those classes are *resources*, saved
through routes of their own. A resource's request body carries its own fields
and everything it owns beneath it, and stops at the next resource down.

This module declares structure only: which classes are resources, which of
the rows a resource owns keep their ids between saves, and which classes
stand outside the study tree. Everything else -- what a resource owns, what
it merely refers to, where it stops, what holds what -- is read from the
LinkML schema, as ``schema.meta`` states it.
``tests/test_api_layout.py`` fails when the two disagree, so a class added to
the schema has to be placed here before the suite passes again.
"""

from dataclasses import dataclass
from enum import Enum
from functools import cache

from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.metamodel import SchemaSlot
from zapp_atlas.schema.view import column_name, is_link, is_reference

# The classes of the study tree with routes of their own, outermost first.
RESOURCES = (
    "Study",
    "Experiment",
    # An image's row keys its stored file, so it cannot be replaced along with
    # the rest of an experiment.
    "Image",
)

# Rows that keep their ids from one save of their resource to the next: images
# hang from observations, and observations name treatment groups as controls.
# A body lists these in full and says which saved row each entry is. Everything
# else a resource owns is replaced outright.
RECONCILED = ("TreatmentGroup", "ExposureEvent", "Observation")

# Classes outside the study tree, served by routes of their own.
STANDALONE = (
    "ResearchGroup",
    "ResearchGroupMember",
    "ChemicalCabinetEntry",
    "FishTankEntry",
)

# The classes whose request bodies are generated, along with everything those
# bodies reach. The other standalone classes take their research group from the
# path, so their bodies are written by hand in ``api/models.py``.
BODIES = (*RESOURCES, "ResearchGroup")


class SlotKind(Enum):
    VALUE = "value"
    """A scalar, a list of scalars, or the id of a row that lives elsewhere."""

    OWNED = "owned"
    """An inlined object that exists only as part of this one."""

    REFERENCE = "reference"
    """An inlined object standing for a shared row, found by its identifier."""

    RESOURCE = "resource"
    """An inlined object that is a resource of its own, not part of this body."""

    LINK = "link"
    """Rows elsewhere in the tree, named by their ids. Linking to a row does
    not make it part of this one."""

    DERIVED = "derived"
    """A value the server works out when the row is saved, declared ``readonly``
    in the schema. Returned, but not part of a body."""


@dataclass(frozen=True)
class Slot:
    name: str
    kind: SlotKind
    range: str
    """A class, an enum or a type. In a ``VALUE`` or ``LINK`` slot a class
    stands for the id of one of its rows."""
    multivalued: bool
    prefixes: tuple[str, ...]
    """The ontologies a CURIE in this slot may come from, by prefix, where the
    schema says (``id_prefixes``). Empty for a slot that holds no term."""
    attribute: str
    """Where a row keeps the slot's value. An inlined object is the row's
    relationship of the slot's name; anything else is in the slot's column,
    which for the id of a row elsewhere is not named for the slot."""


@dataclass(frozen=True)
class Container:
    """What holds the rows of a class: another class, in one of its slots."""

    class_name: str
    slot: str


class Layout:
    def slots(self, class_name: str) -> tuple[Slot, ...]:
        """Every slot of a class except its generated ``id``."""
        return tuple(
            Slot(
                name=slot.name,
                kind=_kind(slot),
                range=slot.range,
                multivalued=slot.multivalued,
                prefixes=slot.id_prefixes,
                attribute=slot.name if slot.inlined else column_name(class_name, slot.name),
            )
            for slot in CLASSES[class_name].slots
            if slot.name != "id"
        )

    def is_shared(self, class_name: str) -> bool:
        """Is this a class of shared reference rows, found by a natural identifier?"""
        return is_reference(class_name)

    def body_slots(self, class_name: str) -> tuple[Slot, ...]:
        """The slots a request body for this class carries."""
        return tuple(
            slot
            for slot in self.slots(class_name)
            if slot.kind not in (SlotKind.RESOURCE, SlotKind.DERIVED)
        )

    def stored_slots(self, class_name: str) -> tuple[Slot, ...]:
        """The slots of a body that are stored as part of the row: all but its
        links, which are made once the rows they name are known."""
        return tuple(slot for slot in self.body_slots(class_name) if slot.kind is not SlotKind.LINK)

    def within(self, resource: str) -> frozenset[str]:
        """The classes a resource's body reaches: what it owns and what it refers to."""
        found: set[str] = set()
        pending = [resource]
        while pending:
            for slot in self.body_slots(pending.pop()):
                if slot.kind in (SlotKind.OWNED, SlotKind.REFERENCE) and slot.range not in found:
                    found.add(slot.range)
                    pending.append(slot.range)
        return frozenset(found)

    def is_replacement_list(self, slot: Slot) -> bool:
        """Must a body give this slot's list, if only an empty one?

        A list of rows that keep their ids says which of them stay, so leaving
        it out would delete them all.
        """
        return slot.kind is SlotKind.OWNED and slot.multivalued and slot.range in RECONCILED

    def is_keyed(self, class_name: str) -> bool:
        """Can a request refer to a row of this class that it is itself creating?

        Only where a body both creates rows of the class and links to them.
        Such a row has no id yet, so the request gives it a key.
        """
        return class_name in RECONCILED and any(
            slot.kind is SlotKind.LINK and slot.range == class_name
            for definition in CLASSES.values()
            for slot in self.slots(definition.name)
        )

    def container(self, class_name: str) -> Container | None:
        """What holds the rows of a class of the study tree; nothing holds a study.

        Asked only of a class held in one place. A fish is part of a treatment
        group or of a tank entry, so it has no one container.
        """
        holders = [
            Container(holder, slot.name)
            for holder, definition in CLASSES.items()
            if not definition.abstract
            for slot in self._holding(holder)
            if slot.range == class_name
        ]
        [found] = holders or [None]
        return found

    def leading_to(self, class_name: str, held: str) -> tuple[Slot, ...]:
        """The slots of a class through which its rows hold rows of ``held``,
        however far beneath."""
        return tuple(
            slot
            for slot in self._holding(class_name)
            if slot.range == held or self.leading_to(slot.range, held)
        )

    def _holding(self, class_name: str) -> tuple[Slot, ...]:
        """The slots whose rows are part of this class's row."""
        return tuple(
            slot
            for slot in self.slots(class_name)
            if slot.kind in (SlotKind.OWNED, SlotKind.RESOURCE)
        )


def _kind(slot: SchemaSlot) -> SlotKind:
    if slot.readonly:
        return SlotKind.DERIVED
    if is_link(slot):
        return SlotKind.LINK
    if slot.range not in CLASSES or not slot.inlined:
        return SlotKind.VALUE
    if slot.range in RESOURCES:
        return SlotKind.RESOURCE
    if is_reference(slot.range):
        return SlotKind.REFERENCE
    return SlotKind.OWNED


@cache
def layout() -> Layout:
    return Layout()
