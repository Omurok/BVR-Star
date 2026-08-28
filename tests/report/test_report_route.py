from __future__ import annotations

from fastapi.testclient import TestClient

from bvr_star.api.app import app

client = TestClient(app)


def test_personal_report_is_served_as_self_contained_html() -> None:
    response = client.get("/report")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-store"
    assert "看懂你的內在運作方式" in response.text
    assert '<span>回首頁</span>' in response.text
    assert "__REPORT_" not in response.text
    assert "pagead2.googlesyndication.com" not in response.text
