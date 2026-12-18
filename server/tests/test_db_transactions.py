"""A request that writes holds the database's write lock from its first
statement, and one that reads never takes it."""

import sqlite3
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from support import (
    CURATOR,
    OUTSIDER,
    PNG,
    as_body,
    as_seen,
    body,
    collection_url,
    in_study,
    item_url,
    make_group,
    make_tree,
    put_experiment,
    signin,
    upload,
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


def test_an_upload_whose_commit_is_refused_leaves_no_image(
    client: TestClient, engine: Engine
) -> None:
    signin(client, CURATOR)
    tree = make_tree(client, make_group(client, "Test Lab"))
    study, observation = tree["Study"]["id"], tree["Observation"]["id"]
    url = f"/api/observations/{observation}/images"
    history = client.get(f"/api/studies/{study}/revisions").json()

    with reader(engine):
        refused = client.post(url, files={"file": ("a.png", PNG + b"first", "image/png")})

    assert refused.status_code == 503
    assert client.get(f"/api/studies/{study}/revisions").json() == history
    experiment = client.get(item_url("Experiment", tree["Experiment"]["id"])).json()
    assert experiment["treatment_groups"][0]["observations"][0]["images"] == []

    # The file written before the commit is no image's. The next upload is
    # served as what it sent, whichever id it is given.
    stored = client.post(url, files={"file": ("a.png", PNG + b"second", "image/png")})
    assert stored.status_code == 201, stored.text
    assert client.get(item_url("Image", stored.json()["id"])).content == PNG + b"second"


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


@pytest.fixture
def patient(settings: AppSettings, new_engine: Callable[..., Engine]) -> Iterator[TestClient]:
    """A client of a database that waits for a held lock."""
    with TestClient(create_app(settings, new_engine())) as client:
        signin(client, CURATOR)
        yield client


def at_once[Result](*calls: Callable[[], Result]) -> list[Result]:
    """Make the calls together, each in a thread of its own."""
    start = Barrier(len(calls))

    def run(call: Callable[[], Result]) -> Result:
        start.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


def test_of_two_editors_of_one_experiment_the_second_is_told(patient: TestClient) -> None:
    tree = make_tree(patient, make_group(patient, "Test Lab"))
    study, read = tree["Study"]["id"], tree["Experiment"]
    history = patient.get(f"/api/studies/{study}/revisions").json()

    def rename(name: str) -> Callable[[], tuple[str, int, dict]]:
        def save() -> tuple[str, int, dict]:
            res = put_experiment(patient, read, as_body("Experiment", read) | {"name": name})
            return name, res.status_code, res.json()

        return save

    answers = at_once(*(rename(f"Editor {n}") for n in range(6)))

    [(name, _, saved)] = [answer for answer in answers if answer[1] == 200]
    assert (saved["name"], saved["edit_version"]) == (name, 2)
    late = [answer for answer in answers if answer[1] != 200]
    assert [(status, told) for _, status, told in late] == [
        (412, {"detail": {"code": "edit_version_stale"}})
    ] * 5
    assert patient.get(item_url("Experiment", read["id"])).json() == saved
    assert len(patient.get(f"/api/studies/{study}/revisions").json()) == len(history) + 1


def test_editors_of_two_experiments_of_one_study_both_save(patient: TestClient) -> None:
    group = make_group(patient, "Test Lab")
    study = patient.post("/api/studies", json=body("Study", group)).json()["id"]
    url = collection_url("Experiment", study)
    read = [patient.post(url, json=body("Experiment", group)).json() for _ in range(2)]
    history = patient.get(f"/api/studies/{study}/revisions").json()

    def rename(experiment: dict) -> Callable[[], dict]:
        def save() -> dict:
            sent = as_body("Experiment", experiment) | {"name": f"Edited {experiment['id']}"}
            res = put_experiment(patient, experiment, sent)
            assert res.status_code == 200, res.text
            return res.json()

        return save

    saved = at_once(*map(rename, read))

    # Each is answered with its own experiment as it saved it.
    assert [(e["id"], e["name"], e["edit_version"]) for e in saved] == [
        (e["id"], f"Edited {e['id']}", 2) for e in read
    ]
    assert patient.get(f"/api/studies/{study}").json()["experiments"] == [
        in_study(e) for e in saved
    ]
    # Each save is a revision of its own: the first holds one edit, the next both.
    revisions = patient.get(f"/api/studies/{study}/revisions").json()
    earlier, later = [revision["version"] for revision in revisions[len(history) :]]
    assert later == earlier + 1

    def names(version: int) -> list[str | None]:
        document = patient.get(f"/api/studies/{study}/revisions/{version}").json()["document"]
        return [experiment["name"] for experiment in document["experiments"]]

    edited = [e["name"] for e in saved]
    assert sorted(n for n in names(earlier) if n in edited) in ([edited[0]], [edited[1]])
    assert names(later) == edited


def test_a_read_during_saves_gives_a_version_with_what_that_save_stored(
    patient: TestClient,
) -> None:
    tree = make_tree(patient, make_group(patient, "Test Lab"))
    url = item_url("Experiment", tree["Experiment"]["id"])
    held = len(tree["Experiment"]["treatment_groups"])

    def save() -> list[int]:
        """Add a group a save, so the version says how many there are."""
        versions = []
        for _ in range(6):
            read = patient.get(url).json()
            sent = as_body("Experiment", read)
            sent["treatment_groups"].append({"exposures": [], "observations": []})
            versions.append(put_experiment(patient, read, sent).json()["edit_version"])
        return versions

    def reads() -> list[tuple[int, int]]:
        seen = [patient.get(url).json() for _ in range(40)]
        return [(e["edit_version"], len(e["treatment_groups"])) for e in seen]

    saved, *read = at_once(save, reads, reads, reads)

    assert saved == [2, 3, 4, 5, 6, 7]
    for version, groups in (pair for seen in read for pair in seen):
        assert groups == held + version - 1


@pytest.mark.parametrize("attempt", range(4))
def test_an_upload_and_a_save_removing_its_observation_do_not_both_happen(
    patient: TestClient, attempt: int
) -> None:
    """Whichever is first, no image is deleted and none is left without an observation."""
    tree = make_tree(patient, make_group(patient, "Test Lab"))
    experiment, observation = tree["Experiment"], tree["Observation"]["id"]
    sent = as_body("Experiment", experiment)
    sent["treatment_groups"][0]["observations"] = []

    def send() -> int:
        return upload(patient, observation).status_code

    def remove() -> int:
        return put_experiment(patient, experiment, sent).status_code

    answers = at_once(send, remove) if attempt % 2 else at_once(remove, send)[::-1]

    # The upload was first and the save is refused, or the save was and the
    # upload finds no observation.
    assert tuple(answers) in ((201, 409), (404, 200))
    read = patient.get(item_url("Experiment", experiment["id"])).json()
    observations = read["treatment_groups"][0]["observations"]
    stored = [p for p in Path(patient.app_state["settings"].upload_dir).rglob("*") if p.is_file()]
    if answers[0] == 201:
        assert len(observations[0]["images"]) == 1
        assert stored
    else:
        assert observations == []
        assert not stored
