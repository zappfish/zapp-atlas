"""The client's JSON Schema has to actually enforce the schema's class rules.

LinkML emits a rule that has no ``preconditions`` as a bare ``then`` with no
``if`` beside it. JSON Schema only applies ``then`` as the consequent of an
``if``, so such a rule validates nothing -- it is silently inert, and the
client's Ajv runs with ``strict: false``, which suppresses even the warning.
``json_schema_post`` hoists those, and these tests hold that in place.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft201909Validator

from zapp_atlas.schema.json_schema_post import blank_counts_as_absent, hoist_unconditional_then

CLIENT_SCHEMA = Path(__file__).resolve().parents[2] / "client" / "src" / "schema" / "schema.json"


def _bare_thens(node: object, path: str = "$") -> list[str]:
    """Every location holding a ``then`` with no ``if`` to trigger it."""
    found = []
    if isinstance(node, dict):
        if "then" in node and "if" not in node:
            found.append(path)
        found += [p for k, v in node.items() for p in _bare_thens(v, f"{path}.{k}")]
    elif isinstance(node, list):
        found += [p for i, v in enumerate(node) for p in _bare_thens(v, f"{path}[{i}]")]
    return found


def test_hoists_a_rule_that_has_no_precondition() -> None:
    consequent = {"anyOf": [{"required": ["a"]}, {"required": ["b"]}]}

    assert hoist_unconditional_then({"then": consequent}) == consequent


def test_leaves_a_real_conditional_alone() -> None:
    conditional = {"if": {"required": ["x"]}, "then": {"required": ["y"]}}

    assert hoist_unconditional_then(dict(conditional)) == conditional


def test_reaches_rules_nested_in_all_of() -> None:
    # A class with more than one rule gets them wrapped in `allOf`.
    hoisted = hoist_unconditional_then({"allOf": [{"then": {"required": ["a"]}}]})

    assert hoisted == {"allOf": [{"required": ["a"]}]}


def test_refuses_to_hoist_over_an_existing_key() -> None:
    with pytest.raises(ValueError, match="required"):
        hoist_unconditional_then({"required": ["a"], "then": {"required": ["b"]}})


def test_the_generated_client_schema_has_no_inert_rules() -> None:
    schema = json.loads(CLIENT_SCHEMA.read_text())

    assert _bare_thens(schema) == []


def test_the_stressor_identity_rule_survives_as_a_real_constraint() -> None:
    """The rule this PR added must reach the client as something Ajv applies."""
    stressor = json.loads(CLIENT_SCHEMA.read_text())["$defs"]["StressorChemical"]

    alternatives = [
        set(branch.get("required", ()))
        for clause in stressor["allOf"]
        for branch in clause.get("anyOf", ())
    ]

    assert {"chemical_id"} in alternatives
    assert {"unrecognized_chemical_name"} in alternatives


def test_the_unpublished_study_rule_reaches_the_client_as_a_conditional() -> None:
    """A rule *with* a precondition must come through as a real if/then.

    ``value_presence: ABSENT`` on ``publication`` is what makes a nickname
    required for an unpublished study (#157). The post-processor must keep it
    a conditional rather than hoisting the ``then`` unconditionally, which
    would demand a nickname of every study.
    """
    study = json.loads(CLIENT_SCHEMA.read_text())["$defs"]["Study"]

    assert study["if"]["not"]["required"] == ["publication"]
    assert study["then"]["required"] == ["nickname"]
    # And the unconditional `required` list still does not ask for a nickname.
    assert "nickname" not in study["required"]


def test_only_absence_rules_are_rewritten() -> None:
    other = {"if": {"required": ["x"]}, "then": {"required": ["y"]}}

    assert blank_counts_as_absent(dict(other)) == other


def test_an_absence_rule_leaves_slots_that_are_not_text_alone() -> None:
    rule = {
        "properties": {"count": {"type": "integer"}, "name": {"type": ["string", "null"]}},
        "if": {"not": {"required": ["count"]}},
        "then": {"required": ["name"]},
    }

    rewritten = blank_counts_as_absent(rule)

    assert rewritten["if"] == {"not": {"required": ["count"], "properties": {}}}
    assert set(rewritten["then"]["properties"]) == {"name"}


# What the unpublished-study rule makes of a study, as the client's Ajv would
# see it. The first is a form nothing is typed in: every text field present as "".
STUDIES = [
    ({"publication": "", "nickname": ""}, False),
    ({"publication": "", "nickname": "   "}, False),
    ({"publication": None, "nickname": None}, False),
    ({}, False),
    ({"publication": "  ", "nickname": "BPA pilot"}, True),
    ({"nickname": "BPA pilot"}, True),
    ({"publication": "PMID:123456", "nickname": ""}, True),
    ({"publication": "PMID:123456"}, True),
]


@pytest.mark.parametrize(("study", "valid"), STUDIES)
def test_a_blank_publication_counts_as_unpublished_on_the_client(study, valid) -> None:
    definition = json.loads(CLIENT_SCHEMA.read_text())["$defs"]["Study"]
    rule = {key: definition[key] for key in ("if", "then")}

    assert Draft201909Validator(rule).is_valid(study) is valid


# Slots that hold a term, by class, and the prefix the schema gives each. The
# last two are classes of shared term rows, whose prefix is their identifier's.
TERM_SLOTS = [
    ("ExposureEvent", "exposure_start_stage", "ZFS"),
    ("ExposureEvent", "exposure_end_stage", "ZFS"),
    ("Phenotype", "stage", "ZFS"),
    ("StressorChemical", "chemical_id", "CHEBI"),
    ("VehicleOfTransmission", "chemical_id", "CHEBI"),
    ("ChemicalCabinetEntry", "chemical_id", "CHEBI"),
    ("PhenotypeTerm", "term_uri", "ZP"),
    ("ExposureType", "term_uri", "ECTO"),
]


@pytest.mark.parametrize(("class_name", "slot", "prefix"), TERM_SLOTS)
def test_a_term_slot_takes_only_its_ontologys_terms_on_the_client(class_name, slot, prefix) -> None:
    declared = json.loads(CLIENT_SCHEMA.read_text())["$defs"][class_name]["properties"][slot]
    holds = Draft201909Validator(declared).is_valid

    assert holds(f"{prefix}:0000001")
    assert not holds("NCIT:C12345")
    assert not holds("72")
