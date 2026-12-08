import hmac
import os
import shutil
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

app = Flask(__name__)
PHOTO_DIR = Path(__file__).resolve().parent / "photos"
IMAGE_EXTENSIONS = {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4"}
ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
MAX_FILE_BYTES = 500 * 1024 * 1024
MAX_BATCH_BYTES = 2 * 1024 * 1024 * 1024
REQUEST_OVERHEAD_BYTES = 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_BATCH_BYTES + REQUEST_OVERHEAD_BYTES


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload")
def upload_page():
    return render_template("upload.html", upload_enabled=bool(os.environ.get("UPLOAD_PIN")))


@app.route("/api/media")
def list_media():
    media = sorted(
        (
            path.name
            for path in PHOTO_DIR.iterdir()
            if path.is_file()
            and path.suffix.lower() in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
        ),
        key=str.casefold,
    )
    return jsonify(media)


def available_filename(filename, reserved):
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    candidate = filename
    counter = 1
    while candidate.casefold() in reserved or (PHOTO_DIR / candidate).exists():
        candidate = f"{stem}_{counter}{suffix}"
        counter += 1
    reserved.add(candidate.casefold())
    return candidate


@app.route("/api/upload", methods=["POST"])
def upload_media():
    configured_pin = os.environ.get("UPLOAD_PIN", "")
    if not configured_pin:
        return jsonify(error="Uploads are disabled until UPLOAD_PIN is configured."), 503
    if not hmac.compare_digest(request.headers.get("X-Upload-Pin", ""), configured_pin):
        return jsonify(error="The upload PIN is incorrect."), 401

    uploads = request.files.getlist("files")
    if not uploads or any(not upload.filename for upload in uploads):
        return jsonify(error="Choose at least one file to upload."), 400

    validated_uploads = []
    batch_size = 0
    for upload in uploads:
        filename = secure_filename(upload.filename)
        if not filename or Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
            return jsonify(error=f"{upload.filename} is not a supported photo or MP4 file."), 400

        try:
            upload.stream.seek(0, os.SEEK_END)
            file_size = upload.stream.tell()
            upload.stream.seek(0)
        except (OSError, AttributeError):
            return jsonify(error=f"Could not read {filename}."), 400

        if file_size > MAX_FILE_BYTES:
            return jsonify(error=f"{filename} exceeds the 500 MB per-file limit."), 413
        batch_size += file_size
        if batch_size > MAX_BATCH_BYTES:
            return jsonify(error="The combined upload exceeds the 2 GB batch limit."), 413
        validated_uploads.append((upload, filename))

    saved_paths = []
    reserved_names = set()
    try:
        for upload, filename in validated_uploads:
            while True:
                target_name = available_filename(filename, reserved_names)
                target = PHOTO_DIR / target_name
                opened = False
                try:
                    with target.open("xb") as destination:
                        opened = True
                        shutil.copyfileobj(upload.stream, destination)
                except FileExistsError:
                    reserved_names.discard(target_name.casefold())
                    continue
                except OSError:
                    if opened:
                        target.unlink(missing_ok=True)
                    raise
                saved_paths.append(target)
                break
    except OSError:
        for path in saved_paths:
            path.unlink(missing_ok=True)
        app.logger.exception("Unable to save uploaded media")
        return jsonify(error="Could not save the upload. Check the server's storage and permissions."), 500

    return jsonify(uploaded=[path.name for path in saved_paths]), 201


@app.errorhandler(RequestEntityTooLarge)
def handle_request_too_large(_error):
    return jsonify(error="The upload request exceeds the 2 GB limit."), 413


@app.route("/photos/<path:filename>")
def serve_photo(filename):
    return send_from_directory(PHOTO_DIR, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)