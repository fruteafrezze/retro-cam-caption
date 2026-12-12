# Retro Caption Cam — Kamera Mini OLED dengan Caption Ekspresi Otomatis

## Deskripsi Singkat
Proyek ini menggabungkan **Raspberry Pi 5**, modul kamera, dan layar **OLED 128x64** untuk membuat kamera mini bergaya *instant/retro* yang langsung menampilkan hasil foto hitam-putih (*1-bit bitmap*) lengkap dengan caption otomatis berdasarkan ekspresi wajah di foto tersebut.

## Cara Kerja
1. **Ambil Foto:** Pengguna menekan tombol *shutter* (atau memicu pengambilan gambar), lalu kamera menangkap *frame*.
2. **Deteksi Ekspresi (ML):** Sistem mendeteksi wajah dan mengklasifikasikan ekspresinya menggunakan model *machine learning* ringan.
3. **Generate Caption:** Hasil ekspresi dipetakan otomatis ke caption singkat:
   * **Senyum** $\rightarrow$ `"it's fun!"`
   * **Sedih** $\rightarrow$ `"why so sad?"`
   * **Tidak senyum / ekspresi lain** $\rightarrow$ `"act cool!"`
4. **Tampil di OLED:** Foto dikonversi ke tampilan hitam-putih 128x64 dan ditampilkan di layar OLED bersama caption-nya *(opsional: simpan file foto dan catat log kejadian ke CSV)*.

## Komponen & Teknologi Utama
* **Komputasi Utama:** Raspberry Pi 5
* **Input & Sensor:** Modul Kamera Raspberry Pi (`picamera2`) & Tombol *Shutter* (`gpiozero`)
* **Output Display:** Layar OLED 128x64 I2C (`luma.oled` / `Pillow` dengan *Floyd-Steinberg dithering*)
* **Machine Learning:** Deteksi wajah ringan & klasifikasi ekspresi berbasis model TFLite / ONNX
