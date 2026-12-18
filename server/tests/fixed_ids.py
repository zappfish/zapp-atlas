"""Experiments stored under ids a test chooses.

The API numbers what it stores, so a test that names a row has to read its
id back first. A fixture says them instead: it is an experiment's body, in
YAML, with an ``id`` on the experiment and on every treatment group, exposure
event and observation. ``controls`` names groups by those ids.

The fixture is built as a request's body is, so it is held to the same rules.
Only the numbering differs, and it is done here: the builder never sees an id.
"""

import copy
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path

import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from support import CURATOR

from zapp_atlas.api.authz import orcid_curie
from zapp_atlas.api.models import ExperimentOut
from zapp_atlas.api.services import study_tree
from zapp_atlas.api.tree import build
from zapp_atlas.schema import models, sqla

EXPERIMENTS = Path(__file__).parent / "experiments"


class FixtureIds(ValueError):
    """A fixture's ids are not ones its rows can be stored under."""


def _numbered[Entry](
    experiment: Entry, held: Callable[[Entry, str], list[Entry]]
) -> Iterator[tuple[str, Entry]]:
    """Each thing in an experiment that has an id, with its class, in one
    order whether the experiment is a document or a row."""
    yield "Experiment", experiment
    for group in held(experiment, "treatment_groups"):
        yield "TreatmentGroup", group
        for exposure in held(group, "exposures"):
            yield "ExposureEvent", exposure
        for observation in held(group, "observations"):
            yield "Observation", observation


def _held(entry: dict, slot: str) -> list[dict]:
    """A list a fixture leaves out is the validator's to refuse."""
    return entry.get(slot, [])


def _ids(document: dict) -> list[tuple[str, int]]:
    """The id each entry of a fixture gives, with its class."""
    ids = [(kind, entry.get("id")) for kind, entry in _numbered(document, _held)]
    for kind, given in ids:
        if type(given) is not int or given < 1:
            raise FixtureIds(f"Every {kind} in a fixture needs an id above zero, not {given!r}")
    for (kind, given), count in Counter(ids).items():
        if count > 1:
            raise FixtureIds(f"{kind} {given} is in the fixture {count} times")
    return ids


def _body(document: dict) -> models.ExperimentInput:
    """The fixture as a request would send it: no ids, and each group named
    by a key of the request's own."""
    sent = copy.deepcopy(document)
    keys = {group["id"]: -place for place, group in enumerate(sent["treatment_groups"], start=1)}
    for kind, entry in _numbered(sent, _held):
        if kind == "TreatmentGroup":
            entry["id"] = keys[entry["id"]]
        else:
            del entry["id"]
        for control in entry.get("controls", []):
            if type(control) is not int or control < 1:
                raise FixtureIds(f"A control is named by a group's id, not {control!r}")
        if "controls" in entry:
            # The id of no group of the fixture is left for the builder to refuse.
            entry["controls"] = [keys.get(control, control) for control in entry["controls"]]
    return models.ExperimentInput.model_validate(sent)


def _refuse_taken(session: Session, ids: list[tuple[str, int]]) -> None:
    for kind, given in ids:
        if session.get(getattr(sqla, kind), given) is not None:
            raise FixtureIds(f"{kind} {given} is already stored")


def load_experiment(client: TestClient, study_id: int, source: str) -> None:
    """Store a fixture in a study of the app a client is on, as the curator.

    All of it or none: a fixture that cannot be stored leaves nothing behind.
    """
    document = yaml.safe_load(source)
    ids = _ids(document)
    body = _body(document)
    with client.app_state["write_session_factory"]() as session:
        _refuse_taken(session, ids)
        experiment = build(session, "Experiment", body)
        for (_, given), (_, row) in zip(ids, _numbered(experiment, getattr), strict=True):
            row.id = given
        study_tree.store(
            session,
            "Experiment",
            experiment,
            parent=session.scalars(select(sqla.Study).where(sqla.Study.id == study_id)).one(),
            saved_by=orcid_curie(CURATOR),
            returning=ExperimentOut,
        )
