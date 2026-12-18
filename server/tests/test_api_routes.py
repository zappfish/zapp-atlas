"""The hand-written routes must agree with the layout, and every write must be gated.

The routers are written by hand, so nothing but these tests stops one from
drifting: taking a body the layout does not describe, missing a verb, or
letting an anonymous caller write.
"""

from collections.abc import Iterator

from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from support import SEGMENTS

from zapp_atlas.api.authz import require_current_identity
from zapp_atlas.api.layout import RESOURCES, layout
from zapp_atlas.api.resources import PATH_PARAMETERS
from zapp_atlas.schema import models

# Routes for the classes the layout lists as standalone, and the lookups.
OUTSIDE_THE_TREE = ("/api/research-groups", "/api/chemicals", "/api/zfin")

# The resources a PUT replaces.
REPLACED = ("Study", "Image")

# POSTs that change nothing: each is a lookup that takes a body only because
# what it looks up does not fit in a query string.
READS_SENT_AS_POST = {
    ("POST", "/api/chemicals/normalize"),
    ("POST", "/api/zfin/resolve"),
}


def _api_routes(client: TestClient) -> dict[tuple[str, str], APIRoute]:
    return {
        (method, route.path): route
        for route in client.app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
        for method in route.methods
    }


def _item(class_name: str) -> str:
    return f"/api/{SEGMENTS[class_name]}/{{{PATH_PARAMETERS[class_name]}}}"


def _collection(resource: str) -> str:
    container = layout().container(resource)
    if container is None:
        return f"/api/{SEGMENTS[resource]}"
    return f"{_item(container.class_name)}/{SEGMENTS[resource]}"


def test_every_resource_has_its_routes_with_the_derived_models(client: TestClient) -> None:
    routes = _api_routes(client)
    for resource in RESOURCES:
        body = getattr(models, f"{resource}Input")
        read = getattr(models, resource)

        create = routes["POST", _collection(resource)]
        assert issubclass(create.body_field.field_info.annotation, body), resource
        assert issubclass(create.response_model, read), resource
        if resource in REPLACED:
            replace = routes["PUT", _item(resource)]
            assert replace.body_field.field_info.annotation is body, resource
            assert replace.response_model is read, resource

        assert ("DELETE", _item(resource)) in routes, resource
        fetch = routes["GET", _item(resource)]
        # An image is fetched as the file itself.
        assert fetch.response_model is (None if resource == "Image" else create.response_model), (
            resource
        )


def test_the_tree_has_no_write_routes_but_those(client: TestClient) -> None:
    expected = {
        (method, path)
        for resource in RESOURCES
        for method, path in (
            ("POST", _collection(resource)),
            ("PUT", _item(resource)),
            ("DELETE", _item(resource)),
        )
        if method != "PUT" or resource in REPLACED
    }
    writes = {
        (method, path)
        for method, path in _api_routes(client)
        if method != "GET" and not path.startswith(OUTSIDE_THE_TREE)
    }
    assert writes == expected


def _calls(dependant: Dependant) -> Iterator[object]:
    yield dependant.call
    for dependency in dependant.dependencies:
        yield from _calls(dependency)


def test_every_write_requires_a_signed_in_caller(client: TestClient) -> None:
    """A new write route fails here until it is gated."""
    ungated = {
        key
        for key, route in _api_routes(client).items()
        if key[0] != "GET"
        and key not in READS_SENT_AS_POST
        and require_current_identity not in _calls(route.dependant)
    }
    assert ungated == set()


def test_every_route_naming_a_row_loads_it_through_the_gate(client: TestClient) -> None:
    """A route that fetched its own row would skip the check that hides drafts."""
    ungated = {
        key
        for key, route in _api_routes(client).items()
        if "{" in key[1]
        and not key[1].startswith(OUTSIDE_THE_TREE)
        and not any(
            getattr(call, "__module__", None) == "zapp_atlas.api.resources"
            for call in _calls(route.dependant)
        )
    }
    assert ungated == set()
