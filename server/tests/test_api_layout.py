"""The API layout and the LinkML schema must describe the same model."""

from zapp_atlas.api.layout import (
    BODIES,
    RECONCILED,
    RESOURCES,
    STANDALONE,
    Container,
    SlotKind,
    layout,
)
from zapp_atlas.schema.meta import CLASSES


def test_every_concrete_class_is_placed() -> None:
    """A class added to the schema fails here until the layout says where it goes."""
    lay = layout()
    concrete = {name for name, cls in CLASSES.items() if not cls.abstract}
    reached = set().union(*(lay.within(resource) for resource in RESOURCES))

    assert set(RESOURCES) <= concrete
    assert set(STANDALONE) <= concrete
    assert concrete - set(RESOURCES) - set(STANDALONE) - reached == set()


def test_standalone_classes_are_not_part_of_any_resource() -> None:
    lay = layout()
    for resource in RESOURCES:
        assert not lay.within(resource) & set(STANDALONE)
        assert not lay.within(resource) & set(RESOURCES)


def test_an_experiment_is_saved_with_both_branches_of_its_groups() -> None:
    saved = layout().within("Experiment")

    assert {"TreatmentGroup", "ExposureEvent", "Observation"} <= saved
    # As far down each branch as it goes.
    assert {"StressorChemical", "Vehicle", "Regimen", "Phenotype", "PhenotypeTerm"} <= saved


def test_an_experiment_is_saved_without_its_images() -> None:
    assert "Image" not in layout().within("Experiment")
    assert "images" not in {slot.name for slot in layout().body_slots("Observation")}


def test_each_class_of_the_tree_is_held_by_the_one_above_it() -> None:
    lay = layout()

    assert lay.container("Study") is None
    assert lay.container("Experiment") == Container("Study", "experiments")
    assert lay.container("TreatmentGroup") == Container("Experiment", "treatment_groups")
    assert lay.container("ExposureEvent") == Container("TreatmentGroup", "exposures")
    assert lay.container("Observation") == Container("TreatmentGroup", "observations")
    assert lay.container("Image") == Container("Observation", "images")


def test_an_image_is_found_beneath_each_class_that_holds_one() -> None:
    lay = layout()

    def path(class_name: str) -> list[str]:
        return [slot.name for slot in lay.leading_to(class_name, "Image")]

    assert path("Study") == ["experiments"]
    assert path("Experiment") == ["treatment_groups"]
    # Only the branch an image is on.
    assert path("TreatmentGroup") == ["observations"]
    assert path("Observation") == ["images"]
    assert path("ExposureEvent") == []


def test_slots_are_sorted_into_kinds() -> None:
    kinds = {slot.name: slot.kind for slot in layout().slots("ExposureEvent")}
    assert kinds["comment"] is SlotKind.VALUE
    assert kinds["stressors"] is SlotKind.OWNED
    assert kinds["regimen"] is SlotKind.OWNED
    assert kinds["route"] is SlotKind.VALUE
    assert kinds["exposure_type"] is SlotKind.REFERENCE

    study = {slot.name: slot.kind for slot in layout().slots("Study")}
    assert study["research_group"] is SlotKind.VALUE
    assert study["annotators"] is SlotKind.DERIVED
    assert study["experiments"] is SlotKind.RESOURCE

    group = {slot.name: slot.kind for slot in layout().slots("TreatmentGroup")}
    assert group["exposures"] is SlotKind.OWNED
    assert group["observations"] is SlotKind.OWNED


def test_a_link_to_another_row_is_not_ownership_of_it() -> None:
    """A control is a group or an image that exists in its own right."""
    lay = layout()
    observation = {slot.name: slot.kind for slot in lay.slots("Observation")}
    image = {slot.name: slot.kind for slot in lay.slots("Image")}

    assert observation["images"] is SlotKind.RESOURCE
    assert observation["controls"] is SlotKind.LINK
    assert image["control_images"] is SlotKind.LINK
    # Neither link is followed to find what holds a class or where images are.
    assert lay.leading_to("Image", "Image") == ()
    assert lay.leading_to("Observation", "TreatmentGroup") == ()


def test_a_body_carries_its_links_and_the_writer_stores_the_rest() -> None:
    lay = layout()
    carried = {slot.name for slot in lay.body_slots("Observation")}
    stored = {slot.name for slot in lay.stored_slots("Observation")}

    assert carried - stored == {"controls"}
    assert {"id", "images"}.isdisjoint(carried)


def test_the_rows_that_keep_their_ids_are_saved_with_an_experiment() -> None:
    lay = layout()
    assert set(RECONCILED) <= lay.within("Experiment")
    # Each is held in a list, which a body has to give.
    for class_name in RECONCILED:
        container = lay.container(class_name)
        [slot] = [s for s in lay.slots(container.class_name) if s.name == container.slot]
        assert lay.is_replacement_list(slot), class_name


def test_no_other_list_has_to_be_given() -> None:
    lay = layout()
    required = {
        (class_name, slot.name)
        for class_name in CLASSES
        for slot in lay.slots(class_name)
        if lay.is_replacement_list(slot)
    }
    assert required == {
        ("Experiment", "treatment_groups"),
        ("TreatmentGroup", "exposures"),
        ("TreatmentGroup", "observations"),
    }


def test_only_a_row_a_request_can_both_create_and_link_to_is_keyed() -> None:
    lay = layout()
    assert [name for name in CLASSES if lay.is_keyed(name)] == ["TreatmentGroup"]


def test_generated_bodies_are_for_the_resources_and_a_research_group() -> None:
    assert set(RESOURCES) < set(BODIES)
    assert set(BODIES) - set(RESOURCES) <= set(STANDALONE)
