"""Linking an observation to the treatment groups it is compared against.

An observation names its controls by the ids of treatment groups in the same
experiment. A group that is not saved yet has no id to be named by, so its
entry in the body gives itself a key below zero, and ``controls`` names that.
The key lasts for the one request: the rows are linked and the database
numbers them.

Unlike the rest of ``api`` this names slots, since which group may be a
control of which observation is about these in particular.
"""

from sqlalchemy.orm import Session

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import Experiment, Image


def link_controls(_session: Session, experiment: Experiment, body: models.ExperimentInput) -> None:
    """Give each observation of a stored experiment the controls its entry names.

    ``experiment`` holds a row for each entry of ``body``, in the same order.
    """
    declared = _declared(body)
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


def no_control_images_yet(_session: Session, _image: Image, body: models.ImageInput) -> None:
    if body.control_images:
        raise SchemaRuleViolation("Image: control_images cannot be set yet", ("control_images",))
