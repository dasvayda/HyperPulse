import httpx

from app.beta_smoke import PRIVATE_PAGES, check_beta
from app.ops_check import REQUIRED_STAGES


def test_beta_smoke_checks_public_and_protected_routes_without_mixing_credentials():
    def respond(request):
        assert request.method == "GET"
        path = request.url.path
        auth = request.headers.get("Authorization")
        token = request.headers.get("X-Beta-Api-Token")
        if request.url.host == "backend.test":
            assert auth is None
            if not token:
                return httpx.Response(401)
            assert token == "server-only"
        else:
            assert token is None
            if path == "/briefs":
                assert auth is None
                return httpx.Response(200, headers={"Content-Type": "text/html"},
                                      text="<h1>Hyperliquid market briefs</h1>")
            if not auth:
                return httpx.Response(401, headers={"WWW-Authenticate": 'Basic realm="Beta"'})
            assert auth == "Basic YmV0YTppbnZpdGVk"
        if path in PRIVATE_PAGES:
            return httpx.Response(200, headers={"Content-Type": "text/html"},
                                  text=f"<h1>{PRIVATE_PAGES[path]}</h1>")
        return httpx.Response(200, json={"stages": {stage: {} for stage in REQUIRED_STAGES}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = check_beta(client, "https://frontend.test", "https://backend.test", "invited", "server-only")
    assert len(result) == 14
    assert all(item["passed"] for item in result.values())


def test_beta_smoke_rejects_soft_error_and_incomplete_pipeline():
    def respond(request):
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"stages": {"collector": {}}})
        return httpx.Response(200, headers={"Content-Type": "text/html"}, text="Unavailable")

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = check_beta(client, "https://frontend.test", "https://backend.test", "invited", "server-only")
    assert all(not item["passed"] for item in result.values())
