"""Ekstraksi fitur wajah yang dipakai BERSAMA oleh training dan inferensi di Raspberry Pi.

Jangan duplikasi fungsi ini di file lain. Dengan satu sumber kebenaran, preprocessing
di training dan di Pi dijamin identik (menghindari train/serve skew).
"""
from typing import Optional

import cv2
import numpy as np

from config import (
    FACE_MIN_NEIGHBORS,
    FACE_MIN_SIZE,
    FACE_RESIZE,
    FACE_SCALE_FACTOR,
)

FEATURE_MODES = ("pixel", "hog")

FACE_CASCADE = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

# HOG: window = ukuran wajah, block 16x16, stride 8, cell 8x8, 9 bin.
# Untuk 48x48 -> 5x5 blok x 4 cell x 9 bin = 900 dimensi.
if FACE_RESIZE[0] % 8 != 0 or FACE_RESIZE[1] % 8 != 0:
    raise ValueError("FACE_RESIZE harus kelipatan 8 agar kompatibel dengan HOG.")
_HOG = cv2.HOGDescriptor(FACE_RESIZE, (16, 16), (8, 8), (8, 8), 9)


def detect_face_gray(img_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Kembalikan ROI wajah terbesar (grayscale), atau None jika tidak ada wajah."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    faces = FACE_CASCADE.detectMultiScale(
        gray,
        scaleFactor=FACE_SCALE_FACTOR,
        minNeighbors=FACE_MIN_NEIGHBORS,
        minSize=FACE_MIN_SIZE,
    )
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return gray[y : y + h, x : x + w]


def preprocess_face(roi_gray: np.ndarray) -> np.ndarray:
    """Resize + histogram equalization. Output uint8 berukuran FACE_RESIZE."""
    resized = cv2.resize(roi_gray, FACE_RESIZE, interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(resized)


def compute_features(face_u8: np.ndarray, mode: str = "hog") -> np.ndarray:
    """Ubah wajah hasil preprocess_face menjadi vektor fitur float32."""
    if mode == "pixel":
        return (face_u8.astype(np.float32) / 255.0).flatten()
    if mode == "hog":
        return _HOG.compute(face_u8).flatten().astype(np.float32)
    raise ValueError(f"Mode fitur tidak dikenal: {mode}")


def extract_features(img_bgr: np.ndarray, mode: str = "hog") -> Optional[np.ndarray]:
    """Pipeline lengkap untuk inferensi: frame BGR -> vektor fitur (atau None jika tanpa wajah)."""
    roi = detect_face_gray(img_bgr)
    if roi is None:
        return None
    return compute_features(preprocess_face(roi), mode)