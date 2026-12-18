"""Training & evaluasi model ekspresi wajah (happy / sad / neutral).

Alur:
1. Muat dataset, deteksi wajah (gambar tanpa wajah di-SKIP dan dilaporkan).
2. Bandingkan konfigurasi (fitur pixel vs HOG, beberapa nilai C) dengan
   Stratified K-Fold CV (acak) dan Group K-Fold CV (per sesi, lebih ketat).
3. Laporan detail (confusion matrix, classification report) dari prediksi CV.
4. Latih model final pada SEMUA data, simpan beserta metadata.

Augmentasi (flip horizontal) hanya diterapkan pada data train di tiap fold.
"""
import sys
from pathlib import Path

import cv2
import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import (
    CLASSES,
    DATASET_DIR,
    FACE_RESIZE,
    MODEL_PATH,
    PHOTOS_PER_SESSION,
    RANDOM_STATE,
)
from features import FEATURE_MODES, compute_features, detect_face_gray, preprocess_face

# ---------------- Pengaturan eksperimen ----------------
N_SPLITS = 5            # jumlah fold untuk Stratified K-Fold
C_GRID = (0.01, 0.1, 1.0)
AUGMENT_FLIP = True     # flip horizontal, hanya pada data train
IMG_EXT = {".jpg", ".jpeg", ".png"}
# --------------------------------------------------------


def load_faces(base_dir: Path = DATASET_DIR):
    """Muat gambar, kembalikan wajah ter-preprocess (uint8), label, grup sesi, dan daftar yang di-skip.

    Grup sesi adalah PERKIRAAN: file diurutkan per nama, lalu tiap PHOTOS_PER_SESSION
    file berurutan dianggap satu sesi pengambilan (sesuai collect_data.py).
    Ini valid jika nama file mengandung timestamp / nomor urut.
    """
    faces, labels, groups, skipped = [], [], [], []
    per_class_total = {}

    for label in CLASSES:
        class_dir = base_dir / label
        if not class_dir.exists():
            print(f"[WARN] Folder tidak ditemukan: {class_dir}")
            continue
        files = sorted(p for p in class_dir.iterdir() if p.suffix.lower() in IMG_EXT)
        per_class_total[label] = len(files)

        for idx, path in enumerate(files):
            img = cv2.imread(str(path))
            if img is None:
                skipped.append((label, path.name, "gagal dibaca"))
                continue
            roi = detect_face_gray(img)
            if roi is None:
                skipped.append((label, path.name, "wajah tidak terdeteksi"))
                continue
            faces.append(preprocess_face(roi))
            labels.append(label)
            groups.append(f"{label}_{idx // PHOTOS_PER_SESSION}")

    return np.array(faces), np.array(labels), np.array(groups), skipped, per_class_total


def build_pipeline(C: float) -> Pipeline:
    return Pipeline([
        ("scaler", StandardScaler()),
        ("classifier", LogisticRegression(C=C, max_iter=2000)),
    ])


def make_xy(faces: np.ndarray, labels: np.ndarray, mode: str, augment: bool):
    """Bangun matriks fitur; jika augment, tambahkan versi flip horizontal."""
    X = [compute_features(f, mode) for f in faces]
    y = list(labels)
    if augment:
        X += [compute_features(cv2.flip(f, 1), mode) for f in faces]
        y += list(labels)
    return np.array(X), np.array(y)


def cross_validate(faces, y, splits, mode: str, C: float):
    """CV manual agar augmentasi hanya menyentuh data train. Return (skor per fold, prediksi semua sampel)."""
    y_pred = np.empty(len(y), dtype=y.dtype)
    fold_acc = []
    for train_idx, test_idx in splits:
        X_tr, y_tr = make_xy(faces[train_idx], y[train_idx], mode, AUGMENT_FLIP)
        X_te, _ = make_xy(faces[test_idx], y[test_idx], mode, augment=False)
        model = build_pipeline(C).fit(X_tr, y_tr)
        pred = model.predict(X_te)
        y_pred[test_idx] = pred
        fold_acc.append(accuracy_score(y[test_idx], pred))
    return np.array(fold_acc), y_pred


def print_report(y_true, y_pred):
    print("\nConfusion Matrix (baris=asli, kolom=prediksi), urutan:", CLASSES)
    print(confusion_matrix(y_true, y_pred, labels=CLASSES))
    print("\nClassification Report:")
    print(classification_report(y_true, y_pred, labels=CLASSES, zero_division=0))


def train_and_evaluate():
    faces, y, groups, skipped, per_class_total = load_faces(DATASET_DIR)

    # ---- Ringkasan dataset & deteksi wajah ----
    total_files = sum(per_class_total.values())
    print("=== DATASET ===")
    print(f"Total file gambar : {total_files}")
    print(f"Wajah terdeteksi  : {len(faces)} "
          f"(detection rate Haar Cascade = {len(faces) / max(total_files, 1) * 100:.1f}%)")
    if skipped:
        print(f"Di-skip ({len(skipped)}):")
        for label, name, reason in skipped:
            print(f"  - {label}/{name}: {reason}")
    classes_present, counts = np.unique(y, return_counts=True)
    print("Sampel terpakai per kelas:", dict(zip(classes_present, counts)))

    if len(classes_present) < 2 or counts.min() < N_SPLITS:
        print(f"\nData terlalu sedikit untuk {N_SPLITS}-fold CV "
              f"(minimal {N_SPLITS} sampel per kelas). Tambah data dulu.")
        sys.exit(1)

    # ---- Split CV (dibuat sekali, dipakai ulang untuk semua konfigurasi) ----
    idx_all = np.arange(len(y))
    skf = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE)
    random_splits = list(skf.split(idx_all, y))

    n_groups_per_class = min(len(set(groups[y == c])) for c in classes_present)
    group_splits = None
    n_group_splits = min(3, n_groups_per_class)
    if n_group_splits >= 2:
        sgkf = StratifiedGroupKFold(n_splits=n_group_splits, shuffle=True, random_state=RANDOM_STATE)
        group_splits = list(sgkf.split(idx_all, y, groups))

    # ---- Bandingkan konfigurasi ----
    print(f"\n=== PERBANDINGAN KONFIGURASI ({N_SPLITS}-fold Stratified CV, flip-augment={AUGMENT_FLIP}) ===")
    print(f"{'fitur':<8}{'C':<8}{'akurasi (mean ± std)':<24}")
    results = []
    for mode in FEATURE_MODES:
        for C in C_GRID:
            scores, _ = cross_validate(faces, y, random_splits, mode, C)
            results.append((scores.mean(), scores.std(), mode, C))
            print(f"{mode:<8}{C:<8}{scores.mean() * 100:6.2f}% ± {scores.std() * 100:.2f}%")

    best_mean, best_std, best_mode, best_C = max(results, key=lambda r: r[0])
    print(f"\nKonfigurasi terbaik: fitur={best_mode}, C={best_C} "
          f"-> {best_mean * 100:.2f}% ± {best_std * 100:.2f}%")
    print("(Catatan: konfigurasi dipilih dari skor CV yang sama, jadi sedikit optimistis.)")

    # ---- Laporan detail dari prediksi CV acak ----
    _, y_pred = cross_validate(faces, y, random_splits, best_mode, best_C)
    print("\n=== LAPORAN DETAIL (prediksi out-of-fold, seluruh sampel jadi data uji bergantian) ===")
    print(f"Akurasi gabungan: {accuracy_score(y, y_pred) * 100:.2f}%")
    print_report(y, y_pred)

    # ---- CV per sesi (uji leakage) ----
    if group_splits is not None:
        g_scores, g_pred = cross_validate(faces, y, group_splits, best_mode, best_C)
        print(f"=== CV PER SESI ({n_group_splits}-fold, sesi tidak pernah muncul di train & test sekaligus) ===")
        print(f"Akurasi: {g_scores.mean() * 100:.2f}% ± {g_scores.std() * 100:.2f}%")
        print(f"Selisih vs CV acak: {(best_mean - g_scores.mean()) * 100:+.2f} poin")
        print("Jika selisih besar, kemungkinan ada leakage antar foto yang mirip dalam satu sesi.")
        print_report(y, g_pred)
    else:
        print("[INFO] Grup sesi kurang untuk CV per sesi, dilewati.")

    # ---- Model final: latih pada SEMUA data ----
    X_all, y_all = make_xy(faces, y, best_mode, AUGMENT_FLIP)
    final = build_pipeline(best_C).fit(X_all, y_all)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": final,
            "classes": list(final.classes_),   # urutan sebenarnya milik model (alfabet)
            "face_resize": FACE_RESIZE,
            "feature_mode": best_mode,
            "C": best_C,
            "n_train_samples": int(len(y)),
            "cv_accuracy_mean": float(best_mean),
            "cv_accuracy_std": float(best_std),
            "sklearn_version": sklearn.__version__,
        },
        MODEL_PATH,
    )
    print(f"\nModel final (dilatih pada {len(y)} gambar asli"
          f"{' + flip' if AUGMENT_FLIP else ''}) disimpan ke: {MODEL_PATH}")
    print(f"scikit-learn saat training: {sklearn.__version__} "
          "(samakan versinya di Raspberry Pi)")


if __name__ == "__main__":
    train_and_evaluate()