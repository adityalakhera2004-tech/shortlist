"""The single-container UI fallback must not change how /api behaves."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.static_site import mount_spa


def _client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("js")
    (tmp_path / "index.html").write_text("<div id=root></div>")
    app = FastAPI()

    @app.post("/api/screen")
    def screen() -> dict:
        return {}

    mount_spa(app, str(tmp_path))
    return TestClient(app)


def test_serves_ui_files_and_falls_back_to_index(tmp_path):
    client = _client(tmp_path)
    assert "root" in client.get("/").text
    assert "root" in client.get("/some/deep/link").text
    asset = client.get("/assets/app.js")
    assert asset.text == "js" and "immutable" in asset.headers["cache-control"]
    assert client.get("/assets/missing.js").status_code == 404
    assert "root" in client.get("/%2e%2e/%2e%2e/etc/passwd").text


def test_api_routes_are_untouched(tmp_path):
    client = _client(tmp_path)
    assert client.post("/api/screen").status_code == 200
    assert client.get("/api/screen").status_code == 405
    assert client.get("/api/nope").status_code == 404
