"""Post-process ``gen-json-schema`` output for the client.

Reads the generator's JSON Schema on stdin and writes the client's copy on
stdout. These things happen here that the generator does not do itself.

**Unconditional class rules are made effective.** A LinkML rule with
``postconditions`` and no ``preconditions`` is emitted as a bare ``then`` with
no ``if`` beside it. JSON Schema only applies ``then`` as the consequent of an
``if``, so a ``then`` on its own is ignored -- the constraint is silently
dropped rather than enforced. StressorChemical's "must have chemical_id or
unrecognized_chemical_name" rule is one of these. Hoisting the ``then`` in
place says the same thing unconditionally, which is what the rule means.
Rules that do carry a precondition already emit a real ``if``/``then`` pair
and are left alone.

**"When X is absent" rules count a blank X as absent.** A precondition of
``value_presence: ABSENT`` is emitted as ``if: {not: {required: [X]}}``, which
only asks whether the key is there. The client's blank forms carry every text
field as ``""`` (see ``makeEmpty``), so the key is always there and the rule
would never apply. The server treats blank as missing; this makes the client
agree, for the rule's condition and for the fields it then requires.

**A CURIE is held to its slot's ontologies.** ``id_prefixes`` on a slot, or on
a class of shared term rows, says which ontologies a term may come from. The
generator leaves it out, so it is added as a ``pattern``. The server checks
the same declaration, and the term itself, in ``api.terms``.

**The do-not-edit notice is injected.** JSON has no comments, so it rides in
the standard ``$comment`` keyword as the first key.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from linkml_runtime import SchemaView

from zapp_atlas.schema.view import schema_view

NOTICE = "GENERATED FILE. DO NOT EDIT. Regenerate with `make schema`."


def hoist_unconditional_then(node: Any) -> Any:
    """Replace every ``{"then": X}`` that has no ``if`` with ``X`` itself.

    Recurses through the whole document, so it applies wherever the generator
    puts a rule -- directly on a class, or inside the ``allOf`` it uses once a
    class has more than one rule.
    """
    if isinstance(node, list):
        return [hoist_unconditional_then(item) for item in node]
    if not isinstance(node, dict):
        return node

    node = {key: hoist_unconditional_then(value) for key, value in node.items()}
    if "then" in node and "if" not in node:
        consequent = node.pop("then")
        if not isinstance(consequent, dict):  # nothing sensible to hoist
            return node
        # Anything alongside the rule (there normally is nothing) is kept.
        overlap = node.keys() & consequent.keys()
        if overlap:
            raise ValueError(f"cannot hoist `then`, would clobber: {sorted(overlap)}")
        node.update(consequent)
    return node


# Text that is really there: a string with something in it besides spaces.
FILLED_IN = {"type": "string", "pattern": "\\S"}


def _is_text(declared: dict[str, Any]) -> bool:
    kinds = declared.get("type", [])
    return "string" in ([kinds] if isinstance(kinds, str) else kinds)


def blank_counts_as_absent(node: Any) -> Any:
    """Make every "when X is absent, require Y" rule treat blank text as absent.

    Only rules of that shape are touched -- an ``if`` that is
    ``{not: {required: [...]}}`` -- and only their text slots. The condition
    becomes "X is not filled in", and the text the rule requires must be
    filled in, not merely present.
    """
    if isinstance(node, list):
        return [blank_counts_as_absent(item) for item in node]
    if not isinstance(node, dict):
        return node

    node = {key: blank_counts_as_absent(value) for key, value in node.items()}
    absent = node.get("if", {}).get("not", {}).get("required")
    required = node.get("then", {}).get("required")
    if not (absent and required):
        return node

    declared = node.get("properties", {})

    def filled_in(names: list[str]) -> dict[str, Any]:
        text = {name: FILLED_IN for name in names if _is_text(declared.get(name, {}))}
        return {"required": names, "properties": text}

    node["if"] = {"not": filled_in(absent)}
    node["then"] = {**node["then"], **filled_in(required)}
    return node


def name_ontologies(schema: dict[str, Any], view: SchemaView) -> dict[str, Any]:
    """Give every slot that holds a term a ``pattern`` of the prefixes its
    ``id_prefixes`` allow. A class's own ``id_prefixes`` are its identifier's."""
    for class_name, definition in schema["$defs"].items():
        if "properties" not in definition:  # an enum
            continue
        identifier = view.get_identifier_slot(class_name)
        for slot_name, declared in definition["properties"].items():
            prefixes = view.induced_slot(slot_name, class_name).id_prefixes
            if not prefixes and identifier is not None and identifier.name == slot_name:
                prefixes = view.get_class(class_name).id_prefixes
            if prefixes:
                declared["pattern"] = f"^({'|'.join(prefixes)}):"
    return schema


def main() -> None:
    schema = json.load(sys.stdin)
    schema = hoist_unconditional_then(schema)
    schema = blank_counts_as_absent(schema)
    schema = name_ontologies(schema, schema_view())
    json.dump({"$comment": NOTICE, **schema}, sys.stdout, indent=2, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
