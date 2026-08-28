from __future__ import annotations

from fastapi.testclient import TestClient

from bvr_star.api.app import app

client = TestClient(app)
publisher_client = "ca-pub-2100700667453616"
amp_auto_ads_script = "https://cdn.ampproject.org/v0/amp-auto-ads-0.1.js"


def test_public_html_pages_load_adsense_once() -> None:
    for path in ("/", "/privacy"):
        response = client.get(path)

        assert response.status_code == 200
        assert response.text.count("pagead2.googlesyndication.com/pagead/js/adsbygoogle.js") == 1
        assert response.text.count(publisher_client) == 1
        assert 'crossorigin="anonymous"' in response.text


def test_ads_txt_authorizes_google_adsense_publisher() -> None:
    response = client.get("/ads.txt")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == "google.com, pub-2100700667453616, DIRECT, f08c47fec0942fa0\n"


def test_amp_page_loads_amp_auto_ads_as_first_body_element() -> None:
    response = client.get("/amp")

    assert response.status_code == 200
    assert '<html amp lang="zh-Hant-TW">' in response.text
    assert response.text.count(amp_auto_ads_script) == 1
    assert response.text.count('<amp-auto-ads type="adsense"') == 1
    assert response.text.count('data-ad-client="ca-pub-2100700667453616"') == 1
    assert response.text.index("<amp-auto-ads") < response.text.index('<header class="site-header">')
    assert '<link rel="canonical" href="https://bvr-star.onrender.com/">' in response.text


def test_standard_home_discovers_amp_counterpart() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert '<link rel="amphtml" href="https://bvr-star.onrender.com/amp">' in response.text
