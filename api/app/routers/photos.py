import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from ..auth import Conn, CurrentUser
from ..config import get_settings

router = APIRouter(tags=["photos"])
ALLOWED = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_BYTES = 5 * 1024 * 1024


def _store(data: bytes, name: str, content_type: str) -> str:
    s = get_settings()
    if s.storage_mode == "gcs":
        from google.cloud import storage  # imported only when used

        blob = storage.Client().bucket(s.gcs_bucket).blob(f"listings/{name}")
        blob.upload_from_string(data, content_type=content_type)
        return f"https://storage.googleapis.com/{s.gcs_bucket}/listings/{name}"
    folder = Path(s.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return f"uploads/{name}"


@router.post("/listings/{listing_id}/photos", status_code=201)
async def upload_photo(listing_id: str, file: UploadFile, conn: Conn, user: CurrentUser):
    row = conn.execute("select owner_id from listings where id = %s", (listing_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Listing not found")
    if str(row["owner_id"]) != str(user["id"]):
        raise HTTPException(403, "Not your listing")
    count = conn.execute("select count(*) as n from listing_photos where listing_id = %s", (listing_id,)).fetchone()["n"]
    if count >= get_settings().max_photos:
        raise HTTPException(400, f"Up to {get_settings().max_photos} photos per listing")
    if file.content_type not in ALLOWED:
        raise HTTPException(400, "Use a JPG, PNG or WebP photo")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "Photo must be under 5 MB")
    path = _store(data, f"{listing_id}-{uuid.uuid4().hex[:8]}.{ALLOWED[file.content_type]}", file.content_type)
    conn.execute(
        "insert into listing_photos (listing_id, path, position) values (%s, %s, %s)", (listing_id, path, count)
    )
    return {"path": path}
