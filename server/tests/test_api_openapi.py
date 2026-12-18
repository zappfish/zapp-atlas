"""The OpenAPI document: what it says, and that the client's copy matches it."""

import json
from pathlib import Path

from zapp_atlas.api.layout import layout
from zapp_atlas.api.openapi import openapi_document
from zapp_atlas.schema.meta import CLASSES

CLIENT_COPY = Path(__file__).resolve().parents[2] / "client" / "src" / "api" / "openapi.json"


def test_the_clients_openapi_document_is_current() -> None:
    """The client's request and response types are generated from this file.

    If it is stale, the client is typed against an API the server no longer
    serves. Regenerate it, and the types, with ``just api-types``.
    """
    assert CLIENT_COPY.read_text() == openapi_document(), (
        "client/src/api/openapi.json is out of date; run `just api-types`"
    )


def test_a_field_is_published_under_its_slots_name() -> None:
    """Never under the name of the column or attribute a row keeps it in."""
    schemas = json.loads(openapi_document())["components"]["schemas"]
    kept_elsewhere = [
        (class_name, slot)
        for class_name in CLASSES
        for slot in layout().slots(class_name)
        if slot.attribute != slot.name
    ]
    assert kept_elsewhere

    for class_name, slot in kept_elsewhere:
        if class_name in schemas:
            assert slot.name in schemas[class_name]["properties"], (class_name, slot.name)
    for name, schema in schemas.items():
        hidden = {slot.attribute for _, slot in kept_elsewhere} & set(schema.get("properties", ()))
        assert not hidden, name


def test_an_experiments_writes_say_which_version_they_take() -> None:
    item = json.loads(openapi_document())["paths"]["/api/experiments/{experiment_id}"]
    for method in ("put", "delete"):
        [header] = [p for p in item[method]["parameters"] if p["in"] == "header"]
        assert (header["name"], header["required"]) == ("If-Experiment-Version", True)
        assert {"412", "428"} <= set(item[method]["responses"])
    assert "409" in item["put"]["responses"]
    assert all(p["in"] != "header" for p in item["get"]["parameters"])
