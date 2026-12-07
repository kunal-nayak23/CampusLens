import os
from pathlib import Path

from tests.conftest import make_image


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert body["gemini_configured"] is False
    assert "image/png" in body["limits"]["allowed_mime_types"]
    assert "gemini_api_key" not in r.text.lower()


def test_unknown_route_uses_error_shape(client):
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_visual_qa_requires_question(client, png):
    r = client.post("/api/submissions", data={"module": "visual_qa"},
                    files=[("files", ("a.png", png, "image/png"))])
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "question_required"


def test_visual_qa_success_roundtrip(client, png):
    r = client.post("/api/submissions",
                    data={"module": "visual_qa", "note": "Where is the office?"},
                    files=[("files", ("../../evil name.png", png, "image/png"))])
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["status"] == "awaiting_ai" and item["result"] is None
    up = item["uploads"][0]
    assert up["width"] == 64 and up["height"] == 48
    assert "/" not in up["original_filename"]

    img = client.get(f"/api/uploads/{up['id']}/file")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"

    assert client.get(f"/api/history/{item['id']}").status_code == 200
    stats = client.get("/api/stats").json()
    assert stats["submissions"] >= 1 and stats["by_module"]["visual_qa"] >= 1

    assert client.delete(f"/api/history/{item['id']}").status_code == 204
    assert client.get(f"/api/history/{item['id']}").status_code == 404
    assert client.get(f"/api/uploads/{up['id']}/file").status_code == 404


def test_rejects_non_image_with_image_extension(client):
    r = client.post("/api/submissions", data={"module": "digest"},
                    files=[("files", ("fake.png", b"not an image at all", "image/png"))])
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_image"


def test_rejects_unsupported_format(client):
    gif = make_image("GIF")
    r = client.post("/api/submissions", data={"module": "digest"},
                    files=[("files", ("a.gif", gif, "image/gif"))])
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "unsupported_image_type"


def test_rejects_oversized_file(client):
    big = b"\x89PNG" + os.urandom(1024 * 1024 + 10)
    r = client.post("/api/submissions", data={"module": "digest"},
                    files=[("files", ("big.png", big, "image/png"))])
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "file_too_large"


def test_dot_connector_needs_two_images_and_keeps_labels(client, png):
    one = client.post("/api/submissions", data={"module": "dot_connector"},
                      files=[("files", ("a.png", png, "image/png"))])
    assert one.status_code == 422

    r = client.post(
        "/api/submissions",
        data={"module": "dot_connector", "labels": '["before","after"]',
              "options": '{"session_type":"maintenance"}'},
        files=[("files", ("a.png", png, "image/png")), ("files", ("b.jpg", make_image("JPEG"), "image/jpeg"))],
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert [u["label"] for u in body["uploads"]] == ["before", "after"]
    assert body["options"] == {"session_type": "maintenance"}


def test_bad_module_is_validation_error(client, png):
    r = client.post("/api/submissions", data={"module": "bogus"},
                    files=[("files", ("a.png", png, "image/png"))])
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_failed_validation_leaves_no_files(client, png):
    folder = Path(os.environ["UPLOAD_DIR"])
    before = len(list(folder.glob("*")))
    r = client.post("/api/submissions", data={"module": "dot_connector"},
                    files=[("files", ("a.png", png, "image/png")),
                           ("files", ("b.png", b"junk", "image/png"))])
    assert r.status_code == 422
    assert len(list(folder.glob("*"))) == before
