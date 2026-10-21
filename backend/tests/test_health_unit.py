from fastapi.testclient import TestClient


def test_requests_with_a_foreign_host_header_are_rejected(client: TestClient):
    assert client.get("/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/health").status_code == 200
