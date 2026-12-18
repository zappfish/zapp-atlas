"""Experiment endpoints.

Created beneath a study with everything it owns: its treatment groups, and
their exposure events and observations. Read, replaced and deleted by its own
id.

An experiment counts its saves as ``edit_version``. Replacing or deleting it
takes the count the caller last read, in the ``If-Experiment-Version`` header,
so one editor cannot overwrite what another saved in between.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import PositiveInt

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

VERSION_HEADER = "If-Experiment-Version"
VERSION_REQUIRED = {"code": "edit_version_required"}
VERSION_STALE = {"code": "edit_version_stale"}

SeenVersion = Annotated[
    PositiveInt,
    Header(
        alias=VERSION_HEADER,
        description="The `edit_version` the experiment was last read with.",
    ),
]


def _as_seen(experiment: Writable, seen: SeenVersion) -> Experiment:
    """An experiment that has not been saved since the caller read it.

    The request holds the write lock by now, so it cannot be saved again
    before this one is done.
    """
    if seen != experiment.edit_version:
        raise HTTPException(status.HTTP_412_PRECONDITION_FAILED, VERSION_STALE)
    return experiment


AsSeen = Annotated[Experiment, Depends(_as_seen)]

PRECONDITIONS = {
    status.HTTP_412_PRECONDITION_FAILED: {
        "description": "The experiment has been saved since that version was read."
    },
    status.HTTP_428_PRECONDITION_REQUIRED: {
        "description": f"The request has no `{VERSION_HEADER}` header."
    },
}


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


@router.put(
    "/experiments/{experiment_id}",
    response_model=ExperimentOut,
    responses={
        **PRECONDITIONS,
        status.HTTP_409_CONFLICT: {
            "description": (
                "The save would delete an image (`images_would_be_deleted`) or leave one"
                " paired with an image it may not be compared against"
                " (`control_pairing_invalid`)."
            )
        },
    },
)
def replace_experiment(
    experiment: AsSeen, body: models.ExperimentInput, identity: SignedIn, session: SessionDep
) -> ExperimentOut:
    # Counted whether or not the body changes anything.
    experiment.edit_version += 1
    return study_tree.replace(
        session, "Experiment", experiment, body, by=identity, returning=ExperimentOut
    )


@router.delete(
    "/experiments/{experiment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=PRECONDITIONS,
)
def delete_experiment(
    experiment: AsSeen, identity: SignedIn, session: SessionDep, storage: StorageDep
) -> None:
    study_tree.delete(session, "Experiment", experiment, storage, by=identity)
