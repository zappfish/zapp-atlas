"""Write ``_gen/meta.py``: the classes and enums of a LinkML schema, as ``schema.metamodel`` types.

A rule is translated only as far as ``schema.metamodel`` can say it; any other
construct stops the generator, since the server could not check it.

    python -m zapp_schema.meta_gen SCHEMA.yaml
"""

import sys

from linkml_runtime import SchemaView
from linkml_runtime.linkml_model.meta import (
    AnonymousClassExpression,
    ClassRule,
    PresenceEnum,
    SlotDefinition,
)
from zapp_atlas.schema.metamodel import (
    AllOf,
    AnyOf,
    Condition,
    Equals,
    PermissibleValue,
    Presence,
    Rule,
    SchemaClass,
    SchemaEnum,
    SchemaSlot,
    UniqueKey,
)

HEADER = """\
from zapp_atlas.schema.metamodel import (
    AllOf,
    AnyOf,
    Equals,
    PermissibleValue,
    Presence,
    Rule,
    SchemaClass,
    SchemaEnum,
    SchemaSlot,
    UniqueKey,
)
"""


class UnsupportedRule(Exception):
    pass


def schema_class(view: SchemaView, name: str) -> SchemaClass:
    definition = view.get_class(name)
    identifier = view.get_identifier_slot(name)
    return SchemaClass(
        name=name,
        abstract=bool(definition.abstract),
        ancestors=tuple(view.class_ancestors(name)),
        identifier=identifier.name if identifier else None,
        id_prefixes=tuple(definition.id_prefixes),
        slots=tuple(
            schema_slot(view.induced_slot(slot_name, name)) for slot_name in view.class_slots(name)
        ),
        unique_keys=tuple(
            UniqueKey(name=key_name, slots=tuple(key.unique_key_slots))
            for key_name, key in definition.unique_keys.items()
        ),
        annotations=tuple(definition.annotations),
        rules=tuple(rule(name, r) for r in definition.rules),
    )


def schema_slot(slot: SlotDefinition) -> SchemaSlot:
    return SchemaSlot(
        name=slot.name,
        range=slot.range,
        multivalued=bool(slot.multivalued),
        inlined=bool(slot.inlined),
        required=bool(slot.required),
        readonly=bool(slot.readonly),
        pattern=slot.pattern,
        id_prefixes=tuple(slot.id_prefixes),
        examples=tuple(example.value for example in slot.examples if example.value is not None),
    )


def rule(class_name: str, definition: ClassRule) -> Rule:
    if definition.elseconditions or definition.bidirectional or definition.deactivated:
        raise UnsupportedRule(f"{class_name}: only preconditions and postconditions are supported")
    if definition.postconditions is None:
        raise UnsupportedRule(f"{class_name}: a rule needs postconditions")
    preconditions = definition.preconditions
    # An empty precondition, which the schema writes for gen-doc's sake, is none.
    unconditional = preconditions is None or preconditions == AnonymousClassExpression()
    return Rule(
        description=" ".join(definition.description.split()),
        when=None if unconditional else condition(class_name, preconditions),
        then=condition(class_name, definition.postconditions),
    )


def condition(class_name: str, expression: AnonymousClassExpression) -> Condition:
    if expression.is_a or expression.none_of or expression.exactly_one_of:
        raise UnsupportedRule(f"{class_name}: unsupported expression {expression}")
    parts = [slot_condition(class_name, s) for s in expression.slot_conditions.values()]
    parts += [condition(class_name, e) for e in expression.all_of]
    if expression.any_of:
        parts.append(AnyOf(tuple(condition(class_name, e) for e in expression.any_of)))
    if not parts:
        raise UnsupportedRule(f"{class_name}: empty expression")
    return parts[0] if len(parts) == 1 else AllOf(tuple(parts))


def slot_condition(class_name: str, slot: SlotDefinition) -> Condition:
    match slot:
        case SlotDefinition(value_presence=PresenceEnum() as presence):
            return Presence(slot.name, present=presence == PresenceEnum("PRESENT"))
        case SlotDefinition(equals_string=str() as value):
            return Equals(slot.name, value)
        case SlotDefinition(required=True):
            return Presence(slot.name, present=True)
        case _:
            raise UnsupportedRule(f"{class_name}: unsupported condition on {slot.name}")


def schema_enum(view: SchemaView, name: str) -> SchemaEnum:
    return SchemaEnum(
        name=name,
        values=tuple(
            PermissibleValue(text=text, meaning=value.meaning)
            for text, value in view.get_enum(name).permissible_values.items()
        ),
    )


def classes(view: SchemaView) -> dict[str, SchemaClass]:
    return {name: schema_class(view, name) for name in view.all_classes()}


def enums(view: SchemaView) -> dict[str, SchemaEnum]:
    return {name: schema_enum(view, name) for name in view.all_enums()}


def _entries(values: dict[str, object]) -> str:
    return "".join(f"    {name!r}: {value!r},\n" for name, value in values.items())


def render(view: SchemaView) -> str:
    return (
        f"{HEADER}\n"
        f"CLASSES: dict[str, SchemaClass] = {{\n{_entries(classes(view))}}}\n\n"
        f"ENUMS: dict[str, SchemaEnum] = {{\n{_entries(enums(view))}}}\n"
    )


def main() -> None:
    [schema_path] = sys.argv[1:]
    print(render(SchemaView(schema_path)), end="")


if __name__ == "__main__":
    main()
