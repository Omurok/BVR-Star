from __future__ import annotations

from fastapi import Request

from bvr_star.api.app import _rate_policy


def make_request(headers: list[tuple[bytes, bytes]] | None = None) -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/v1/charts/calculate",
            "headers": headers or [],
            "client": ("203.0.113.7", 12345),
        }
    )


def test_public_requests_keep_public_ip_bucket(monkeypatch) -> None:
    monkeypatch.setenv("BVR_SERVICE_KEY", "private-service-key")
    monkeypatch.setenv("BVR_CHART_RATE", "31")

    subject, limit = _rate_policy(make_request(), "chart")

    assert subject == "public:203.0.113.7"
    assert limit == 31


def test_wrong_service_key_does_not_gain_priority(monkeypatch) -> None:
    monkeypatch.setenv("BVR_SERVICE_KEY", "private-service-key")

    subject, limit = _rate_policy(
        make_request([(b"x-bvr-service-key", b"wrong-key")]),
        "chart",
    )

    assert subject.startswith("public:")
    assert limit == 30


def test_matching_service_key_uses_isolated_limit(monkeypatch) -> None:
    monkeypatch.setenv("BVR_SERVICE_KEY", "private-service-key")
    monkeypatch.setenv("BVR_SERVICE_CHART_RATE", "144")

    subject, limit = _rate_policy(
        make_request([(b"x-bvr-service-key", b"private-service-key")]),
        "chart",
    )

    assert subject == "trusted-service"
    assert limit == 144
