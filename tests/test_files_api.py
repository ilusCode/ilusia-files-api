from uuid import UUID

from tests.conftest import JPEG, PNG


def upload(client, data: bytes, content_type: str):
    return client.post("/api/files", content=data, headers={"Content-Type": content_type})


def test_saves_a_photo_and_gives_it_back(client):
    created = upload(client, PNG, "image/png")
    assert created.status_code == 201
    file_id = created.json()["id"]
    assert str(UUID(file_id)) == file_id

    photo = client.get(f"/api/files/{file_id}")
    assert photo.status_code == 200
    assert photo.content == PNG
    assert photo.headers["content-type"] == "image/png"
    assert photo.headers["cache-control"] == "private, max-age=31536000, immutable"
    assert photo.headers["x-content-type-options"] == "nosniff"


def test_accepts_the_type_with_parameters(client):
    assert upload(client, JPEG, "image/jpeg; charset=binary").status_code == 201


def test_refuses_what_is_not_an_accepted_image(client):
    for content_type in ("application/json", "image/svg+xml", ""):
        answer = upload(client, PNG, content_type)
        assert answer.status_code == 400
        assert answer.json() == {"error": "The content type is not valid."}


def test_refuses_content_that_is_not_the_declared_type(client, repository):
    answer = upload(client, b"<script>alert(1)</script>", "image/png")
    assert answer.status_code == 400
    assert answer.json() == {"error": "The content is not that type of image."}
    assert repository.files == {}


def test_refuses_what_is_too_large(client, repository):
    answer = upload(client, PNG + b"\x00" * 2000, "image/png")
    assert answer.status_code == 413
    assert answer.json() == {"error": "The content is too large."}
    assert repository.files == {}


def test_says_when_a_photo_does_not_exist(client):
    for file_id in ("6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11", "not-an-id", "..%2F..%2Fetc"):
        answer = client.get(f"/api/files/{file_id}")
        assert answer.status_code == 404
        assert answer.json() == {"error": "Not found."}


def test_only_answers_to_its_own_names(client):
    answer = client.get("/health", headers={"Host": "evil.example"})
    assert answer.status_code == 400


def test_reports_its_health(client, repository):
    assert client.get("/health").json() == {"status": "ok"}
    repository.reachable = False
    answer = client.get("/health")
    assert answer.status_code == 503
    assert answer.json() == {"error": "The database could not be used."}


def test_has_no_public_documentation(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
