import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import api_docs_urls, app


@pytest.mark.parametrize("path", ["/api/docs", "/api/openapi.json"])
def test_api_documentation_is_not_published_by_default(path):
    assert TestClient(app).get(path).status_code == 404


@pytest.mark.parametrize("path", ["/api/docs", "/api/openapi.json"])
def test_api_documentation_can_be_enabled_for_development(monkeypatch, path):
    monkeypatch.setenv("API_DOCS_ENABLED", "true")
    client = TestClient(FastAPI(redoc_url=None, **api_docs_urls()))

    assert client.get(path).status_code == 200
