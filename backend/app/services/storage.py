"""Product images: Supabase Storage (public bucket) when SUPABASE_SERVICE_KEY is set, else local ./uploads."""
import os
import urllib.error
import urllib.request

from ..common import ApiError
from ..config import get_settings


def save_image(path: str, data: bytes, content_type: str) -> str:
    s = get_settings()
    if s.supabase_url and s.service_key:
        req = urllib.request.Request(f"{s.supabase_url}/storage/v1/object/{s.storage_bucket}/{path}", data=data, method="POST",
                                     headers={"Authorization": f"Bearer {s.service_key}", "apikey": s.service_key,
                                              "Content-Type": content_type, "x-upsert": "true"})
        try:
            urllib.request.urlopen(req, timeout=20).read()
        except urllib.error.URLError as e:
            raise ApiError(502, "storage_failed", f"Could not upload to Supabase Storage (does the public bucket '{s.storage_bucket}' exist?): {e}")
        return f"{s.supabase_url}/storage/v1/object/public/{s.storage_bucket}/{path}"
    full = os.path.join(s.upload_dir, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)
    return f"/uploads/{path}"
