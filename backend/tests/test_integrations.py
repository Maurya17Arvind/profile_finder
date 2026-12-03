import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.integrations import all_adapters, get_adapter, identify_profile_url
from app.integrations.base import (
    AdapterUnavailable,
    LookupRequest,
    PermanentAdapterError,
    TransientAdapterError,
)
from app.integrations.links import extract_links
from app.integrations.safe_http import SafeFetcher, UnsafeURLError
from app.models import PlatformIntegration
from app.models.enums import IntegrationStatus, Platform
from app.services.integration_service import sync_integrations

# --------------------------------------------------------------------------- URL recognition


@pytest.mark.parametrize(
    ("url", "platform", "canonical"),
    [
        ("https://instagram.com/Jane.Doe", Platform.INSTAGRAM, "https://www.instagram.com/jane.doe/"),
        ("http://www.instagram.com/jane_doe/?hl=en", Platform.INSTAGRAM, "https://www.instagram.com/jane_doe/"),
        (
            "https://m.facebook.com/profile.php?id=1234",
            Platform.FACEBOOK,
            "https://www.facebook.com/profile.php?id=1234",
        ),
        ("https://www.facebook.com/Jane.Doe.42", Platform.FACEBOOK, "https://www.facebook.com/jane.doe.42"),
        ("https://uk.linkedin.com/in/jane-doe-123/", Platform.LINKEDIN, "https://www.linkedin.com/in/jane-doe-123/"),
        ("https://www.tiktok.com/@jane.doe", Platform.TIKTOK, "https://www.tiktok.com/@jane.doe"),
        ("https://youtube.com/@JaneVlogs", Platform.YOUTUBE, "https://www.youtube.com/@janevlogs"),
        (
            "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv",
            Platform.YOUTUBE,
            "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv",
        ),
        ("https://twitter.com/JaneDoe?s=20", Platform.X, "https://x.com/janedoe"),
        ("https://x.com/jane_doe", Platform.X, "https://x.com/jane_doe"),
        ("https://old.reddit.com/u/Jane_Doe", Platform.REDDIT, "https://www.reddit.com/user/jane_doe/"),
        ("https://in.pinterest.com/janedoe/", Platform.PINTEREST, "https://www.pinterest.com/janedoe/"),
        ("https://www.threads.net/@jane", Platform.THREADS, "https://www.threads.com/@jane"),
    ],
)
def test_profile_urls_are_recognised_and_canonicalised(url, platform, canonical):
    ref = identify_profile_url(url)
    assert ref is not None and ref.platform == platform and ref.url == canonical


@pytest.mark.parametrize(
    "url",
    [
        "https://www.instagram.com/p/Cabc123/",
        "https://www.facebook.com/sharer/sharer.php?u=https://example.com",
        "https://www.facebook.com/groups/somegroup",
        "https://x.com/intent/tweet?text=hi",
        "https://twitter.com/share",
        "https://www.linkedin.com/company/acme",
        "https://www.linkedin.com/shareArticle?url=x",
        "https://www.youtube.com/watch?v=abc",
        "https://www.reddit.com/r/python/",
        "https://www.pinterest.com/pin/12345/",
        "https://www.tiktok.com/@jane/video/123",
        "https://example.com/jane",
        "javascript:alert(1)",
        "ftp://instagram.com/jane",
        "https://instagram.com.evil.example/jane",
    ],
)
def test_non_profile_urls_are_ignored(url):
    assert identify_profile_url(url) is None


def test_every_platform_has_an_adapter_and_none_claims_access_it_lacks():
    settings = get_settings()
    platforms = {a.platform for a in all_adapters()}
    assert platforms == set(Platform)
    for adapter in all_adapters():
        state = adapter.state(settings)
        assert state.reason
        if adapter.platform != Platform.WEBSITE:
            # No platform API is configured or approved in this build.
            assert state.status in (IntegrationStatus.REQUIRES_APPROVAL, IntegrationStatus.NOT_CONFIGURED)
            with pytest.raises(AdapterUnavailable):
                adapter.lookup(_request(), None, settings)


def test_integrations_endpoint(client):
    res = client.get("/api/v1/integrations")
    assert res.status_code == 200
    data = {i["platform"]: i for i in res.json()}
    assert len(data) == 10
    assert data["website"]["lookup_available"] is True and data["website"]["link_detection"] is False
    assert data["instagram"]["status"] == "requires_approval" and data["instagram"]["link_detection"] is True
    assert not any(i["lookup_available"] for p, i in data.items() if p != "website")


def test_sync_integrations_mirrors_status(db):
    sync_integrations(db)
    db.commit()
    rows = {r.platform: r for r in db.scalars(select(PlatformIntegration))}
    assert len(rows) == 10
    assert rows[Platform.LINKEDIN].status == IntegrationStatus.REQUIRES_APPROVAL
    sync_integrations(db)  # idempotent
    db.commit()
    assert len(list(db.scalars(select(PlatformIntegration)))) == 10


# --------------------------------------------------------------------------- SSRF guard
PUBLIC_IP = "93.184.215.14"


def fake_resolver(table):
    def resolve(host, port):  # noqa: ARG001
        if host not in table:
            raise PermanentAdapterError("not found", code="dns_failed")
        return table[host]

    return resolve


def fetcher(handler, hosts=None, **kw):
    hosts = hosts or {"jane.example": [PUBLIC_IP]}
    return SafeFetcher(
        user_agent="ProfileFinderBot/1.0 (test)",
        resolver=fake_resolver(hosts),
        transport=httpx.MockTransport(handler),
        **kw,
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://10.1.2.3/",
        "http://192.168.0.1/",
        "http://100.64.0.1/",
        "http://printer.local/",
        "http://intranet/",
        "https://jane.example:8443/",
        "file:///etc/passwd",
        "gopher://jane.example/",
        "http://user:pass@jane.example/",
        "http://rebind.example/",  # public-looking name resolving to a private address
        "http://mixed.example/",  # any private answer is enough to refuse
    ],
)
def test_unsafe_urls_are_refused(url):
    f = fetcher(
        lambda r: httpx.Response(200),
        {"jane.example": [PUBLIC_IP], "rebind.example": ["10.0.0.5"], "mixed.example": [PUBLIC_IP, "127.0.0.1"]},
    )
    with pytest.raises(UnsafeURLError):
        f.check_url(url)


def test_request_goes_to_vetted_ip_with_original_host():
    seen = {}

    def handler(request):
        seen["host"] = request.url.host
        seen["header"] = request.headers["host"]
        seen["sni"] = request.extensions.get("sni_hostname")
        seen["ua"] = request.headers["user-agent"]
        return httpx.Response(200, html="<p>hi</p>")

    result = fetcher(handler).get("https://jane.example/about")
    assert seen == {
        "host": PUBLIC_IP,
        "header": "jane.example",
        "sni": "jane.example",
        "ua": "ProfileFinderBot/1.0 (test)",
    }
    assert result.status_code == 200 and result.text == "<p>hi</p>"


def test_redirect_to_private_address_is_refused():
    def handler(request):
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    with pytest.raises(UnsafeURLError):
        fetcher(handler).get("https://jane.example/")


def test_redirect_loop_and_size_cap():
    loop = fetcher(lambda r: httpx.Response(302, headers={"location": "/again"}))
    with pytest.raises(PermanentAdapterError, match="redirected too many times"):
        loop.get("https://jane.example/")

    big = fetcher(lambda r: httpx.Response(200, content=b"a" * 5000), max_bytes=1000).get("https://jane.example/")
    assert big.truncated and len(big.text) == 1000


def test_timeout_is_transient():
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    with pytest.raises(TransientAdapterError):
        fetcher(handler).get("https://jane.example/")


# --------------------------------------------------------------------------- website adapter
PAGE = """
<html><head><link rel="me" href="https://mastodon.example/@jane"><link rel="stylesheet" href="/x.css">
<link rel="me" href="https://github.com/jane"></head><body>
<a href="https://instagram.com/Jane.Doe">Instagram</a>
<a href="https://www.instagram.com/jane.doe/">Instagram again</a>
<a rel="me noopener" href="https://twitter.com/JaneDoe">Twitter</a>
<a href="https://www.youtube.com/@JaneVlogs">YouTube (not selected)</a>
<a href="https://www.facebook.com/sharer/sharer.php?u=x">Share</a>
<a href="/blog">Blog</a><a href="mailto:jane@example.com">Mail</a>
</body></html>
"""


def _request(platforms=(Platform.INSTAGRAM, Platform.X), website="https://jane.example/"):
    return LookupRequest(subject_name="Jane Doe", usernames=(), website_url=website, platforms=frozenset(platforms))


def site(page=PAGE, robots=(404, ""), status=200, content_type="text/html; charset=utf-8"):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(robots[0], text=robots[1])
        return httpx.Response(status, text=page, headers={"content-type": content_type})

    return fetcher(handler)


def test_website_adapter_reports_linked_profiles_in_scope_only():
    result = get_adapter(Platform.WEBSITE).lookup(_request(), site(), get_settings())
    by_url = {p.ref.url: p for p in result.profiles}
    assert set(by_url) == {"https://www.instagram.com/jane.doe/", "https://x.com/janedoe"}
    x = by_url["https://x.com/janedoe"]
    assert x.evidence_type == "website_link" and x.source_url == "https://jane.example/"
    assert x.details["rel_me"] is True and 'rel="me"' in x.description
    assert by_url["https://www.instagram.com/jane.doe/"].details["rel_me"] is False
    assert any("1 link(s)" in n for n in result.notes)  # the YouTube link was ignored


def test_website_adapter_respects_robots_txt():
    blocked = site(robots=(200, "User-agent: ProfileFinderBot\nDisallow: /\n"))
    with pytest.raises(PermanentAdapterError) as exc:
        get_adapter(Platform.WEBSITE).lookup(_request(), blocked, get_settings())
    assert exc.value.code == "robots_disallowed"

    others_only = site(robots=(200, "User-agent: OtherBot\nDisallow: /\n"))
    assert get_adapter(Platform.WEBSITE).lookup(_request(), others_only, get_settings()).profiles

    unreachable = site(robots=(503, ""))
    with pytest.raises(PermanentAdapterError):
        get_adapter(Platform.WEBSITE).lookup(_request(), unreachable, get_settings())


def test_website_adapter_errors():
    adapter, settings = get_adapter(Platform.WEBSITE), get_settings()
    with pytest.raises(PermanentAdapterError, match="404"):
        adapter.lookup(_request(), site(status=404), settings)
    with pytest.raises(TransientAdapterError):
        adapter.lookup(_request(), site(status=503), settings)
    with pytest.raises(PermanentAdapterError, match="did not return a web page"):
        adapter.lookup(_request(), site(content_type="application/pdf"), settings)
    assert adapter.lookup(_request(website=None), site(), settings).profiles == []


def test_link_extraction_resolves_relative_and_base_href():
    links = extract_links(
        '<base href="https://other.example/x/"><a href="../me">a</a><a href="#top">b</a>', "https://a.example/"
    )
    assert [link.url for link in links] == ["https://other.example/me"]
