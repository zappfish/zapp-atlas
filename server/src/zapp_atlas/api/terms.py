"""Checking the ontology terms a request names against the reference bundle.

A body says which term it means by its CURIE. Which ontology a slot draws
from is declared in the schema as ``id_prefixes``, on a slot that holds a
CURIE or on a class of shared term rows. A CURIE with another prefix is
refused, and so is one the bundle does not have. A term's label is the
bundle's, whatever the body says: a shared term's row is seen by every study
that names the term, so no request may word it.

Unlike the rest of ``api`` this names slots, since reading a term's id and
writing its label is about those two in particular.
"""

from pydantic import BaseModel
from sqlalchemy.orm import Session

from zapp_atlas.api.errors import SchemaRuleViolation, at
from zapp_atlas.labels import Labels
from zapp_atlas.schema.meta import CLASSES


class ReferenceDataMissing(RuntimeError):
    """labels.db is not installed, so no term can be checked."""


def checked(labels: Labels, prefixes: tuple[str, ...], curie: str) -> str:
    """The bundle's label for a term a slot may hold."""
    prefix = curie.partition(":")[0]
    if prefix not in prefixes:
        raise SchemaRuleViolation(f"{curie} is not a term from {' or '.join(prefixes)}.")
    if not labels.available:
        raise ReferenceDataMissing(
            "The reference data is not installed, so terms cannot be checked. "
            "Build the extdata bundle with `just extdata`."
        )
    label = labels.label(curie)
    if label is None:
        raise SchemaRuleViolation(f"{curie} is not a term {prefix} has.")
    return label


def term_values(session: Session, class_name: str, body: BaseModel) -> dict[str, object]:
    """What a shared term's row is stored with: what the body says, with the
    bundle's label in place of the body's."""
    values = body.model_dump()
    prefixes = CLASSES[class_name].id_prefixes
    with at("term_uri"):
        label = checked(session.info["labels"], prefixes, values["term_uri"])
    return values | {"term_label": label}
