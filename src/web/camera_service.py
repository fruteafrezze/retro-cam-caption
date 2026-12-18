from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np

from src.features import extract_features

try:
    from picamera2 import Picamera2  # type: ignore
except ImportError:
    Picamera2 = None  # type: ignore

try:
    from src.oled_ui import OledUI
except Exception:
    OledUI = None  # type: ignore


CAPTION_MAP = {
    "happy": "it's fun!",
    "sad": "why so sad?",
    "neutral": "act cool!",
}


class CameraExpressionService:
    def __init__(
        self,
        model_path: Path | str = "models/ekspresi_model.joblib",
        feature_mode: str = "hog",
        use_picamera: bool = True,
        fallback_webcam_index: int = 0,
        enable_oled: bool = True,
        warmup_seconds: float = 1.5,
    ) -> None:
        self.model_path = Path(model_path)
        self.feature_mode = feature_mode
        self.use_picamera = use_picamera and (Picamera2 is not None)
        self.fallback_webcam_index = fallback_webcam_index
        self.enable_oled = enable_oled
        self.warmup_seconds = warmup_seconds

        self._lock = threading.Lock()
        self._oled_lock = threading.Lock()
        self._oled_cancel = threading.Event()
        self._face_resize: Any = None
        self._model = self._load_model(self.model_path)
        self._picam: Any = None
        self._oled: Any = None

        if self.use_picamera:
            self._init_picamera()

        if self.enable_oled and OledUI is not None:
            self._init_oled()

    def _load_model(self, path: Path) -> Any:
        loaded = joblib.load(path)
        if isinstance(loaded, dict):
            self._face_resize = loaded.get("face_resize")
            model = (
                loaded.get("model")
                or loaded.get("classifier")
                or loaded.get("estimator")
            )
            if model is None:
                raise ValueError(
                    f"Bundle model dict tidak memiliki key model yang dikenali: {list(loaded.keys())}"
                )
            return model
        return loaded

    def _init_picamera(self) -> None:
        picam = Picamera2()
        config = picam.create_still_configuration(
            main={"size": (640, 480), "format": "RGB888"}
        )
        picam.configure(config)
        picam.start()
        if self.warmup_seconds > 0:
            time.sleep(self.warmup_seconds)
        self._picam = picam

    def _init_oled(self) -> None:
        try:
            self._oled = OledUI()
            with self._oled_lock:
                self._oled.show_message("RETRO CAM WEB", "Ready to snap!")
        except Exception as exc:
            print(f"[WARN] OLED tidak aktif/terdeteksi: {exc}")
            self._oled = None

    def _run_oled_countdown(
        self, seconds: int, header: str, cancel_event: threading.Event
    ) -> None:
        if self._oled is None:
            return
        try:
            for sisa in range(seconds, 0, -1):
                if cancel_event.is_set():
                    return
                with self._oled_lock:
                    if cancel_event.is_set():
                        return
                    self._oled.show_message(header, f"       {sisa}")
                if cancel_event.wait(timeout=1.0):
                    return

            if not cancel_event.is_set():
                with self._oled_lock:
                    if not cancel_event.is_set():
                        self._oled.show_message("SNAP!", "Ambil foto...")
        except Exception as exc:
            print(f"[WARN] Gagal menampilkan countdown OLED: {exc}")

    def start_oled_countdown(
        self, seconds: int = 3, header: str = "Siap-siap pose!"
    ) -> None:
        self._oled_cancel.set()
        new_event = threading.Event()
        self._oled_cancel = new_event
        threading.Thread(
            target=self._run_oled_countdown,
            args=(seconds, header, new_event),
            daemon=True,
        ).start()

    def reset_oled_to_ready(self) -> None:
        # Hentikan countdown yang mungkin masih berjalan, lalu kembalikan layar ke status siap
        self._oled_cancel.set()
        if self._oled is None:
            return
        try:
            with self._oled_lock:
                self._oled.show_message("RETRO CAM WEB", "Ready to snap!")
        except Exception as exc:
            print(f"[WARN] Gagal mereset tampilan OLED: {exc}")

    def _capture_frame_bgr(self) -> np.ndarray:
        if self.use_picamera and self._picam is not None:
            rgb = self._picam.capture_array()
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        cap = cv2.VideoCapture(self.fallback_webcam_index)
        if cap.isOpened():
            ok, frame = cap.read()
            cap.release()
            if ok and frame is not None:
                return cv2.resize(frame, (640, 480))

        dummy = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(
            dummy,
            "NO CAMERA - TEST FRAME",
            (110, 240),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (255, 255, 255),
            2,
        )
        return dummy

    def predict_expression(self, frame_bgr: np.ndarray) -> tuple[str, bool]:
        try:
            features = extract_features(
                frame_bgr, mode=self.feature_mode, target_size=self._face_resize
            )
        except TypeError:
            features = extract_features(frame_bgr, mode=self.feature_mode)

        if features is None:
            return "neutral", False

        arr = np.asarray(features, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)

        pred = self._model.predict(arr)[0]
        label = str(pred).lower().strip()
        if label not in ("happy", "sad", "neutral"):
            label = "neutral"
        return label, True

    def _update_oled_photo(self, frame_bgr: np.ndarray, expression: str) -> None:
        if self._oled is None:
            return
        try:
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            caption = CAPTION_MAP.get(expression, "act cool!")
            with self._oled_lock:
                self._oled.show_photo_with_caption(
                    frame_rgb, caption=caption, prefix=f"[{expression[:3].upper()}]"
                )
        except Exception as exc:
            print(f"[WARN] Gagal menampilkan ke OLED: {exc}")

    def capture_and_classify(self) -> dict[str, Any]:
        with self._lock:
            # Hentikan countdown OLED yang berjalan agar tidak menimpa hasil foto
            self._oled_cancel.set()

            frame_bgr = self._capture_frame_bgr()
            expression, face_detected = self.predict_expression(frame_bgr)
            self._update_oled_photo(frame_bgr, expression)

            ok, encoded = cv2.imencode(
                ".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90]
            )
            if not ok:
                raise RuntimeError("Failed to encode captured frame as JPEG")

            return {
                "jpeg_bytes": encoded.tobytes(),
                "expression": expression,
                "face_detected": face_detected,
            }

    def close(self) -> None:
        self._oled_cancel.set()
        with self._lock:
            if self._picam is not None:
                self._picam.stop()
                self._picam = None
            if self._oled is not None:
                with self._oled_lock:
                    try:
                        self._oled.clear()
                    except Exception:
                        pass
                self._oled = None
