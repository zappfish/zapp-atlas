"""Loading the study-tree resource a path names, and deciding who may touch it.

A route asks for the row it works on as a parameter::

    def replace(experiment: Annotated[Experiment, writable("Experiment")], ...)

and gets it already loaded. Every row of the tree is authorized against the
study that contains it:

* ``readable`` -- anyone, once the study is published. While it is a draft only
  members of its research group may see it, and everyone else gets the same
  404 as for a row that does not exist.
* ``writable`` -- members of the study's research group. A signed-out caller
  gets a 401, and one from another group a 403.
* ``private`` -- members of the study's research group, published or not.
  Everyone else gets the 404 of a row that does not exist.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Path, params, status
from sqlalchemy.orm import Session

from zapp_atlas.api.authz import SignedIn, is_member, require_membership
from zapp_atlas.api.deps import SessionDep
from zapp_atlas.api.tree import study_of
from zapp_atlas.auth.deps import CurrentIdentity
from zapp_atlas.schema import sqla
from zapp_atlas.schema.models import StudyStatusEnum
from zapp_atlas.schema.sqla import Base

# What a path calls the id of each class it can name: the resources, and the
# observation an image is uploaded beneath.
PATH_PARAMETERS = {
    "Study": "study_id",
    "Experiment": "experiment_id",
    "Observation": "observation_id",
    "Image": "image_id",
}


def readable(class_name: str) -> params.Depends:
    """A dependency giving the row the path names, if the caller may see it."""
    find = _finder(class_name)

    def load(identity: CurrentIdentity, session: SessionDep, row_id: _row_id(class_name)) -> Base:
        row = find(session, row_id)
        study = study_of(session, class_name, row)
        if study.status != StudyStatusEnum.published.value and not is_member(
            session, study.research_group_id, identity
        ):
            raise _not_found(class_name)
        return row

    return Depends(load)


def writable(class_name: str) -> params.Depends:
    """A dependency giving the row the path names, if the caller may change it."""
    find = _finder(class_name)

    def load(identity: SignedIn, session: SessionDep, row_id: _row_id(class_name)) -> Base:
        row = find(session, row_id)
        study = study_of(session, class_name, row)
        if not is_member(session, study.research_group_id, identity):
            if study.status != StudyStatusEnum.published.value:
                raise _not_found(class_name)
            require_membership(session, study.research_group_id, identity)
        return row

    return Depends(load)


def private(class_name: str) -> params.Depends:
    """A dependency giving the row the path names, if the caller is of its study's group."""
    find = _finder(class_name)

    def load(identity: CurrentIdentity, session: SessionDep, row_id: _row_id(class_name)) -> Base:
        row = find(session, row_id)
        study = study_of(session, class_name, row)
        if not is_member(session, study.research_group_id, identity):
            raise _not_found(class_name)
        return row

    return Depends(load)


def _row_id(class_name: str) -> object:
    """The path parameter holding a row's id, whatever its class calls it."""
    return Annotated[int, Path(alias=PATH_PARAMETERS[class_name])]


def _not_found(class_name: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{class_name} not found")


def _finder(class_name: str) -> Callable[[Session, int], Base]:
    model = getattr(sqla, class_name)

    def find(session: Session, row_id: int) -> Base:
        row = session.get(model, row_id)
        if row is None:
            raise _not_found(class_name)
        return row

    return find
