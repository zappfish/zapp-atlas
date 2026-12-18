"""Example request bodies, and whether the server accepts each one.

The client checks a body against the LinkML JSON Schema before sending it. The
server checks it against the generated Pydantic models and the schema's
class-level rules. Those are two generators' renderings of one schema, so only
a test can say the client will not turn away a body the server would take.

The test is split so that each side needs only its own tools. This module
writes the examples, and the server's answer to each, to a file in the client:

    python tests/request_examples.py ../client/tests/fixtures/request-examples.json

``test_request_examples.py`` fails when that file is stale. The client's own
test, ``client/tests/request-examples.test.ts``, requires its validators to
pass every example the server accepts.
"""

import copy
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from support import LABELS_FIXTURES, ZFIN_FIXTURE, body, built

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.api.layout import RESOURCES, SlotKind, layout
from zapp_atlas.api.tree import build
from zapp_atlas.db import init_db
from zapp_atlas.labels import Labels
from zapp_atlas.schema import models
from zapp_atlas.zfin import Zfin

CLIENT_COPY = (
    Path(__file__).resolve().parents[2] / "client" / "tests" / "fixtures" / "request-examples.json"
)


def _bodies() -> dict[str, tuple[str, dict]]:
    """Bodies to try, by name: each resource's fullest and barest, then variations."""
    cases: dict[str, tuple[str, dict]] = {}
    for resource in RESOURCES:
        full = body(resource, 1)
        cases[f"{resource}: every slot"] = (resource, full)
        cases[f"{resource}: required slots only"] = (resource, body(resource, 1, full=False))
        cases[f"{resource}: an unknown field"] = (resource, full | {"colour": 1})
        cases[f"{resource}: an id"] = (resource, full | {"id": 1})
        for slot in layout().slots(resource):
            if slot.kind is SlotKind.RESOURCE:
                cases[f"{resource}: the resource beneath it"] = (resource, full | {slot.name: []})

    def varied(name: str, resource: str, change: Callable[[dict], object]) -> None:
        made = copy.deepcopy(body(resource, 1))
        change(made)
        cases[name] = (resource, made)

    def group(made: dict) -> dict:
        return made["treatment_groups"][0]

    def exposure(made: dict) -> dict:
        return group(made)["exposures"][0]

    def stressor(made: dict) -> dict:
        return exposure(made)["stressors"][0]

    def observation(made: dict) -> dict:
        return group(made)["observations"][0]

    def phenotype(made: dict) -> dict:
        return observation(made)["phenotypes"][0]

    # Class-level rules.
    varied(
        "an unpublished study with no nickname",
        "Study",
        lambda b: [b.pop("publication"), b.pop("nickname")],
    )
    varied(
        "an unpublished study with a blank nickname",
        "Study",
        lambda b: b.update(publication=None, nickname="  "),
    )
    varied("a published study with no nickname", "Study", lambda b: b.pop("nickname"))
    varied(
        "a stressor with no identity",
        "Experiment",
        lambda b: [stressor(b).pop("chemical_id"), stressor(b).pop("unrecognized_chemical_name")],
    )
    varied("a stressor known only by name", "Experiment", lambda b: stressor(b).pop("chemical_id"))
    varied(
        "an unnamed other manufacturer",
        "Experiment",
        lambda b: [
            stressor(b).update(manufacturer="other_not_listed"),
            stressor(b).pop("unrecognized_manufacturer_name"),
        ],
    )
    varied(
        "an unnamed other vehicle",
        "Experiment",
        lambda b: [
            exposure(b)["vehicles"][0].update(vehicle_type="other_not_listed"),
            exposure(b)["vehicles"][0].pop("unrecognized_chemical_name"),
        ],
    )
    # Patterns, enums, types and ranges.
    varied("a nickname that is too long", "Study", lambda b: b.update(nickname="x" * 201))
    varied("a status that does not exist", "Study", lambda b: b.update(status="finished"))
    varied("a publication that is neither kind", "Study", lambda b: b.update(publication="soon"))
    varied(
        "a route that does not exist", "Experiment", lambda b: exposure(b).update(route="osmosis")
    )
    varied(
        "a concentration below zero",
        "Experiment",
        lambda b: stressor(b)["concentration"].update(numeric_value=-1),
    )
    varied(
        "a severity that does not exist",
        "Experiment",
        lambda b: phenotype(b).update(severity="awful"),
    )
    varied(
        "a prevalence over a hundred",
        "Experiment",
        lambda b: phenotype(b).update(prevalence=120),
    )
    varied(
        "an age in a unit that does not exist",
        "Experiment",
        lambda b: observation(b)["time"].update(unit="hpf"),
    )
    varied(
        "text where a flag belongs",
        "Experiment",
        lambda b: group(b).update(standard_rearing_condition="maybe"),
    )
    # What only the server may set, and what is saved through other routes.
    varied(
        "a study that names its annotators",
        "Study",
        lambda b: b.update(annotators=["ORCID:0000-0002-1825-0097"]),
    )
    varied("an id on an owned part", "Experiment", lambda b: stressor(b).update(id=7))
    varied(
        "an observation that carries its images",
        "Experiment",
        lambda b: observation(b).update(images=[]),
    )
    # The rows that keep their ids: their lists are always given, and an
    # entry may say which row it is.
    varied("no list of groups", "Experiment", lambda b: b.pop("treatment_groups"))
    varied("an empty list of groups", "Experiment", lambda b: b.update(treatment_groups=[]))
    varied("no list of exposures", "Experiment", lambda b: group(b).pop("exposures"))
    varied(
        "a null list of observations", "Experiment", lambda b: group(b).update(observations=None)
    )
    varied("a new group given a key", "Experiment", lambda b: group(b).update(id=-1))
    varied("a new exposure given a key", "Experiment", lambda b: exposure(b).update(id=-1))
    varied("a group named by text", "Experiment", lambda b: group(b).update(id="1"))
    varied(
        "an observation with no controls",
        "Experiment",
        lambda b: observation(b).update(controls=[]),
    )
    varied("a control named by text", "Experiment", lambda b: observation(b).update(controls=["1"]))
    varied("a control image that is no id", "Image", lambda b: b.update(control_images=[0]))
    # Optional slots sent as null, as a form that clears a field may send them.
    varied("a null optional enum", "Experiment", lambda b: stressor(b).update(manufacturer=None))
    varied("a null optional object", "Experiment", lambda b: exposure(b).update(regimen=None))
    varied("a null optional list", "Experiment", lambda b: exposure(b).update(vehicles=None))
    varied(
        "a null optional text",
        "Experiment",
        lambda b: group(b).update(rearing_condition_comment=None),
    )
    return cases


def _accepted(session: Session, resource: str, made: dict) -> bool:
    try:
        build(session, resource, getattr(models, f"{resource}Input").model_validate(made))
    except (ValidationError, SchemaRuleViolation):
        return False
    finally:
        session.rollback()
    return True


def request_examples() -> list[dict[str, object]]:
    """Every body tried, with the resource it is for and whether the server accepts it."""
    engine = create_engine("sqlite:///:memory:", poolclass=StaticPool)
    init_db(engine)
    with tempfile.TemporaryDirectory() as bundle, Session(engine) as session:
        # As the app's sessions carry them: the ZFIN records and the term
        # labels the tests name.
        zfin = built(
            "zfin_db.py", Path(bundle) / "zfin.db", str(ZFIN_FIXTURE), "--zfin-date", "fixture"
        )
        session.info["zfin"] = Zfin(zfin)
        labels = built("labels_db.py", Path(bundle) / "labels.db", *map(str, LABELS_FIXTURES))
        session.info["labels"] = Labels(labels)
        return [
            {
                "name": name,
                "resource": resource,
                "body": made,
                "accepted": _accepted(session, resource, made),
            }
            for name, (resource, made) in _bodies().items()
        ]


def request_examples_document() -> str:
    return json.dumps(request_examples(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(request_examples_document())
