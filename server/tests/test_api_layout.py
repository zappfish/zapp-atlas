"""The API layout and the LinkML schema must describe the same model."""

from zapp_atlas.api.layout import RESOURCES, STANDALONE, Container, SlotKind, layout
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
