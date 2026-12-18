<p align="center">
  <img src="code/src/web/static/asset/Retro-Cam_Logo.jpeg" alt="Retro-Cam Logo" width="240" />
</p>

# Retro Caption Cam — Kamera Mini OLED & Web Photobooth

Sistem *photobooth* berbasis **Raspberry Pi 5** yang menggabungkan kamera **OV5647**, layar **OLED I2C**, klasifikasi ekspresi lokal (`scikit-learn` / `joblib`), dan antarmuka web **Flask** untuk menghasilkan kolase struk (*receipt photo strip*) secara mandiri di jaringan lokal[cite: 6, 7, 8, 9, 10, 11, 12].

## Dokumentasi & Laporan
- **Laporan Kerja (PDF):** [Unduh / Lihat Laporan UAS PDF](ISI_LINK_PDF_LAPORAN_DI_SINI) *(unggah ke GitHub Releases atau penyimpanan yang dapat diakses penilai)*
- **Catatan:** Saat ini *mapping* caption di aplikasi web dan struk menggunakan:
  - `happy` $\rightarrow$ `"keep on smile!"`
  - `sad` $\rightarrow$ `"why so sad?"`
  - `neutral` / ekspresi lain $\rightarrow$ `"Act, cool!"`

## Fitur Utama
- **Sinkronisasi Countdown & Reset OLED:** Menampilkan hitung mundur pada layar OLED I2C sebelum *capture* dan mengembalikan tampilan ke status siap pakai setelah sesi selesai.
- **Klasifikasi Ekspresi Lokal:** Menggunakan model `models/ekspresi_model.joblib` (hasil *pipeline* `collect_data.py`, `features.py`, dan `train_and_test.py`)[cite: 7].
- **Web Photobooth (Flask):** Pemilihan paket jepretan (2, 3, atau 5 foto), seleksi maksimal 3 foto untuk kolase struk rasio 4:3 (`712x2160`), saklar mode **Berwarna / Hitam Putih**, ekspor kolase `.PNG`, serta unduhan arsip `.ZIP`[cite: 8, 9].
- **Fallback Aman:** Menyediakan *placeholder* bingkai saat kamera tidak tersedia (misalnya `NO CAMERA — TEST FRAME` pada pengujian UI) dan aset bonus/logo di `src/web/static/asset/Retro-Cam_Logo.jpeg`[cite: 6, 9].

## Cara Kerja
1. **Inisialisasi Sesi:** Pengguna memilih jumlah jepretan di *dashboard* web lalu memulai sesi (`POST /api/session/start`)[cite: 8].
2. **Countdown & Capture:** *Timer* berjalan di web dan disinkronkan ke OLED sebelum kamera OV5647 mengambil *frame*[cite: 10, 11, 12].
3. **Prediksi & Caption:** *Frame* diproses untuk memprediksi ekspresi (`happy`, `sad`, `neutral`) dan dipetakan ke caption[cite: 7, 9].
4. **Reset OLED & Kolase Struk:** Setelah sesi selesai, OLED di-reset ke tampilan awal; pengguna memilih hingga 3 foto untuk dirender menjadi struk `.PNG` atau mengunduh seluruh foto sesi dalam `.ZIP`[cite: 9].

## Komponen & Teknologi Utama
- **Komputasi Utama:** Raspberry Pi 5
- **Input & Sensor:** Modul Kamera OV5647 (`picamera2` / `libcamera`)
- **Output Lokal:** Layar OLED I2C (`src/oled_ui.py`)
- **Backend & Frontend:** Python, Flask, HTML/CSS, JavaScript (`script.js`)[cite: 7, 8, 9]
- **Machine Learning:** OpenCV, `scikit-learn`, `joblib` (`models/ekspresi_model.joblib`); Dockerfile & `docker-compose.yml` untuk alur *training*[cite: 7]

## Struktur Berkas
```text
retro-caption-cam/
├── .gitignore
├── README.md
├── requirements.txt
├── Dockerfile                 # environment training (Python, OpenCV, scikit-learn, joblib)
├── docker-compose.yml         # volume mount untuk dataset/ & models/
├── config.py                  # konstanta bersama: label, mapping caption, ukuran OLED/crop
├── src/
│   ├── __init__.py
│   ├── oled_ui.py             # helper tampilan OLED (countdown, foto 1-bit + caption)
│   ├── collect_data.py        # Tahap 1: ambil 10 foto + tampil foto & caption di OLED
│   ├── train_and_test.py      # Tahap 2: training & evaluasi model
│   ├── retro_caption_cam.py   # Tahap 3: aplikasi utama kamera + countdown + prediksi + OLED
│   └── web/
│       ├── app.py             # server Flask & endpoint sesi/capture/oled/reset
│       ├── camera_service.py  # layanan kamera, OLED, & inferensi
│       ├── session_store.py   # penyimpanan sesi & pembuatan ZIP
│       ├── static/
│       │   ├── asset/Retro-Cam_Logo.jpeg
│       │   ├── script.js
│       │   └── style.css
│       └── templates/index.html
├── models/
│   ├── .gitkeep
│   └── ekspresi_model.joblib
├── dataset/                   # (diabaikan Git) foto hasil pengumpulan per kelas
└── hasil_jepret/              # (diabaikan Git) hasil foto & prediksi saat aplikasi jalan
```

## Tangkapan Layar & Output

### | Tampilan Awal / Paket Foto |
<img src="docs/Screenshot/dashboard-awal.png" alt="Halaman awal (landing page)" width="1000"/>
Untuk tampilan awal dari Retro Cam Caption


### | Countdown & Capture |
<img src="docs/Screenshot/countdown-snap1.png" alt="Tampilan Hitung Mundur (Countdown)" width="1000"/>
Tampilan untuk hitung mundur sebelum camera menangkap gambar.

<img src="docs/Screenshot/countdown-snap2.png" alt="Tampilan Potret (Capture)" width="1000"/>
Tampilan dashboard ketika menangkap gambar

 
### | Seleksi & Struk Receipt |
<img src="docs/Screenshot/dashboard-output.png" alt="Halaman Hasil Potret (Output page)" width="1000"/>
Tampilan dashboard ketika selesai sesi foto

| Sesi 2 Foto | Sesi 3 Foto |
| :---: | :---: |
| <img src="docs/Screenshot/receipt_0ebe5fa038.png" alt="Hasil Kolase 2 foto (Output)" width="340" /> | <img src="docs/Screenshot/receipt_e34e7f2216_color.png" alt="Hasil Kolase 3 foto (Output)" width="340" /> |
| Hasil yang bisa diunduh oleh pengguna dari dashboard dengan sesi 2 foto | Hasil yang bisa diunduh oleh pengguna dari dashboard dengan sesi 3 foto |
