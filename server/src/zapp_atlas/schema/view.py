"""Helpers over the LinkML schema, as ``schema.meta`` states it."""

from functools import cache

from zapp_atlas.schema.meta import CLASSES, ENUMS
from zapp_atlas.schema.metamodel import SchemaSlot

# Classes whose rows are shared reference data, looked up by a natural
# identifier, descend from this.
REFERENCE_BASES = ("OntologyEntity",)


def column_name(class_name: str, slot_name: str) -> str:
    """The column ``gen-sqla`` keeps a slot in.

    A slot whose range is another class is kept as that class's identifier, in
    ``<slot>_<identifier>`` (``research_group`` -> ``research_group_id``), and
    the slot's own name goes to a relationship. Any other slot keeps its name.
    """
    range_name = CLASSES[class_name].slot(slot_name).range
    if range_name not in CLASSES:
        return slot_name
    return f"{slot_name}_{CLASSES[range_name].identifier}"


def is_link(slot: SchemaSlot) -> bool:
    """Does this slot name several rows elsewhere by their ids?"""
    return slot.multivalued and not slot.inlined and slot.range in CLASSES


def is_reference(class_name: str) -> bool:
    """Is this a class of shared rows, as opposed to rows their parent owns?"""
    return any(base in CLASSES[class_name].ancestors for base in REFERENCE_BASES)


@cache
def value_for_meaning(enum_name: str, curie: str | None) -> str | None:
    """The permissible value of an enum whose ``meaning`` is ``curie``, if any.

    How an ontology term in reference data (a ZFIN allele's SO type) becomes
    one of the schema's own values: the mapping is the enum's meanings in the
    YAML, so a value added there is understood here without a Python edit.
    """
    if curie is None:
        return None
    for value in ENUMS[enum_name].values:
        if value.meaning == curie:
            return value.text
    return None


def owned_slots(class_name: str) -> list[str]:
    """The slots of a class holding inlined objects that exist only as part of it."""
    return [
        slot.name
        for slot in CLASSES[class_name].slots
        if slot.inlined and slot.range in CLASSES and not is_reference(slot.range)
    ]
