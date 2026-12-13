"""Check the deployed Closed Beta's HTTP access, pages and API without sending alerts."""
import argparse
import base64
import json
import os
from urllib.parse import urlsplit

import httpx

from app.ops_check import REQUIRED_STAGES, origin

PRIVATE_PAGES = {
    "/": "Dashboard",
    "/alerts": "Telegram Alerts",
    "/insights": "Live Market Read",
    "/liquidations": "Liquidation Radar",
    "/performance": "Paper Portfolio",
}


def check_beta(client, frontend, backend, password, token):
    basic = base64.b64encode(f"beta:{password}".encode()).decode()
    browser_auth = {"Authorization": f"Basic {basic}"}
    service_auth = {"X-Beta-Api-Token": token}
    result = {}

    def check(name, url, expected, headers=None, valid=lambda _: True):
        try:
            response = client.get(url, headers=headers)
            result[name] = {"http_status": response.status_code,
                            "passed": response.status_code == expected and bool(valid(response))}
        except (httpx.HTTPError, ValueError):
            result[name] = {"passed": False, "error": "unavailable_or_invalid_response"}

    def has_page(response, title):
        return "text/html" in response.headers.get("content-type", "") and title in response.text

    def has_pipeline(response):
        payload = response.json()
        stages = payload.get("stages") if isinstance(payload, dict) else None
        return isinstance(stages, dict) and REQUIRED_STAGES.issubset(stages)

    for path, title in PRIVATE_PAGES.items():
        check(f"private {path}", frontend + path, 401,
              valid=lambda response: response.headers.get("www-authenticate", "").startswith("Basic "))
        check(f"page {path}", frontend + path, 200, browser_auth,
              valid=lambda response: has_page(response, title))
    check("public /briefs", frontend + "/briefs", 200,
          valid=lambda response: has_page(response, "Hyperliquid market briefs"))
    check("frontend pipeline", frontend + "/api/pipeline/status", 200, browser_auth, has_pipeline)
    pipeline = backend + "/api/v2/pipeline/status"
    check("private backend", pipeline, 401)
    check("backend pipeline", pipeline, 200, service_auth, has_pipeline)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=origin, required=True)
    parser.add_argument("--backend", type=origin, required=True)
    args = parser.parse_args()
    if any(urlsplit(value).scheme != "https" and urlsplit(value).hostname not in {"localhost", "127.0.0.1", "::1"}
           for value in (args.frontend, args.backend)):
        parser.error("HTTPS is required for remote credentials")
    password = os.environ.get("BETA_ACCESS_PASSWORD")
    token = os.environ.get("BETA_API_TOKEN")
    if not password or not token:
        parser.error("Set BETA_ACCESS_PASSWORD and BETA_API_TOKEN in the environment")
    with httpx.Client(timeout=25, follow_redirects=False, trust_env=False,
                      headers={"User-Agent": "HyperPulse-beta-smoke/1.0"}) as client:
        results = check_beta(client, args.frontend, args.backend, password, token)
    print(json.dumps(results, indent=2))
    return int(not all(item["passed"] for item in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
