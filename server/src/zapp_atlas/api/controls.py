"""Linking an observation to the treatment groups it is compared against.

An observation names its controls by the ids of treatment groups in the same
experiment. A group that is not saved yet has no id to be named by, so its
entry in the body gives itself a key below zero, and ``controls`` names that.
The key lasts for the one request: the rows are linked and the database
numbers them.

An image names the images it is shown beside by their ids, in
``control_images``: images of a control group of the same experiment and, once
its observation names controls, of one of those. The pairings are not part of
an experiment's body, so saving an experiment leaves them as they are, and is
refused if it would leave one that could not have been made.

Unlike the rest of ``api`` this names slots, since which group may be a
control of which observation is about these in particular.
"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import (
    Experiment,
    Image,
    ImageControlImages,
    Observation,
    TreatmentGroup,
)


def link_controls(session: Session, experiment: Experiment, body: models.ExperimentInput) -> None:
    """Give each observation of a stored experiment the controls its entry names.

    ``experiment`` holds a row for each entry of ``body``, in the same order.
    """
    declared = _declared(body)
    # Nothing is flushed while the links an observation has are read. A flush
    # would delete a group the body leaves out, the links to it would then
    # not be found, and they would be left in the database.
    with session.no_autoflush:
        for at_group, (group, entry) in enumerate(
            zip(experiment.treatment_groups, body.treatment_groups, strict=True)
        ):
            for at_observation, (observation, observed) in enumerate(
                zip(group.observations, entry.observations, strict=True)
            ):
                named = observed.controls or []
                loc = ("treatment_groups", at_group, "observations", at_observation, "controls")
                _check(body, declared, at_group, named, loc)
                observation.controls = [experiment.treatment_groups[declared[key]] for key in named]
        _keep_pairings(experiment)


def may_pair(observation: Observation, group: TreatmentGroup | None) -> bool:
    """Whether an image of ``observation`` may be shown beside one of ``group``.

    The other image is a control's. Once the observation says which controls
    it is compared against, it is one of theirs.
    """
    if group is None or group.control_type is None:
        return False
    return not observation.controls or group in observation.controls


def _keep_pairings(experiment: Experiment) -> None:
    """Refuse to leave an image paired with one it may not be shown beside."""
    observed = [
        (group, observation)
        for group in experiment.treatment_groups
        for observation in group.observations
    ]
    group_of = {image.id: group for group, observation in observed for image in observation.images}
    broken = sorted(
        (image.id, control.id)
        for _, observation in observed
        for image in observation.images
        for control in image.control_images
        if not may_pair(observation, group_of.get(control.id))
    )
    if broken:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "control_pairing_invalid",
                "pairings": [
                    {"image_id": image, "control_image_id": control} for image, control in broken
                ],
            },
        )


def _declared(body: models.ExperimentInput) -> dict[int, int]:
    """Where in the body the group of each id or key is."""
    declared: dict[int, int] = {}
    for index, group in enumerate(body.treatment_groups):
        if group.id is None:
            continue
        if group.id in declared:
            raise SchemaRuleViolation(
                f"Two treatment groups are given the id {group.id}.",
                ("treatment_groups", index, "id"),
            )
        declared[group.id] = index
    return declared


def _check(
    body: models.ExperimentInput,
    declared: dict[int, int],
    own_group: int,
    named: list[int],
    loc: tuple[str | int, ...],
) -> None:
    for index, key in enumerate(named):
        if key in named[:index]:
            problem = f"Treatment group {key} is named twice."
        elif key not in declared:
            problem = f"No treatment group of this experiment is sent with the id {key}."
        elif declared[key] == own_group:
            problem = "An observation is not compared against its own treatment group."
        elif body.treatment_groups[declared[key]].control_type is None:
            problem = f"Treatment group {key} is not a control: it has no control_type."
        else:
            continue
        raise SchemaRuleViolation(problem, (*loc, index))


def link_control_images(session: Session, image: Image, body: models.ImageInput) -> None:
    """Pair a stored image with the control images its body names, and no others.

    ``image`` is in its observation by now.
    """
    named = body.control_images or []
    if not named:
        image.control_images = []
        return
    observation = session.get_one(Observation, image.Observation_id)
    experiment_id = session.get_one(TreatmentGroup, observation.TreatmentGroup_id).Experiment_id
    paired = []
    for index, key in enumerate(named):
        target = session.get(Image, key)
        group = target and _group_of(session, target)
        if key in named[:index]:
            problem = f"Image {key} is named twice."
        elif key == image.id:
            problem = "An image is not shown beside itself."
        elif group is None or group.Experiment_id != experiment_id:
            problem = f"No image of this experiment has the id {key}."
        elif group.id == observation.TreatmentGroup_id:
            problem = "An image is not shown beside one of its own treatment group."
        elif group.control_type is None:
            problem = f"Image {key} is not a control's: its treatment group has no control_type."
        elif not may_pair(observation, group):
            problem = f"Image {key} is of a control its observation is not compared against."
        else:
            paired.append(target)
            continue
        raise SchemaRuleViolation(problem, ("control_images", index))
    image.control_images = paired


def paired_with(session: Session, image: Image) -> list[Image]:
    """The images that name ``image`` as one they are shown beside."""
    return list(
        session.scalars(
            select(Image)
            .join(ImageControlImages, ImageControlImages.Image_id == Image.id)
            .where(ImageControlImages.control_images_id == image.id)
            .order_by(Image.id)
        )
    )


def _group_of(session: Session, image: Image) -> TreatmentGroup:
    observation = session.get_one(Observation, image.Observation_id)
    return session.get_one(TreatmentGroup, observation.TreatmentGroup_id)
