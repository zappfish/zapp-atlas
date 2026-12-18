"""Experiment endpoints.

Created beneath a study with everything it owns: its treatment groups, and
their exposure events and observations. Read and deleted by its own id.
"""

from typing import Annotated

from fastapi import APIRouter, status

from zapp_atlas.api.authz import SignedIn
from zapp_atlas.api.deps import SessionDep, StorageDep
from zapp_atlas.api.models import ExperimentOut
from zapp_atlas.api.resources import readable, writable
from zapp_atlas.api.services import study_tree
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import Experiment, Study

router = APIRouter(tags=["experiments"])

Readable = Annotated[Experiment, readable("Experiment")]
Writable = Annotated[Experiment, writable("Experiment")]
WritableParent = Annotated[Study, writable("Study")]


@router.post(
    "/studies/{study_id}/experiments",
    response_model=ExperimentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment(
    parent: WritableParent, body: models.ExperimentInput, identity: SignedIn, session: SessionDep
) -> ExperimentOut:
    return study_tree.create(
        session, "Experiment", body, parent=parent, by=identity, returning=ExperimentOut
    )


@router.get("/experiments/{experiment_id}", response_model=ExperimentOut)
def read_experiment(experiment: Readable) -> Experiment:
    return experiment


@router.delete("/experiments/{experiment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experiment(
    experiment: Writable, identity: SignedIn, session: SessionDep, storage: StorageDep
) -> None:
    study_tree.delete(session, "Experiment", experiment, storage, by=identity)
