from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app
from app.pipeline import Pipeline
from app.schemas import Line


class TestOCR:
    name = "Test OCR"

    def extract(self, image):
        return [Line("Patient name: Alex Morgan", 0.99, [[0, 0], [199, 0], [199, 30], [0, 30]])]


def png():
    buf = BytesIO()
    Image.new("RGB", (200, 60), "white").save(buf, "PNG")
    return buf.getvalue()


def test_batch_partial_success_and_no_cache(detector):
    pipeline = Pipeline(TestOCR(), detector, Settings())
    with TestClient(create_app(pipeline)) as client:
        response = client.post(
            "/api/process",
            files=[
                ("files", ("../../patient.png", png(), "image/png")),
                ("files", ("broken.png", b"bad", "image/png")),
            ],
        )
        assert response.status_code == 200
        first, second = response.json()["documents"]
        assert first["masked_image_base64"]
        assert first["filename"] == "patient.png"
        assert "Alex Morgan" not in first["masked_text"]
        assert second["status"] == "error" and second["masked_image_base64"] is None
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/api/health").json()["status"] == "ready"


def test_upload_validation(detector):
    settings = Settings(max_files=2, max_request_bytes=4096)
    with TestClient(create_app(Pipeline(TestOCR(), detector, settings), settings)) as client:
        assert client.post("/api/process", json={}).status_code == 415
        assert client.post("/api/process", files={"wrong": ("a.png", png())}).status_code == 422
        assert (
            client.post("/api/process", files=[("files", ("a.png", png()))] * 3).status_code == 400
        )
        assert client.post("/api/process", content=b"a" * 5000).status_code == 413
        body = (
            b'--test\r\nContent-Disposition: form-data; name="files"; '
            b'filename="a.png"\r\nContent-Type: image/png\r\n\r\n'
            + b"a" * 5000
            + b"\r\n--test--\r\n"
        )
        chunks = iter([body[:3000], body[3000:]])
        assert (
            client.post(
                "/api/process",
                content=chunks,
                headers={"content-type": "multipart/form-data; boundary=test"},
            ).status_code
            == 413
        )
