from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.static_files import RevalidatedStaticFiles


def _client(tmp_path: Path) -> TestClient:
    (tmp_path / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (tmp_path / "main-ABCDEFGH.js").write_text("console.log(1)", encoding="utf-8")
    app = FastAPI()
    app.mount("/", RevalidatedStaticFiles(directory=tmp_path, html=True), name="frontend")
    return TestClient(app)


def test_index_and_assets_must_be_revalidated(tmp_path: Path):
    client = _client(tmp_path)
    for path in ("/", "/index.html", "/main-ABCDEFGH.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache", path


def test_unchanged_file_is_answered_with_304_not_resent(tmp_path: Path):
    client = _client(tmp_path)
    etag = client.get("/").headers["etag"]

    response = client.get("/", headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.headers["cache-control"] == "no-cache"
