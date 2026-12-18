from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file

from src.web.camera_service import CameraExpressionService
from src.web.session_store import SessionStore

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )

    store = SessionStore(base_dir=PROJECT_ROOT / "captures")

    use_picamera = os.getenv("USE_PICAMERA", "1").lower() in ("1", "true", "yes")
    enable_oled = os.getenv("ENABLE_OLED", "1").lower() in ("1", "true", "yes")
    feature_mode = os.getenv("FEATURE_MODE", "hog")
    model_path = Path(
        os.getenv("MODEL_PATH", str(PROJECT_ROOT / "models" / "ekspresi_model.joblib"))
    )

    camera_service = CameraExpressionService(
        model_path=model_path,
        feature_mode=feature_mode,
        use_picamera=use_picamera,
        enable_oled=enable_oled,
    )
    app.config["CAMERA_SERVICE"] = camera_service

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/api/health")
    def health() -> Any:
        return jsonify(
            {
                "status": "ok",
                "use_picamera": camera_service.use_picamera,
                "enable_oled": camera_service.enable_oled,
                "feature_mode": camera_service.feature_mode,
            }
        )

    @app.post("/api/session/start")
    def start_session() -> Any:
        payload = request.get_json(silent=True) or {}
        raw_count = payload.get("shot_count", 3)

        try:
            shot_count = int(raw_count)
            session = store.create_session(shot_count=shot_count)
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400

        return jsonify(session), 201

    @app.get("/api/session/<session_id>")
    def get_session(session_id: str) -> Any:
        try:
            session = store.get_session(session_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404

        return jsonify(session)

    @app.post("/api/session/<session_id>/countdown")
    def trigger_oled_countdown(session_id: str) -> Any:
        try:
            store.get_session(session_id)
            payload = request.get_json(silent=True) or {}
            seconds = int(payload.get("seconds", 3))
            seconds = max(1, min(seconds, 10))
            header = str(payload.get("header", "Siap-siap pose!"))
            camera_service.start_oled_countdown(seconds=seconds, header=header)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:
            return jsonify({"error": f"Gagal memulai countdown OLED: {exc}"}), 500

        return jsonify({"status": "ok", "seconds": seconds})

    @app.post("/api/session/<session_id>/oled/reset")
    def reset_oled_status(session_id: str) -> Any:
        try:
            store.get_session(session_id)
            camera_service.reset_oled_to_ready()
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:
            return jsonify({"error": f"Gagal mereset OLED: {exc}"}), 500

        return jsonify({"status": "ok"})

    @app.post("/api/session/<session_id>/capture")
    def capture_photo(session_id: str) -> Any:
        try:
            session = store.get_session(session_id)
            if len(session["photos"]) >= session["shot_count"]:
                return (
                    jsonify(
                        {
                            "error": "Sesi sudah mencapai batas jumlah foto",
                            "shot_count": session["shot_count"],
                        }
                    ),
                    409,
                )

            result = camera_service.capture_and_classify()
            photo_info = store.add_photo(
                session_id=session_id,
                jpeg_bytes=result["jpeg_bytes"],
                expression=result["expression"],
                face_detected=result["face_detected"],
            )
            updated_session = store.get_session(session_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 409
        except Exception as exc:
            return jsonify({"error": f"Gagal mengambil foto: {exc}"}), 500

        return jsonify(
            {
                "photo": photo_info,
                "captured_count": len(updated_session["photos"]),
                "shot_count": updated_session["shot_count"],
                "completed": len(updated_session["photos"]) >= updated_session["shot_count"],
            }
        )

    @app.get("/api/session/<session_id>/photos/<filename>")
    def get_photo(session_id: str, filename: str) -> Any:
        try:
            photo_path = store.get_photo_path(session_id, filename)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except FileNotFoundError:
            return jsonify({"error": "Foto tidak ditemukan"}), 404

        return send_file(photo_path, mimetype="image/jpeg")

    @app.get("/api/session/<session_id>/download")
    def download_session_zip(session_id: str) -> Any:
        try:
            session = store.get_session(session_id)
            if not session["photos"]:
                return jsonify({"error": "Belum ada foto di sesi ini"}), 400
            zip_path = store.build_zip(session_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404

        return send_file(
            zip_path,
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"photobooth_{session_id}.zip",
        )

    return app


if __name__ == "__main__":
    flask_app = create_app()
    # Jalankan dari root repo: python3 -m src.web.app
    # Saat uji di PC non-Pi: USE_PICAMERA=0 ENABLE_OLED=0 python3 -m src.web.app
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    try:
        flask_app.run(host=host, port=port, debug=False, threaded=True)
    finally:
        cam: CameraExpressionService | None = flask_app.config.get("CAMERA_SERVICE")
        if cam is not None:
            cam.close()
