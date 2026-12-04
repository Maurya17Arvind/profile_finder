"""Cross-link analysis: merging one account found under two addresses, and links between the
user's website and their profiles (reciprocal vs one-way)."""

import pytest
from sqlalchemy import select

from app.agents.crosslink_agent import same_site, site_host
from app.integrations import get_adapter
from app.models import ConnectedAccount, DiscoveryJob, User
from app.models.enums import Platform
from tests.helpers import auth_headers
from tests.test_discovery import API, grant, site, start  # noqa: F401  (fixture)
from tests.test_youtube import JANE, api  # noqa: F401  (fixture)

CHANNEL = f"https://www.youtube.com/channel/{JANE['id']}"
HANDLE = "https://www.youtube.com/@janevlogs"


def page(*links):
    return "<html><body>" + "".join(f'<a href="{u}">link</a>' for u in links) + "</body></html>"


def run(client, headers, **body):
    consent = grant(client, headers, platforms=("youtube", "instagram"))
    job = start(client, headers, consent, platforms=["youtube", "instagram"], **body).json()
    assert job["status"] == "completed", job
    profiles = client.get(f"{API}/profiles/{job['id']}", headers=headers).json()
    return job, profiles


def evidence(profile):
    return {e["evidence_type"] for e in profile["evidence"]}


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://jane.example/about", True),
        ("http://www.jane.example", True),
        ("https://blog.jane.example/post", True),
        ("https://evil-jane.example/", False),
        ("https://jane.example.evil.com/", False),
        ("mailto:me@jane.example", False),
        ("not a url", False),
    ],
)
def test_same_site(link, expected):
    assert same_site(link, site_host("https://www.jane.example/")) is expected


def test_reciprocal_link_merges_channel_and_makes_it_strong(client, site, api):  # noqa: F811
    # The website links to the channel by id; the API finds it by handle; the channel links back.
    site.page = page(CHANNEL)
    headers = auth_headers(client)
    job, profiles = run(client, headers, website_url="https://jane.example/", usernames=["JaneVlogs"])

    assert len(profiles) == 1, [p["profile_url"] for p in profiles]  # one account, not two
    yt = profiles[0]
    assert yt["profile_url"] == CHANNEL and yt["display_name"] == "Jane Vlogs"
    assert evidence(yt) == {"website_link", "official_api_match", "user_supplied_username", "reciprocal_link"}
    assert yt["ownership_status"] == "STRONG_CROSS_LINK"
    recip = next(e for e in yt["evidence"] if e["evidence_type"] == "reciprocal_link")
    assert recip["source_url"] == CHANNEL and "point at each other" in recip["description"]

    detail = client.get(f"{API}/discovery/{job['id']}", headers=headers).json()
    assert any(e["event_type"] == "crosslink.completed" for e in detail["events"])


def test_one_way_backlink_is_not_proof(client, site, api):  # noqa: F811
    site.page = page("https://instagram.com/jane.doe")  # does not link to the channel
    headers = auth_headers(client)
    _, profiles = run(client, headers, website_url="https://jane.example/", usernames=["JaneVlogs"])

    yt = next(p for p in profiles if p["platform"] == "youtube")
    assert "backlink_to_website" in evidence(yt) and "reciprocal_link" not in evidence(yt)
    assert yt["ownership_status"] == "UNCONFIRMED"
    back = next(e for e in yt["evidence"] if e["evidence_type"] == "backlink_to_website")
    assert "not proof on its own" in back["description"]


def test_no_website_no_link_analysis(client, site, api):  # noqa: F811, ARG001
    headers = auth_headers(client)
    _, profiles = run(client, headers, usernames=["JaneVlogs"])
    [yt] = profiles
    assert evidence(yt) == {"official_api_match", "user_supplied_username"}
    assert yt["ownership_status"] == "UNCONFIRMED"


def test_links_to_other_sites_are_ignored(client, site, api, monkeypatch):  # noqa: F811
    monkeypatch.setitem(JANE["snippet"], "description", "Find me at https://someone-else.example/")
    site.page = page(HANDLE)
    headers = auth_headers(client)
    _, profiles = run(client, headers, website_url="https://jane.example/", usernames=["JaneVlogs"])
    [yt] = profiles
    assert evidence(yt) == {"website_link", "official_api_match", "user_supplied_username"}
    assert yt["ownership_status"] == "STRONG_CROSS_LINK"  # from the website link alone


def test_connected_channel_merges_with_website_link_by_channel_id(client, db, site):  # noqa: F811
    headers = auth_headers(client)
    user = db.scalar(select(User))
    db.add(
        ConnectedAccount(
            user_id=user.id,
            platform=Platform.YOUTUBE,
            external_account_id=JANE["id"],
            username="@JaneVlogs",
            display_name="Jane Vlogs",
            profile_url=HANDLE,
            links=["https://jane.example/"],
        )
    )
    db.commit()
    site.page = page(CHANNEL)
    _, profiles = run(client, headers, website_url="https://jane.example/")

    [yt] = profiles
    assert yt["profile_url"] == HANDLE  # the connected account's address wins (its step runs first)
    assert yt["ownership_status"] == "VERIFIED"
    assert {"oauth_connection", "website_link", "reciprocal_link"} <= evidence(yt)


def test_rerunning_analysis_adds_nothing(client, db, site, api):  # noqa: F811
    from app.agents.crosslink_agent import CrossLinkAgent

    site.page = page(CHANNEL)
    headers = auth_headers(client)
    job, _ = run(client, headers, website_url="https://jane.example/", usernames=["JaneVlogs"])
    assert CrossLinkAgent().analyze(db, db.get(DiscoveryJob, __import__("uuid").UUID(job["id"]))) == {}


def test_youtube_account_url():
    yt = get_adapter(Platform.YOUTUBE)
    assert yt.account_url(JANE["id"]) == CHANNEL
    assert yt.account_url("not-a-channel") is None
    assert get_adapter(Platform.INSTAGRAM).account_url("17841") is None
