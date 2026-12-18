"""Helpers shared by the API tests."""

import subprocess
from collections.abc import Sequence
from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response
from sampling import sample

from zapp_atlas.api.layout import RECONCILED, RESOURCES, SlotKind, layout
from zapp_atlas.schema.meta import CLASSES

# The few terms the tests name, as ROBOT exports an ontology's labels, and
# ZFIN's stages, as the bundle's Makefile takes them from its stage file.
LABELS_FIXTURES = sorted((Path(__file__).parent / "labels_fixture").glob("*.tsv"))
# A miniature of ZFIN's bulk downloads (see its README).
ZFIN_FIXTURE = Path(__file__).parent / "zfin_fixture"


def built(script: str, output: Path, *arguments: str) -> Path:
    """Run one of the extdata bundle's own builders, as the real bundle is built."""
    builder = Path(__file__).resolve().parents[2] / "extdata" / "scripts" / script
    subprocess.run(
        ["uv", "run", "--quiet", "--script", str(builder), str(output), *arguments], check=True
    )
    return output


CURATOR = "0000-0002-1825-0097"
OUTSIDER = "0000-0003-3333-4444"

# The resources created from a JSON body. An image is created by uploading a file.
JSON_RESOURCES = RESOURCES[:-1]

# The path segment under which a class is named in a path.
SEGMENTS = {
    "Study": "studies",
    "Experiment": "experiments",
    "Observation": "observations",
    "Image": "images",
}


def signin(client: TestClient, orcid_id: str) -> None:
    res = client.post(
        "/auth/dev/login", data={"orcid_id": orcid_id, "name": "Test User"}, follow_redirects=False
    )
    assert res.status_code in (303, 307)


def signout(client: TestClient) -> None:
    client.cookies.clear()


def make_group(client: TestClient, name: str) -> int:
    """Create a research group as whoever is signed in, who becomes its admin."""
    res = client.post("/api/research-groups", json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def item_url(resource: str, row_id: int) -> str:
    return f"/api/{SEGMENTS[resource]}/{row_id}"


def collection_url(resource: str, parent_id: int | None) -> str:
    """Where a new row of a resource is posted: beneath what holds it, if anything does."""
    container = layout().container(resource)
    if container is None:
        return f"/api/{SEGMENTS[resource]}"
    return f"{item_url(container.class_name, parent_id)}/{SEGMENTS[resource]}"


def body(
    resource: str, group: int, *, full: bool = True, status: str = "published"
) -> dict[str, object]:
    """A request body for a resource, built from the schema."""
    made = sample(resource, full=full)
    if resource == "Study":
        # A study names its group, and the rule that an unpublished study
        # carries a nickname is the one thing required slots alone do not meet.
        made |= {
            "research_group": group,
            "status": status,
            "nickname": made.get("nickname", "a working name"),
        }
    return made


def study_fields(group: int) -> dict[str, object]:
    """What every study body must say, whatever else a test puts in it."""
    return {
        key: value for key, value in body("Study", group, full=False).items() if key != "nickname"
    }


# What a response has that no body sent: generated ids, the slots the server
# works out itself, and what is saved through other routes.
NOT_SENT = {"id"} | {
    slot.name
    for class_name in CLASSES
    for slot in layout().slots(class_name)
    if slot.kind in (SlotKind.DERIVED, SlotKind.RESOURCE, SlotKind.LINK)
}


def comparable(value: object) -> object:
    """Drop what was never sent, and treat an empty list and an absent one alike."""
    if isinstance(value, dict):
        return {key: comparable(item) for key, item in value.items() if key not in NOT_SENT}
    if isinstance(value, list):
        return [comparable(item) for item in value] or None
    return value


def carried(resource: str, read: dict[str, object]) -> dict[str, object]:
    """A response reduced to the slots a request body for the resource stores on it."""
    return {slot.name: comparable(read[slot.name]) for slot in layout().stored_slots(resource)}


def experiment_body(
    *, exposures: Sequence[dict] = (), observations: Sequence[dict] = (), **group: object
) -> dict[str, object]:
    """An experiment of one treatment group, holding the parts given."""
    return {
        "treatment_groups": [
            {**group, "exposures": list(exposures), "observations": list(observations)}
        ]
    }


def add_experiment(client: TestClient, study_id: int, **parts: object) -> Response:
    """Post an experiment of one treatment group to a study."""
    return client.post(collection_url("Experiment", study_id), json=experiment_body(**parts))


def as_seen(experiment: dict) -> dict[str, str]:
    """The header that says which save of an experiment a request has seen."""
    return {"If-Experiment-Version": str(experiment["edit_version"])}


def as_body(class_name: str, read: dict) -> dict:
    """What was read of a row, as a request sends it back to keep it as it is."""
    sent = {}
    for slot in layout().body_slots(class_name):
        value = read[slot.name]
        if slot.kind in (SlotKind.OWNED, SlotKind.REFERENCE) and value is not None:
            value = (
                [as_body(slot.range, held) for held in value]
                if slot.multivalued
                else as_body(slot.range, value)
            )
        sent[slot.name] = value
    return ({"id": read["id"]} if class_name in RECONCILED else {}) | sent


def put_experiment(
    client: TestClient, experiment: dict, sent: dict, *, seen: int | None = None
) -> Response:
    """Replace an experiment, as a caller who last read it at ``seen``, or as read."""
    return client.put(
        item_url("Experiment", experiment["id"]),
        json=sent,
        headers=as_seen({"edit_version": seen or experiment["edit_version"]}),
    )


PNG = b"\x89PNG\r\n\x1a\n not really a picture"


def upload(client: TestClient, observation_id: int, **fields: str | list[str]) -> Response:
    """Upload an image. A field given a list is sent once for each value."""
    return client.post(
        f"/api/observations/{observation_id}/images",
        files={"file": ("fish.png", PNG, "image/png")},
        data=fields,
    )


def in_study(experiment: dict) -> dict:
    """An experiment as its study's tree gives it, without the count of its saves."""
    return {name: value for name, value in experiment.items() if name != "edit_version"}


def only_group(experiment: dict) -> dict:
    [group] = experiment["treatment_groups"]
    return group


def make_tree(client: TestClient, group: int, *, status: str = "published") -> dict[str, dict]:
    """Create a study and an experiment in it, with one row of every class the
    experiment owns. The rows are given by class."""
    study = client.post("/api/studies", json=body("Study", group, status=status))
    assert study.status_code == 201, study.text
    experiment = client.post(
        collection_url("Experiment", study.json()["id"]), json=body("Experiment", group)
    )
    assert experiment.status_code == 201, experiment.text
    treatment_group = only_group(experiment.json())
    [exposure] = treatment_group["exposures"]
    [observation] = treatment_group["observations"]
    return {
        "Study": study.json(),
        "Experiment": experiment.json(),
        "TreatmentGroup": treatment_group,
        "ExposureEvent": exposure,
        "Observation": observation,
    }
