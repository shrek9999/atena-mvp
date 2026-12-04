import pytest

from app import app


PREVIEW_ORIGINS = [
    "https://atena-ai-trener.pages.dev",
    "https://48c0a5d7.atena-ai-trener.pages.dev",
    "https://feat-c1-demo-registry-ui-202.atena-ai-trener.pages.dev",
]


@pytest.mark.parametrize("origin", PREVIEW_ORIGINS)
def test_top_level_health_allows_current_cloudflare_pages_preview_origins(origin):
    response = app.test_client().get("/health", headers={"Origin": origin})
    assert response.headers.get("Access-Control-Allow-Origin") == origin
    assert "Origin" in response.headers.get("Vary", "")


@pytest.mark.parametrize("origin", PREVIEW_ORIGINS)
def test_coach_blueprint_allows_current_cloudflare_pages_preview_origins(origin):
    response = app.test_client().options(
        "/coach/chat",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-Pilot-Token",
        },
    )
    assert response.headers.get("Access-Control-Allow-Origin") == origin
    assert "POST" in response.headers.get("Access-Control-Allow-Methods", "")


@pytest.mark.parametrize("origin", [
    "https://atena-ai-trener.pages.dev.evil.example",
    "https://evil-atena-ai-trener.pages.dev.example.org",
    "http://atena-ai-trener.pages.dev",
])
def test_untrusted_or_non_https_origins_are_not_reflected(origin):
    response = app.test_client().get("/health", headers={"Origin": origin})
    assert response.headers.get("Access-Control-Allow-Origin") is None
