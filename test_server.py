import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.photo_dir_patch = patch.object(server, "PHOTO_DIR", Path(self.temp_dir.name))
        self.photo_dir_patch.start()
        self.client = server.app.test_client()

    def tearDown(self):
        self.photo_dir_patch.stop()
        self.temp_dir.cleanup()

    def post_upload(self, files, pin="correct-pin"):
        data = {
            "files": [
                (io.BytesIO(contents), filename)
                for filename, contents in files
            ]
        }
        return self.client.post(
            "/api/upload",
            data=data,
            headers={"X-Upload-Pin": pin},
            content_type="multipart/form-data",
        )

    def test_upload_page_is_linked_and_requires_pin_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            page = self.client.get("/upload")
            home = self.client.get("/")

        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Uploads are disabled", page.data)
        self.assertIn(b'href="/upload"', home.data)

        with patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}):
            enabled_page = self.client.get("/upload")
        self.assertNotIn(b"Uploads are disabled", enabled_page.data)
        self.assertIn(b'type="file" multiple', enabled_page.data)

    def test_upload_requires_configured_correct_pin(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.post_upload([("photo.jpg", b"image")])
            self.assertEqual(response.status_code, 503)

        with patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}):
            response = self.post_upload([("photo.jpg", b"image")], pin="wrong-pin")
            self.assertEqual(response.status_code, 401)

    def test_uploads_multiple_supported_files_and_avoids_overwrite(self):
        Path(server.PHOTO_DIR, "photo.jpg").write_bytes(b"existing")
        with patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}):
            response = self.post_upload([
                ("photo.jpg", b"new image"),
                ("clip.MP4", b"video"),
            ])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["uploaded"], ["photo_1.jpg", "clip.MP4"])
        self.assertEqual(Path(server.PHOTO_DIR, "photo.jpg").read_bytes(), b"existing")
        self.assertEqual(
            self.client.get("/api/media").get_json(),
            ["clip.MP4", "photo.jpg", "photo_1.jpg"],
        )

    def test_invalid_type_rejects_entire_batch(self):
        with patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}):
            response = self.post_upload([
                ("photo.jpg", b"image"),
                ("program.exe", b"not media"),
            ])

        self.assertEqual(response.status_code, 400)
        self.assertEqual(list(Path(server.PHOTO_DIR).iterdir()), [])

    def test_upload_rejects_files_over_configured_limits(self):
        with (
            patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}),
            patch.object(server, "MAX_FILE_BYTES", 4),
        ):
            response = self.post_upload([("large.jpg", b"12345")])
        self.assertEqual(response.status_code, 413)

        with (
            patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}),
            patch.object(server, "MAX_BATCH_BYTES", 7),
        ):
            response = self.post_upload([
                ("one.jpg", b"1234"),
                ("two.jpg", b"5678"),
            ])
        self.assertEqual(response.status_code, 413)

    def test_request_size_error_returns_json(self):
        with (
            patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}),
            patch.dict(server.app.config, {"MAX_CONTENT_LENGTH": 10}),
        ):
            response = self.post_upload([("photo.jpg", b"image data")])

        self.assertEqual(response.status_code, 413)
        self.assertIn("error", response.get_json())

    def test_sanitizes_uploaded_filename(self):
        with patch.dict(os.environ, {"UPLOAD_PIN": "correct-pin"}):
            response = self.post_upload([("../unsafe name.jpg", b"image")])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["uploaded"], ["unsafe_name.jpg"])


if __name__ == "__main__":
    unittest.main()
