"""Image endpoints.

An image is a file plus a row describing it. The file is uploaded once, beneath
an observation, and never replaced; the description can be.
"""

from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import RedirectResponse
from pydantic import BeforeValidator

from zapp_atlas.api.authz import SignedIn
from zapp_atlas.api.controls import paired_with
from zapp_atlas.api.deps import SessionDep, SettingsDep, StorageDep
from zapp_atlas.api.resources import readable, writable
from zapp_atlas.api.services import study_tree
from zapp_atlas.db.image_storage import StoredObject
from zapp_atlas.schema import models
from zapp_atlas.schema.ids import RowId
from zapp_atlas.schema.sqla import Image, Observation

router = APIRouter(tags=["images"])

Readable = Annotated[Image, readable("Image")]
Writable = Annotated[Image, writable("Image")]
WritableParent = Annotated[Observation, writable("Observation")]


class ImageType(StrEnum):
    PNG = "image/png"
    JPEG = "image/jpeg"
    TIFF = "image/tiff"


# What a file of each type begins with. TIFF has a form for each byte order,
# and BigTIFF another pair.
_SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": ImageType.PNG,
    b"\xff\xd8\xff": ImageType.JPEG,
    b"II*\x00": ImageType.TIFF,
    b"MM\x00*": ImageType.TIFF,
    b"II+\x00": ImageType.TIFF,
    b"MM\x00+": ImageType.TIFF,
}


def image_type(data: bytes) -> ImageType | None:
    """The kind of image a file is, going by how it begins."""
    return next((kind for start, kind in _SIGNATURES.items() if data.startswith(start)), None)


def _id_from_text(value: object) -> object:
    """A form field is text, so an id in one is written in decimal digits."""
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return value


class ImageUpload(models.ImageInput):
    """An image's description, sent as form fields alongside its file.

    ``control_images`` is sent as a field for each image named.
    """

    file: UploadFile
    control_images: list[Annotated[RowId, BeforeValidator(_id_from_text)]] | None = None


@router.post(
    "/observations/{observation_id}/images",
    response_model=models.Image,
    status_code=status.HTTP_201_CREATED,
)
def upload_image(
    parent: WritableParent,
    upload: Annotated[ImageUpload, File()],
    identity: SignedIn,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
) -> models.Image:
    data = upload.file.file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The file is larger than {settings.max_upload_bytes} bytes",
        )
    # The request's own Content-Type is whatever the sender says it is.
    kind = image_type(data)
    if kind is None:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "The file is not a PNG, JPEG or TIFF image"
        )

    body = models.ImageInput.model_validate(upload.model_dump(exclude={"file"}))
    return study_tree.upload(
        session, body, StoredObject(data, kind), storage, parent=parent, by=identity
    )


@router.get("/images/{image_id}")
def fetch_image(image: Readable, storage: StorageDep) -> Response:
    key = study_tree.image_key(image.id)
    url = storage.url_for(key)
    if url:
        return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)

    stored = storage.get(key)
    if stored is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image file missing")
    return Response(content=stored.data, media_type=stored.content_type)


@router.put("/images/{image_id}", response_model=models.Image)
def replace_image(
    image: Writable, body: models.ImageInput, identity: SignedIn, session: SessionDep
) -> models.Image:
    return study_tree.replace(session, "Image", image, body, by=identity, returning=models.Image)


@router.delete(
    "/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_409_CONFLICT: {
            "description": "Other images are paired with this one (`image_referenced`)."
        }
    },
)
def delete_image(
    image: Writable,
    identity: SignedIn,
    session: SessionDep,
    storage: StorageDep,
    remove_references: Annotated[
        bool, Query(description="Unpair the images shown beside this one, and delete it.")
    ] = False,
) -> None:
    """Delete an image and its file.

    An image others are shown beside is deleted only when the request says to
    unpair them: whichever are paired with it by then, not those an earlier
    refusal listed.
    """
    beside = paired_with(session, image)
    if beside and not remove_references:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "image_referenced", "referenced_by": [other.id for other in beside]},
        )
    for other in beside:
        other.control_images.remove(image)
    study_tree.delete(session, "Image", image, storage, by=identity)
