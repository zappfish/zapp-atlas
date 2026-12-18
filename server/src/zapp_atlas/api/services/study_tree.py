"""Creating, replacing and deleting a resource of the study tree.

Every change is recorded: after it, the whole study is snapshotted as a new
revision, so a study's history can be read back however many separate saves
went into it. Whoever made the change becomes one of the study's annotators.

A save is one transaction. What it answers with is read from the rows before
the commit, along with the revision: read after it, a row could show what a
later save made of it.
"""

from contextlib import AbstractContextManager

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete as delete_rows
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from zapp_atlas.api.authz import orcid_curie
from zapp_atlas.api.layout import layout
from zapp_atlas.api.persistence import conflicts_as_409
from zapp_atlas.api.tree import assign, build, images_within, omitted, study_of
from zapp_atlas.auth.models import OrcidIdentity
from zapp_atlas.db.image_storage import Storage, StoredObject
from zapp_atlas.db.revisions import StudyRevision
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import Base, Image, Observation, Study

NICKNAME_TAKEN = "That nickname is already used by another study in this research group"


def image_key(image_id: int) -> str:
    """Where an image's file is kept."""
    return f"images/{image_id}"


def create[Saved: BaseModel](
    session: Session,
    class_name: str,
    body: BaseModel,
    *,
    parent: Base | None,
    by: OrcidIdentity,
    returning: type[Saved],
) -> Saved:
    """Store a new row of a resource, inside ``parent`` unless it is a study."""
    with _conflicts(session):
        row = build(session, class_name, body)
    return store(
        session,
        class_name,
        row,
        parent=parent,
        saved_by=orcid_curie(by.orcid_id),
        returning=returning,
    )


def store[Saved: BaseModel](
    session: Session,
    class_name: str,
    row: Base,
    *,
    parent: Base | None,
    saved_by: str,
    returning: type[Saved],
) -> Saved:
    """Store a row that ``build`` made, inside ``parent`` unless it is a study.

    Where whatever makes a new resource meets: a request, the development
    seed, and a test's fixture.
    """
    with _conflicts(session):
        if parent is None:
            session.add(row)
        else:
            getattr(parent, layout().container(class_name).slot).append(row)
        session.flush()
    return _save(session, class_name, row, saved_by, returning)


def upload(
    session: Session,
    body: models.ImageInput,
    file: StoredObject,
    storage: Storage,
    *,
    parent: Observation,
    by: OrcidIdentity,
) -> models.Image:
    """Store an image's row and its file, or neither.

    The file is written under the row's id before the commit, so a write the
    storage refuses leaves no row. A commit that fails after it leaves a file
    no row names, which the next upload to take that id writes over.
    """
    image = Image()
    with _conflicts(session):
        parent.images.append(image)
        # The row is in its place before it is filled in: what it may be
        # paired with depends on where it is.
        session.flush()
        assign(session, "Image", image, body)
        session.flush()
    storage.put(image_key(image.id), file.data, file.content_type)
    return _save(session, "Image", image, orcid_curie(by.orcid_id), models.Image)


def replace[Saved: BaseModel](
    session: Session,
    class_name: str,
    row: Base,
    body: BaseModel,
    *,
    by: OrcidIdentity,
    returning: type[Saved],
) -> Saved:
    """Make a stored row say what ``body`` says, leaving the resources beneath it alone."""
    _keep_images(class_name, row, body)
    with _conflicts(session):
        assign(session, class_name, row, body)
        session.flush()
    return _save(session, class_name, row, orcid_curie(by.orcid_id), returning)


def delete(
    session: Session, class_name: str, row: Base, storage: Storage, *, by: OrcidIdentity
) -> None:
    """Delete a row, everything beneath it, and the files of any images there."""
    keys = [image_key(image.id) for image in images_within(class_name, row)]
    study = study_of(session, class_name, row)
    session.delete(row)
    if row is study:
        session.execute(delete_rows(StudyRevision).where(StudyRevision.study_id == study.id))
    else:
        session.flush()
        # The rows just deleted are still in their parents' loaded collections.
        session.expire_all()
        _record(session, study, orcid_curie(by.orcid_id))
    session.commit()
    for key in keys:
        storage.delete(key)


def _keep_images(class_name: str, row: Base, body: BaseModel) -> None:
    """Refuse a body that leaves out a row with images beneath it.

    A row a body leaves out is deleted, and its images would go with it,
    files and all. A body is made from what its sender last read, which may
    be older than an upload, so images are only ever deleted by name or with
    the whole resource.
    """
    holder = layout().container("Image").class_name
    holding = {
        getattr(image, f"{holder}_id")
        for name, left_out in omitted(class_name, row, body)
        for image in images_within(name, left_out)
    }
    if holding:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "images_would_be_deleted", "observation_ids": sorted(holding)},
        )


def _save[Saved: BaseModel](
    session: Session, class_name: str, row: Base, saved_by: str, returning: type[Saved]
) -> Saved:
    """Record a flushed change and commit it, answering with the row as it was stored."""
    _record(session, study_of(session, class_name, row), saved_by)
    saved = returning.model_validate(row, from_attributes=True)
    session.commit()
    return saved


def _conflicts(session: Session) -> AbstractContextManager[None]:
    """Answer 409 for a unique key broken while a row is being stored.

    Wraps the assignment as well as the flush: SQLAlchemy may flush on its own
    partway through, when a relationship is loaded in order to be replaced.
    """
    return conflicts_as_409(
        session,
        "That conflicts with something that is already saved",
        named={"nickname": NICKNAME_TAKEN},
    )


def _record(session: Session, study: Study, saved_by: str) -> None:
    """Name who changed a study, and snapshot it as its next revision."""
    if saved_by not in study.annotators:
        study.annotators.append(saved_by)
    latest = session.scalar(
        select(func.max(StudyRevision.version)).where(StudyRevision.study_id == study.id)
    )
    session.add(
        StudyRevision(
            study_id=study.id,
            version=(latest or 0) + 1,
            document=_document(study),
            saved_by=saved_by,
        )
    )


def _document(study: Study) -> dict[str, object]:
    """A study and everything beneath it, as the API returns it."""
    return models.Study.model_validate(study, from_attributes=True).model_dump(mode="json")
