from __future__ import annotations

import json
import uuid
import zipfile
from pathlib import Path
from typing import Any


class SessionStore:
    def __init__(self, base_dir: Path | str = "captures") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _session_dir(self, session_id: str) -> Path:
        # Cegah path traversal sederhana
        safe_id = Path(session_id).name
        if safe_id != session_id or not safe_id:
            raise ValueError("Invalid session_id")
        return self.base_dir / safe_id

    def _meta_path(self, session_id: str) -> Path:
        return self._session_dir(session_id) / "session.json"

    def create_session(self, shot_count: int) -> dict[str, Any]:
        if shot_count not in (2, 3, 5):
            raise ValueError("shot_count must be 2, 3, or 5")

        session_id = uuid.uuid4().hex[:10]
        s_dir = self._session_dir(session_id)
        s_dir.mkdir(parents=True, exist_ok=True)

        data: dict[str, Any] = {
            "session_id": session_id,
            "shot_count": shot_count,
            "photos": [],
        }
        self._save_meta(session_id, data)
        return data

    def get_session(self, session_id: str) -> dict[str, Any]:
        meta_file = self._meta_path(session_id)
        if not meta_file.exists():
            raise KeyError(f"Session '{session_id}' not found")
        return json.loads(meta_file.read_text(encoding="utf-8"))

    def _save_meta(self, session_id: str, data: dict[str, Any]) -> None:
        self._meta_path(session_id).write_text(
            json.dumps(data, indent=2), encoding="utf-8"
        )

    def add_photo(
        self,
        session_id: str,
        jpeg_bytes: bytes,
        expression: str,
        face_detected: bool,
    ) -> dict[str, Any]:
        session = self.get_session(session_id)
        idx = len(session["photos"]) + 1
        if idx > session["shot_count"]:
            raise RuntimeError("Session shot limit already reached")

        filename = f"shot_{idx:02d}.jpg"
        photo_path = self._session_dir(session_id) / filename
        photo_path.write_bytes(jpeg_bytes)

        photo_info = {
            "photo_id": f"p_{idx:02d}",
            "index": idx,
            "filename": filename,
            "url": f"/api/session/{session_id}/photos/{filename}",
            "expression": expression,
            "face_detected": face_detected,
        }
        session["photos"].append(photo_info)
        self._save_meta(session_id, session)
        return photo_info

    def get_photo_path(self, session_id: str, filename: str) -> Path:
        safe_name = Path(filename).name
        if safe_name != filename:
            raise ValueError("Invalid filename")
        path = self._session_dir(session_id) / safe_name
        if not path.exists() or not path.is_file():
            raise FileNotFoundError("Photo not found")
        return path

    def build_zip(self, session_id: str) -> Path:
        session = self.get_session(session_id)
        s_dir = self._session_dir(session_id)
        zip_path = s_dir / f"photobooth_{session_id}.zip"

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for photo in session["photos"]:
                p_file = s_dir / photo["filename"]
                if p_file.exists():
                    zf.write(p_file, arcname=photo["filename"])

        return zip_path