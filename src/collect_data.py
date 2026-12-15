import sys
import time
from pathlib import Path
from PIL import Image
from picamera2 import Picamera2

from config import (
    CAMERA_SIZE,
    CAMERA_WARMUP_SEC,
    CAPTION_MAP,
    CLASSES,
    COUNTDOWN_SECONDS,
    DATASET_DIR,
    PHOTOS_PER_SESSION,
)
from src.oled_ui import OledUI


def collect_photos(label: str, count: int = PHOTOS_PER_SESSION, delay_after: float = 2.0):
    label = label.lower().strip()
    if label not in CLASSES:
        raise ValueError(f"Label tidak valid: '{label}'. Pilih salah satu dari: {CLASSES}")

    caption = CAPTION_MAP[label]
    target_dir: Path = DATASET_DIR / label
    target_dir.mkdir(parents=True, exist_ok=True)

    oled = OledUI()
    cam = Picamera2()
    cam.configure(cam.create_still_configuration(main={"size": CAMERA_SIZE}))
    cam.start()
    time.sleep(CAMERA_WARMUP_SEC)

    try:
        oled.show_message(f"Mode: {label}", f"Target: {count} foto", "Bersiap...")
        time.sleep(1.5)

        for idx in range(1, count + 1):
            oled.show_countdown(
                COUNTDOWN_SECONDS,
                header=f"{label} ({idx}/{count})",
            )

            frame = cam.capture_array("main")
            filename = target_dir / f"{label}_{int(time.time() * 1000)}_{idx:02d}.jpg"
            Image.fromarray(frame).save(filename)

            oled.show_photo_with_caption(frame, caption=caption, prefix=f"[{idx}/{count}]")
            print(f"[{idx}/{count}] Tersimpan: {filename} | Caption: {caption}")
            time.sleep(delay_after)

        oled.show_message("Selesai!", f"{count} foto {label}", "Tersimpan.")
        time.sleep(2)
    finally:
        oled.clear()
        cam.close()


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "happy"
    try:
        collect_photos(label=label, count=PHOTOS_PER_SESSION)
    except ValueError as exc:
        print(exc)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nPengambilan data dihentikan.")


if __name__ == "__main__":
    main()