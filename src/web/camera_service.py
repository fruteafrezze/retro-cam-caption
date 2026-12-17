from __future__ import annotations

import threading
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


class CameraExpressionService:
    def __init__(
        self,
        model_path: Path | str = "models/ekspresi_model.joblib",
        feature_mode: str = "hog",
        use_picamera: bool = True,
        fallback_webcam_index: int = 0,
    ) -> None:
        self.model_path = Path(model_path)
        self.feature_mode = feature_mode
        self.use_picamera = use_picamera and (Picamera2 is not None)
        self.fallback_webcam_index = fallback_webcam_index

        self._lock = threading.Lock()
        self._model = joblib.load(self.model_path)
        self._picam: Any = None

        if self.use_picamera:
            self._init_picamera()

    def _init_picamera(self) -> None:
        picam = Picamera2()
        config = picam.create_still_configuration(
            main={"size": (640, 480), "format": "RGB888"}
        )
        picam.configure(config)
        picam.start()
        self._picam = picam

    def _capture_frame_bgr(self) -> np.ndarray:
        if self.use_picamera and self._picam is not None:
            rgb = self._picam.capture_array()
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        # Fallback untuk pengujian non-Pi (webcam lokal atau dummy frame)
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
        features = extract_features(frame_bgr, mode=self.feature_mode)
        if features is None:
            return "neutral", False

        arr = np.asarray(features, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)

        pred = self._model.predict(arr)[0]
        label = str(pred)
        if label not in ("happy", "sad", "neutral"):
            label = "neutral"
        return label, True

    def capture_and_classify(self) -> dict[str, Any]:
        with self._lock:
            frame_bgr = self._capture_frame_bgr()
            expression, face_detected = self.predict_expression(frame_bgr)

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
        with self._lock:
            if self._picam is not None:
                self._picam.stop()
                self._picam = None