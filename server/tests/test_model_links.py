"""Links between rows of the study tree: an observation's control groups, and
an image's control images.

A link names a row that exists in its own right. Deleting the row that holds
the link removes the link and leaves the row it named.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from zapp_atlas.schema import models
from zapp_atlas.schema.sqla import (
    Experiment,
    Image,
    ImageControlImages,
    Observation,
    ObservationControls,
    Study,
    TreatmentGroup,
)


def _count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_pairing_an_image_with_a_control_image_goes_one_way(session: Session) -> None:
    control, treated = Image(), Image()
    treated.control_images.append(control)
    session.add_all([control, treated])
    session.commit()
    session.expire_all()

    assert treated.control_images == [control]
    assert control.control_images == []


def test_a_rows_links_are_also_given_as_ids_lowest_first(session: Session) -> None:
    first, second, third = TreatmentGroup(), TreatmentGroup(), TreatmentGroup()
    session.add_all([first, second, third])
    session.flush()
    observation = Observation(controls=[third, first])
    paired = Image(control_images=[Image(), Image()])
    third.observations.append(observation)
    session.add(paired)
    session.flush()

    assert observation.controls_id == [first.id, third.id]
    assert paired.control_images_id == sorted(image.id for image in paired.control_images)


def test_links_read_as_ids_from_rows_and_from_a_document(session: Session) -> None:
    control_image = Image()
    control = TreatmentGroup(
        control_type="negative_control", observations=[Observation(images=[control_image])]
    )
    image = Image(control_images=[control_image])
    treated = TreatmentGroup(observations=[Observation(controls=[control], images=[image])])
    study = Study(
        research_group_id=1,
        status="draft",
        experiments=[Experiment(treatment_groups=[control, treated])],
    )
    session.add(study)
    session.flush()

    read = models.Study.model_validate(study, from_attributes=True)
    document = read.model_dump(mode="json")
    [_, treated_group] = document["experiments"][0]["treatment_groups"]
    [observation] = treated_group["observations"]

    assert observation["controls"] == [control.id]
    assert observation["images"][0]["control_images"] == [control_image.id]
    assert models.Study.model_validate(document) == read


def test_a_row_with_no_links_has_an_empty_list_of_ids(session: Session) -> None:
    assert Observation().controls_id == []
    assert Image().control_images_id == []


def test_deleting_an_image_removes_its_pairings_and_keeps_the_control(session: Session) -> None:
    control, treated = Image(), Image()
    treated.control_images.append(control)
    session.add_all([control, treated])
    session.commit()

    session.delete(treated)
    session.commit()

    assert _count(session, ImageControlImages) == 0
    assert session.scalars(select(Image)).all() == [control]


def test_deleting_an_observation_removes_its_links_and_keeps_the_control(
    session: Session,
) -> None:
    control = TreatmentGroup(control_type="negative_control")
    treated = TreatmentGroup(observations=[Observation(controls=[control])])
    session.add_all([control, treated])
    session.commit()

    session.delete(treated)
    session.commit()

    assert _count(session, ObservationControls) == 0
    assert _count(session, Observation) == 0
    assert session.scalars(select(TreatmentGroup)).all() == [control]


def test_a_groups_rows_are_read_in_the_order_of_their_positions(session: Session) -> None:
    last, first = Observation(position=1), Observation(position=0)
    group = TreatmentGroup(observations=[last, first])
    session.add(Experiment(treatment_groups=[TreatmentGroup(position=1), group]))
    session.commit()
    session.expire_all()

    assert last.id < first.id
    assert group.observations == [first, last]
    assert session.get(Experiment, group.Experiment_id).treatment_groups[0] is group
