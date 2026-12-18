import os
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from zapp_atlas.db import get_engine, get_session_factory, init_db
from zapp_atlas.labels import Labels
from zapp_atlas.main import create_app
from zapp_atlas.reference import ReferenceData
from zapp_atlas.settings import AppSettings
from zapp_atlas.zfin import Zfin


@pytest.fixture
def new_engine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Callable[..., Engine]]:
    """Make an engine on an empty database of a test's own.

    In a file, as the app's is: each connection to a database in memory would
    be given a database to itself.
    """
    directory = tmp_path_factory.mktemp("db")
    engines: list[Engine] = []

    def make(**options: float) -> Engine:
        engines.append(get_engine(directory / f"zapp-{len(engines)}.db", **options))
        return engines[-1]

    yield make
    for engine in engines:
        engine.dispose()


@pytest.fixture(autouse=True)
def _no_zapp_environment(monkeypatch) -> None:
    """Keep the developer's ZAPP_ environment variables out of the tests'
    settings, as `_env_file=None` keeps out their server/.env."""
    for name in list(os.environ):
        if name.startswith("ZAPP_"):
            monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def _no_orcid_public_api(monkeypatch) -> None:
    """Keep tests off the network: ORCID public-name lookups find nothing.

    Tests that care about the prefetched name monkeypatch the same symbol.
    """
    monkeypatch.setattr(
        "zapp_atlas.auth.services.fetch_orcid_public_name",
        lambda *args, **kwargs: None,
    )


@pytest.fixture(scope="session")
def labels_db(tmp_path_factory) -> Path:
    """labels.db built from tests/labels_fixture: the few terms the tests
    name, and ZFIN's stages."""
    from support import LABELS_FIXTURES, built

    return built(
        "labels_db.py",
        tmp_path_factory.mktemp("labels") / "labels.db",
        *map(str, LABELS_FIXTURES),
    )


@pytest.fixture(scope="session")
def extdata_dir(tmp_path_factory, labels_db, zfin_db) -> Path:
    """Where the app looks for its reference bundle: a directory holding the
    tests' own term labels and ZFIN records and nothing else, whatever the
    developer has built. A module overrides this to have no bundle."""
    import shutil

    bundle = tmp_path_factory.mktemp("extdata")
    shutil.copy(labels_db, bundle / "labels.db")
    shutil.copy(zfin_db, bundle / "zfin.db")
    return bundle


@pytest.fixture
def settings(tmp_path, extdata_dir) -> AppSettings:
    """The settings a test's app is built with. A module may override this.

    Dev sign-in is on, so a test can sign in as anyone; a test of the
    production default turns it off.

    `_env_file=None` stops pydantic-settings from reading the developer's
    server/.env, so tests don't depend on local config. In particular
    ZAPP_DEV_AUTH (which CLAUDE.md tells you to enable for UI work) must not
    leak in, or test_dev_login_is_absent_by_default fails on your machine while
    passing on CI.
    """
    return AppSettings(
        skip_seed=True,
        dev_auth=True,
        upload_dir=tmp_path,
        extdata_dir=extdata_dir,
        _env_file=None,
    )


@pytest.fixture
def make_client(
    settings: AppSettings, new_engine: Callable[..., Engine]
) -> Iterator[Callable[..., TestClient]]:
    """Make a client of an app of its own, started, on an empty database.

    The app is built with `settings`, changed by whatever settings are named.
    """
    with ExitStack() as stack:

        def make(**changes: object) -> TestClient:
            unknown = changes.keys() - AppSettings.model_fields.keys()
            assert not unknown, f"not settings: {sorted(unknown)}"
            app = create_app(settings.model_copy(update=changes), new_engine())
            return stack.enter_context(TestClient(app))

        yield make


@pytest.fixture
def client(make_client: Callable[..., TestClient]) -> TestClient:
    return make_client()


@pytest.fixture(scope="session")
def zfin_db(tmp_path_factory) -> Path:
    """zfin.db built from tests/zfin_fixture by the real extdata builder."""
    from support import ZFIN_FIXTURE, built

    return built(
        "zfin_db.py",
        tmp_path_factory.mktemp("zfin") / "zfin.db",
        str(ZFIN_FIXTURE),
        "--zfin-date",
        "2026.11.01",
    )


@pytest.fixture
def session(new_engine: Callable[..., Engine], labels_db, zfin_db) -> Iterator[Session]:
    """A session that writes to an empty database, for tests below the HTTP layer."""
    # As the app's sessions carry it.
    reference: ReferenceData = {"zfin": Zfin(zfin_db), "labels": Labels(labels_db)}
    with get_session_factory(init_db(new_engine()), reference, writes=True)() as session:
        yield session


@pytest.fixture
def group(client: TestClient) -> int:
    """A research group whose admin, the curator, is left signed in."""
    from support import CURATOR, make_group, signin

    signin(client, CURATOR)
    return make_group(client, "Test Lab")


@pytest.fixture
def tree(client: TestClient, group: int) -> dict[str, dict]:
    """A published study and an experiment in it, with one row of every class
    the experiment owns, as created."""
    from support import make_tree

    return make_tree(client, group)
