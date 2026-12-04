"""``_gen/meta.py`` says what the schema says, and only what the server can check."""

from pathlib import Path

import pytest
from linkml_runtime import SchemaView
from linkml_runtime.linkml_model.meta import AnonymousClassExpression, ClassRule, SlotDefinition

from zapp_atlas.schema.meta import CLASSES, ENUMS
from zapp_atlas.schema.meta_gen import UnsupportedRule, classes, enums, rule
from zapp_atlas.schema.metamodel import Presence, Rule

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "zapp_atlas"
    / "schema"
    / "zebrafish_toxicology_atlas_schema.yaml"
)


def _slots(**conditions: SlotDefinition) -> AnonymousClassExpression:
    return AnonymousClassExpression(slot_conditions=conditions)


def test_the_generated_module_is_current() -> None:
    view = SchemaView(str(SCHEMA_PATH))

    assert classes(view) == CLASSES
    assert enums(view) == ENUMS


def test_a_rule_becomes_conditions() -> None:
    translated = rule(
        "Study",
        ClassRule(
            description="An unpublished study\n has a nickname.",
            preconditions=_slots(
                publication=SlotDefinition("publication", value_presence="ABSENT")
            ),
            postconditions=_slots(nickname=SlotDefinition("nickname", required=True)),
        ),
    )

    assert translated == Rule(
        description="An unpublished study has a nickname.",
        when=Presence("publication", present=False),
        then=Presence("nickname", present=True),
    )


def test_an_empty_precondition_is_none() -> None:
    translated = rule(
        "Study",
        ClassRule(
            preconditions=AnonymousClassExpression(),
            postconditions=_slots(nickname=SlotDefinition("nickname", required=True)),
            description="Always.",
        ),
    )

    assert translated.when is None


def test_a_condition_the_server_cannot_check_stops_the_generator() -> None:
    with pytest.raises(UnsupportedRule, match="dose"):
        rule(
            "ExposureEvent",
            ClassRule(
                description="A dose is positive.",
                postconditions=_slots(dose=SlotDefinition("dose", minimum_value=1)),
            ),
        )
