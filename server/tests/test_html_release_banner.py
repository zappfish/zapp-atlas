"""The banner shown above every page on a prerelease."""

DISCUSSION = "https://github.com/zappfish/zapp-atlas/discussions/201"


def test_a_prerelease_shows_the_banner_with_its_discussion(make_client) -> None:
    client = make_client(
        release_tag="v1.0.0-pre.2", release_discussion_url=DISCUSSION, release_is_prerelease=True
    )

    res = client.get("/")

    assert 'class="release-banner"' in res.text
    assert "v1.0.0-pre.2" in res.text
    assert f'href="{DISCUSSION}"' in res.text


def test_a_prerelease_without_a_discussion_leaves_out_the_link(make_client) -> None:
    client = make_client(release_tag="v1.0.0-pre.2", release_is_prerelease=True)

    res = client.get("/")

    assert 'class="release-banner"' in res.text
    assert "discussion thread" not in res.text


def test_a_full_release_shows_no_banner(make_client) -> None:
    client = make_client(
        release_tag="v1.0.0", release_discussion_url=DISCUSSION, release_is_prerelease=False
    )

    assert 'class="release-banner"' not in client.get("/").text


def test_no_release_shows_no_banner(client) -> None:
    assert 'class="release-banner"' not in client.get("/").text


def test_the_client_shell_shows_the_banner_too(make_client) -> None:
    client = make_client(release_tag="v1.0.0-pre.2", release_is_prerelease=True)
    client.post("/auth/dev/login", data={"name": "Ada Lovelace"})

    assert 'class="release-banner"' in client.get("/my-submissions").text
