from pathlib import Path

#Direktori & File
BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "ekspresi_model.joblib"
HASIL_JEPRET_DIR = BASE_DIR / "hasil_jepret"

#Kelas Ekspresi & Caption
CLASSES = ["happy", "sad", "neutral"]

CAPTION_MAP = {
    "happy": "it's fun!",
    "sad": "why so sad?",
    "neutral": "act cool!",
}

DEFAULT_CAPTION = "act cool!"

#Konfigurasi Kamera
CAMERA_SIZE = (640, 480)
CAMERA_WARMUP_SEC = 2.0
COUNTDOWN_SECONDS = 3

#Konfigurasi OLED (I2C 128x64)
OLED_I2C_PORT = 1
OLED_I2C_ADDR = 0x3C
OLED_WIDTH = 128
OLED_HEIGHT = 64
OLED_CAPTION_HEIGHT = 16 

#Pin GPIO Raspberry Pi 5
BUTTON_PIN = 17  # GPIO17 (Pin Fisik 11) ke GND
LED_PIN = 18     # GPIO18 (Pin Fisik 12) lewat resistor 220-330 ohm ke GND

#Pengumpulan Data & Training
PHOTOS_PER_SESSION = 10
FACE_RESIZE = (48, 48)
FACE_SCALE_FACTOR = 1.15
FACE_MIN_NEIGHBORS = 4
FACE_MIN_SIZE = (40, 40)
TEST_SIZE = 0.25
RANDOM_STATE = 42