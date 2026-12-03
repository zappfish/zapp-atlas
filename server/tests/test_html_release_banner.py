"""The banner shown above every page on a prerelease."""

from fastapi.testclient import TestClient

DISCUSSION = "https://github.com/zappfish/zapp-atlas/discussions/201"


def _release(client: TestClient, **values) -> None:
    for name, value in values.items():
        setattr(client.app.state.settings, f"release_{name}", value)


def test_a_prerelease_shows_the_banner_with_its_discussion(client: TestClient) -> None:
    _release(client, tag="v1.0.0-pre.2", discussion_url=DISCUSSION, is_prerelease=True)

    res = client.get("/")

    assert 'class="release-banner"' in res.text
    assert "v1.0.0-pre.2" in res.text
    assert f'href="{DISCUSSION}"' in res.text


def test_a_prerelease_without_a_discussion_leaves_out_the_link(
    client: TestClient,
) -> None:
    _release(client, tag="v1.0.0-pre.2", is_prerelease=True)

    res = client.get("/")

    assert 'class="release-banner"' in res.text
    assert "discussion thread" not in res.text


def test_a_full_release_shows_no_banner(client: TestClient) -> None:
    _release(client, tag="v1.0.0", discussion_url=DISCUSSION, is_prerelease=False)

    assert 'class="release-banner"' not in client.get("/").text


def test_no_release_shows_no_banner(client: TestClient) -> None:
    assert 'class="release-banner"' not in client.get("/").text


def test_the_client_shell_shows_the_banner_too(client: TestClient) -> None:
    _release(client, tag="v1.0.0-pre.2", is_prerelease=True)
    client.app.state.settings.dev_auth = True
    client.post("/auth/dev/login", data={"name": "Ada Lovelace"})

    assert 'class="release-banner"' in client.get("/my-submissions").text
