import json
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def request(base, path, data=None, headers=None):
    req = Request(base + path, data=data, headers=headers or {})
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, response.headers
    except HTTPError as response:
        return response.code, response.headers


def verify(base):
    url = urlsplit(base)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost"} or url.path:
        raise ValueError("Use the base URL of a fresh, isolated loopback Compose stack.")
    homepage_status, homepage_headers = request(base, "/")
    assert homepage_status == 200
    assert "script-src 'self'" in homepage_headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in homepage_headers["Content-Security-Policy"]
    assert "unsafe-" not in homepage_headers["Content-Security-Policy"]
    assert homepage_headers["X-Content-Type-Options"] == "nosniff"
    assert homepage_headers["X-Frame-Options"] == "DENY"
    assert homepage_headers["Referrer-Policy"] == "no-referrer"
    assert "camera=()" in homepage_headers["Permissions-Policy"]
    assert "Strict-Transport-Security" not in homepage_headers
    for route in ("/api/docs", "/api/redoc", "/api/openapi.json"):
        status, headers = request(base, route)
        assert status == 404 and headers["Cache-Control"] == "no-store"
    status, headers = request(base, "/api/recommendations", b" " * 17000)
    assert status == 413 and headers["Cache-Control"] == "no-store"
    assert headers["X-Frame-Options"] == "DENY"
    payload = json.dumps({"health_goal": "balanced", "max_preparation_time_minutes": 30}).encode()

    def recommend(_):
        return request(base, "/api/recommendations", payload, {"Content-Type": "application/json"})[0]

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(recommend, range(4))) == [200] * 4

    def rejected_feedback(_):
        return request(base, "/api/feedback", b"{}", {"Content-Type": "application/json"})[0]

    with ThreadPoolExecutor(max_workers=16) as pool:
        statuses = list(pool.map(rejected_feedback, range(16)))
    assert 422 in statuses and 429 in statuses
    assert all(status in {422, 429} for status in statuses)
    print("Security headers, docs exposure, 413, concurrent recommendations and 429 verified.")


if __name__ == "__main__":
    verify(sys.argv[1])
