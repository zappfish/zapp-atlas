"""A request that writes holds the database's write lock from its first
statement, and one that reads never takes it."""

import sqlite3
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from support import (
    CURATOR,
    OUTSIDER,
    as_seen,
    body,
    collection_url,
    in_study,
    make_group,
    make_tree,
    signin,
)

from zapp_atlas.main import create_app
from zapp_atlas.settings import AppSettings


@pytest.fixture
def engine(new_engine: Callable[..., Engine]) -> Engine:
    """One that gives up on a held lock almost at once."""
    return new_engine(busy_timeout=0.05)


@pytest.fixture
def client(settings: AppSettings, engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings, engine)) as client:
        yield client


@contextmanager
def write_lock(engine: Engine) -> Iterator[None]:
    """Hold the write lock, as a save in another process would."""
    with closing(sqlite3.connect(engine.url.database, isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        yield
        other.execute("ROLLBACK")


@contextmanager
def statements(engine: Engine) -> Iterator[list[str]]:
    """Every statement sent to the database inside the block."""
    sent: list[str] = []

    def note(_conn, _cursor, statement, *_rest) -> None:
        sent.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    yield sent
    event.remove(engine, "before_cursor_execute", note)


def test_a_write_takes_the_lock_before_it_reads_anything(
    client: TestClient, engine: Engine
) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")

    with statements(engine) as sent:
        assert client.post("/api/studies", json=body("Study", group)).status_code == 201

    assert sent[0] == "BEGIN IMMEDIATE"
    assert "BEGIN" not in sent


def test_a_save_is_one_transaction(client: TestClient, engine: Engine) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")

    with statements(engine) as sent:
        tree = make_tree(client, group)
        study = tree["Study"]["id"]
        renamed = body("Study", group) | {"nickname": "another name"}
        assert client.put(f"/api/studies/{study}", json=renamed).status_code == 200
        experiment = tree["Experiment"]
        res = client.delete(f"/api/experiments/{experiment['id']}", headers=as_seen(experiment))
        assert res.status_code == 204
        assert client.delete(f"/api/studies/{study}").status_code == 204

    # Begun once for each request: nothing is read back after the commit.
    begun = [statement for statement in sent if statement.startswith("BEGIN")]
    assert begun == ["BEGIN IMMEDIATE"] * 5


def test_a_save_outside_the_study_tree_is_one_transaction_too(
    client: TestClient, engine: Engine
) -> None:
    """A second one, to read back what was stored, could be refused after the save."""
    ab = {"background_zfin_id": "ZFIN:ZDB-GENO-960809-7"}
    with statements(engine) as sent:
        signin(client, CURATOR)
        group = f"/api/research-groups/{make_group(client, 'Test Lab')}"
        member = client.post(
            f"{group}/members", json={"member": f"ORCID:{OUTSIDER}", "role": "member"}
        )
        chemical = client.post(f"{group}/chemical-cabinet", json={"chemical_id": "CHEBI:16236"})
        fish = client.post(f"{group}/fish-tank", json={"fish": ab, "nickname": "house AB"})
        made = [member, chemical, fish]
        changed = [
            client.patch(f"{group}/members/{member.json()['id']}", json={"title": "Postdoc"}),
            client.patch(
                f"{group}/chemical-cabinet/{chemical.json()['id']}", json={"nickname": "EtOH"}
            ),
        ]
        removed = [
            client.delete(f"{group}/members/{member.json()['id']}"),
            client.delete(f"{group}/chemical-cabinet/{chemical.json()['id']}"),
            client.delete(f"{group}/fish-tank/{fish.json()['id']}"),
        ]

    assert [res.status_code for res in (*made, *changed, *removed)] == [201] * 3 + [200] * 2 + [
        204
    ] * 3, [res.text for res in (*made, *changed, *removed)]
    assert fish.json()["fish"]["background_name"] == "AB"
    assert changed[0].json()["title"] == "Postdoc"
    assert changed[1].json()["nickname"] == "EtOH"
    # The sign-in, the group, and the eight requests after it.
    begun = [statement for statement in sent if statement.startswith("BEGIN")]
    assert begun == ["BEGIN IMMEDIATE"] * 10


def test_a_read_never_takes_the_lock(client: TestClient, engine: Engine) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")
    study = client.post("/api/studies", json=body("Study", group)).json()

    with statements(engine) as sent, write_lock(engine):
        assert client.get(f"/api/studies/{study['id']}").json() == study

    assert sent[0] == "BEGIN"
    assert "BEGIN IMMEDIATE" not in sent


def test_a_write_that_cannot_have_the_lock_is_answered_503(
    client: TestClient, engine: Engine
) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")

    with write_lock(engine):
        refused = client.post("/api/studies", json=body("Study", group))

    assert refused.status_code == 503
    assert refused.json() == {"detail": {"code": "database_busy"}}
    assert refused.headers["retry-after"] == "1"
    assert client.get("/api/studies").json() == []
    assert client.post("/api/studies", json=body("Study", group)).status_code == 201


@contextmanager
def reader(engine: Engine) -> Iterator[None]:
    """Be partway through reading, as a GET in another process would be."""
    with closing(sqlite3.connect(engine.url.database, isolation_level=None)) as other:
        other.execute("BEGIN")
        other.execute("SELECT count(*) FROM Study").fetchall()
        yield
        other.execute("ROLLBACK")


def test_a_commit_a_reader_holds_up_is_answered_503_and_can_be_sent_again(
    client: TestClient, engine: Engine
) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")
    study = client.post("/api/studies", json=body("Study", group)).json()["id"]
    url = collection_url("Experiment", study)
    history = client.get(f"/api/studies/{study}/revisions").json()

    with reader(engine):
        refused = client.post(url, json=body("Experiment", group))

    assert refused.status_code == 503
    assert refused.json() == {"detail": {"code": "database_busy"}}
    assert client.get(f"/api/studies/{study}/revisions").json() == history
    assert client.get(f"/api/studies/{study}").json()["experiments"] == []

    # The refused save left nothing held: the same request goes through.
    assert client.post(url, json=body("Experiment", group)).status_code == 201
    assert len(client.get(f"/api/studies/{study}/revisions").json()) == len(history) + 1


@pytest.mark.parametrize("sent", [{"nickname": 3}, None], ids=["invalid", "not a member"])
def test_a_write_that_is_refused_gives_the_lock_back(
    client: TestClient, engine: Engine, sent: dict | None
) -> None:
    signin(client, CURATOR)
    group = make_group(client, "Test Lab")
    study = body("Study", group)
    if sent is None:
        signin(client, OUTSIDER)

    assert client.post("/api/studies", json=sent or study).status_code in (403, 404, 422)

    with write_lock(engine):
        pass
    signin(client, CURATOR)
    assert client.post("/api/studies", json=study).status_code == 201


def test_saves_made_at_once_take_turns(
    settings: AppSettings, new_engine: Callable[..., Engine]
) -> None:
    """Each waits for the lock, so each sees the revisions of those before it."""
    with TestClient(create_app(settings, new_engine())) as client:
        signin(client, CURATOR)
        group = make_group(client, "Test Lab")
        study = client.post("/api/studies", json=body("Study", group)).json()["id"]
        url = collection_url("Experiment", study)

        def save(number: int) -> dict:
            res = client.post(url, json={"name": f"Experiment {number}", "treatment_groups": []})
            assert res.status_code == 201, res.text
            return res.json()

        with ThreadPoolExecutor(max_workers=8) as pool:
            saved = list(pool.map(save, range(8)))

        revisions = client.get(f"/api/studies/{study}/revisions").json()
        assert [revision["version"] for revision in revisions] == list(range(1, 10))
        stored = client.get(f"/api/studies/{study}").json()["experiments"]
        assert sorted(stored, key=lambda e: e["name"]) == [in_study(e) for e in saved]
        # Each revision is the study as its own save left it: one experiment more.
        for version in range(1, 10):
            document = client.get(f"/api/studies/{study}/revisions/{version}").json()["document"]
            assert len(document["experiments"]) == version - 1
