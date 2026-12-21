"""Saving a resource stores everything its body says, and nothing is left behind."""

import pytest
from sampling import sample
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from support import comparable

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.api.layout import RESOURCES, layout
from zapp_atlas.api.tree import assign, build, images_within, omitted, study_of
from zapp_atlas.schema import models, sqla

# The one thing a body of required slots alone cannot satisfy: the rule that an
# unpublished study carries a nickname.
SPARSE = {resource: sample(resource, full=False) for resource in RESOURCES}
SPARSE["Study"]["nickname"] = "a working name"


def _stored(class_name: str, row: sqla.Base) -> dict[str, object]:
    """What a row reads back as, reduced to the slots a body stores on it."""
    read = getattr(models, class_name).model_validate(row, from_attributes=True).model_dump()
    return {slot.name: comparable(read[slot.name]) for slot in layout().stored_slots(class_name)}


def _saved(session: Session, class_name: str, *, full: bool) -> tuple[sqla.Base, dict[str, object]]:
    body = getattr(models, f"{class_name}Input").model_validate(sample(class_name, full=full))
    row = build(session, class_name, body)
    session.add(row)
    session.commit()
    return row, comparable(body.model_dump())


@pytest.mark.parametrize("resource", RESOURCES)
def test_every_slot_of_a_resource_is_stored(session: Session, resource: str) -> None:
    row, body = _saved(session, resource, full=True)
    assert _stored(resource, row) == body


@pytest.mark.parametrize("resource", RESOURCES)
def test_replacing_a_resource_leaves_nothing_behind(session: Session, resource: str) -> None:
    row, _ = _saved(session, resource, full=True)
    sparse = getattr(models, f"{resource}Input").model_validate(SPARSE[resource])

    assign(session, resource, row, sparse)
    session.commit()

    assert _stored(resource, row) == comparable(sparse.model_dump())
    lay = layout()
    for class_name in lay.within(resource):
        if not lay.is_shared(class_name):
            count = session.scalar(select(func.count()).select_from(getattr(sqla, class_name)))
            assert count == 0, f"{class_name} rows outlived the {resource} that owned them"


def test_saving_the_same_body_twice_changes_nothing(session: Session) -> None:
    row, body = _saved(session, "ExposureEvent", full=True)
    assign(session, "ExposureEvent", row, models.ExposureEventInput.model_validate(body))
    session.commit()
    assert _stored("ExposureEvent", row) == body
    assert session.scalar(select(func.count()).select_from(sqla.StressorChemical)) == 1


def test_a_shared_row_used_twice_in_one_body_is_stored_once(session: Session) -> None:
    phenotype = sample("Phenotype", full=True)
    body = models.ObservationInput.model_validate({"phenotypes": [phenotype, phenotype]})
    session.add(build(session, "Observation", body))
    session.commit()
    assert session.scalar(select(func.count()).select_from(sqla.PhenotypeTerm)) == 1
    assert session.scalar(select(func.count()).select_from(sqla.Phenotype)) == 2


def test_deleting_a_row_takes_what_it_owns(session: Session) -> None:
    row, _ = _saved(session, "ExposureEvent", full=True)
    session.delete(row)
    session.commit()
    for class_name in ("StressorChemical", "Vehicle", "Regimen", "QuantityValue"):
        assert session.scalar(select(func.count()).select_from(getattr(sqla, class_name))) == 0


def test_a_rows_study_and_images_are_found_through_the_tree(session: Session) -> None:
    images = [sqla.Image(), sqla.Image()]
    group = sqla.TreatmentGroup(
        exposures=[sqla.ExposureEvent()],
        observations=[sqla.Observation(images=images[:1]), sqla.Observation(images=images[1:])],
    )
    experiment = sqla.Experiment(treatment_groups=[sqla.TreatmentGroup(), group])
    study = sqla.Study(research_group_id=1, status="draft", experiments=[experiment])
    session.add(study)
    session.commit()

    for class_name, row in (
        ("Experiment", experiment),
        ("TreatmentGroup", group),
        ("ExposureEvent", group.exposures[0]),
        ("Observation", group.observations[1]),
        ("Image", images[1]),
    ):
        assert study_of(session, class_name, row) is study, class_name

    assert list(images_within("Study", study)) == images
    assert list(images_within("Experiment", experiment)) == images
    assert list(images_within("Observation", group.observations[1])) == images[1:]
    assert list(images_within("Image", images[0])) == images[:1]


def test_blank_text_is_stored_as_none(session: Session) -> None:
    body = models.TreatmentGroupInput(
        rearing_condition_comment="   ", exposures=[], observations=[]
    )
    assert build(session, "TreatmentGroup", body).rearing_condition_comment is None


@pytest.mark.parametrize(
    ("class_name", "body"),
    [
        ("StressorChemical", {}),
        ("StressorChemical", {"chemical_id": "CHEBI:1", "manufacturer": "other_not_listed"}),
        ("Vehicle", {"vehicle_type": "other_not_listed"}),
        ("Study", {"research_group": 1, "status": "draft"}),
        ("Study", {"research_group": 1, "status": "draft", "nickname": "  "}),
    ],
)
def test_schema_rules_are_enforced(session: Session, class_name: str, body: dict) -> None:
    with pytest.raises(SchemaRuleViolation):
        # A class whose body is the class as the schema has it has no Input variant.
        model = getattr(models, f"{class_name}Input", getattr(models, class_name))
        build(session, class_name, model.model_validate(body))


def test_a_rule_that_is_satisfied_passes(session: Session) -> None:
    body = models.StressorChemical(
        manufacturer="other_not_listed",
        unrecognized_manufacturer_name="A supplier",
        unrecognized_chemical_name="mystery compound",
    )
    assert build(session, "StressorChemical", body).unrecognized_chemical_name


def test_the_rows_of_a_list_given_in_full_are_stored_in_its_order(session: Session) -> None:
    group = {"exposures": [{}, {}], "observations": [{}, {}, {}]}
    body = models.ExperimentInput.model_validate({"treatment_groups": [group, group]})
    experiment = build(session, "Experiment", body)

    assert [g.position for g in experiment.treatment_groups] == [0, 1]
    for stored in experiment.treatment_groups:
        assert [e.position for e in stored.exposures] == [0, 1]
        assert [o.position for o in stored.observations] == [0, 1, 2]


def _experiment(*groups: dict) -> models.ExperimentInput:
    return models.ExperimentInput.model_validate({"treatment_groups": list(groups)})


def _group(*, id: int | None = None, exposures: int = 0, observations: int = 0) -> dict:
    return {
        "id": id,
        "exposures": [{} for _ in range(exposures)],
        "observations": [{} for _ in range(observations)],
    }


@pytest.fixture
def saved(session: Session) -> sqla.Experiment:
    """An experiment of two groups, the first with two exposures and two observations."""
    experiment = build(
        session, "Experiment", _experiment(_group(exposures=2, observations=2), _group())
    )
    session.add(experiment)
    session.flush()
    return experiment


def test_an_entry_that_names_a_saved_row_changes_it_in_place(
    session: Session, saved: sqla.Experiment
) -> None:
    first, second = saved.treatment_groups
    exposures, observations = list(first.exposures), list(first.observations)
    body = _experiment(
        {**_group(id=second.id), "rearing_condition_comment": "moved up"},
        {
            "id": first.id,
            # The two exposures swapped, and a new observation between the old.
            "exposures": [{"id": exposures[1].id}, {"id": exposures[0].id, "comment": "first"}],
            "observations": [{"id": observations[0].id}, {}, {"id": observations[1].id}],
        },
        _group(),
    )

    assign(session, "Experiment", saved, body)
    session.flush()
    session.expire_all()

    assert saved.treatment_groups[:2] == [second, first]
    assert second.rearing_condition_comment == "moved up"
    assert first.exposures == [exposures[1], exposures[0]]
    assert exposures[0].comment == "first"
    old, new, older = first.observations
    assert (old, older) == tuple(observations)
    assert new.id > max(o.id for o in observations)
    assert saved.treatment_groups[2].id > max(first.id, second.id)
    assert [g.position for g in saved.treatment_groups] == [0, 1, 2]
    assert [o.position for o in first.observations] == [0, 1, 2]


def test_a_saved_row_no_entry_names_is_deleted_with_what_it_holds(
    session: Session, saved: sqla.Experiment
) -> None:
    first, second = saved.treatment_groups
    kept = first.observations[1]
    body = _experiment({"id": first.id, "exposures": [], "observations": [{"id": kept.id}]})

    left_out = [(name, row.id) for name, row in omitted("Experiment", saved, body)]
    assign(session, "Experiment", saved, body)
    session.flush()
    session.expire_all()

    assert saved.treatment_groups == [first]
    assert first.observations == [kept]
    assert session.scalars(select(sqla.ExposureEvent)).all() == []
    assert session.get(sqla.TreatmentGroup, second.id) is None
    assert sorted(left_out) == sorted(
        [
            ("TreatmentGroup", second.id),
            ("Observation", kept.id - 1),
            *(("ExposureEvent", exposure_id) for exposure_id in (1, 2)),
        ]
    )


def test_an_id_is_good_only_for_the_list_it_was_saved_in(
    session: Session, saved: sqla.Experiment
) -> None:
    first, second = saved.treatment_groups
    exposure, observation = first.exposures[0], first.observations[0]
    kept = {"id": first.id, "exposures": [], "observations": []}

    def refused(*groups: dict) -> tuple[str, tuple]:
        with pytest.raises(SchemaRuleViolation) as raised:
            assign(session, "Experiment", saved, _experiment(*groups))
        session.rollback()
        return str(raised.value), raised.value.loc

    unknown = refused({**kept, "id": 999})
    assert unknown[1] == ("treatment_groups", 0, "id")
    # A row saved under another parent is refused as one that does not exist is.
    moved = refused(kept, {"id": second.id, "exposures": [{"id": exposure.id}], "observations": []})
    assert moved[1] == ("treatment_groups", 1, "exposures", 0, "id")
    assert moved[0].replace(str(exposure.id), "N") == unknown[0].replace(
        "TreatmentGroup", "ExposureEvent"
    ).replace("999", "N")
    # An exposure's id is not an observation's.
    assert refused({**kept, "observations": [{"id": observation.id + 50}]})[1] == (
        "treatment_groups",
        0,
        "observations",
        0,
        "id",
    )
    twice = refused(kept, kept)
    assert twice[1] == ("treatment_groups", 1, "id")
    assert "twice" in twice[0]


def test_a_new_row_has_no_saved_id(session: Session) -> None:
    with pytest.raises(SchemaRuleViolation) as raised:
        build(session, "Experiment", _experiment(_group(), _group(id=1)))
    assert raised.value.loc == ("treatment_groups", 1, "id")
