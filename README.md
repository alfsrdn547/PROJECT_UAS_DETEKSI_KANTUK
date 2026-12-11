# Deteksi Kantuk Pengemudi (Driver Drowsiness Detection) Real-Time
**Berbasis Pengolahan Citra Digital dan ESP32 (Output LCD 16x2 I2C)**

Project UAS Pengolahan Citra Digital - Teknik Informatika, Universitas Pamulang (UNPAM)

## 1. Deskripsi
Sistem membaca video webcam, memperbaiki kualitas citra dengan tiga teknik pengolahan citra,
mendeteksi wajah dan mata, lalu menghitung durasi mata tertutup. Jika mata tertutup terus-menerus
>= **1,5 detik**, status `DROWSY` dikirim lewat serial ke ESP32. ESP32 menampilkan teks peringatan
dan mengedipkan backlight LCD (tanpa LED, tanpa buzzer).

## 2. Alur Sistem
```
Webcam -> [1] BGR->Grayscale -> [2] Gaussian Blur (5,5) -> [3] CLAHE (clip 3.0, tile 8x8)
       -> Haar Cascade wajah -> ROI 55% atas wajah -> Haar Cascade mata
       -> Timer mata tertutup -> SAFE / DROWSY / NONE
       -> Serial COM3 (115200) -> ESP32 -> LCD 16x2 I2C (teks + kedip backlight)
```

## 3. Struktur Folder
```
PROJECT_UAS_DETEKSI_KANTUK/
|-- README.md
|-- requirements.txt
|-- jalankan_kantuk.bat
|-- esp32/esp32_deteksi_kantuk.ino
|-- src/
|   |-- preprocessing.py   # grayscale, gaussian blur, CLAHE, preprocess_frame
|   |-- detection.py       # Haar Cascade + logika durasi mata tertutup
|   |-- utils.py           # serial ESP32 (mode simulasi), panel visual, simpan bukti
|   `-- main.py            # program utama
`-- hasil/                 # tangkapan layar pengujian (tombol 's')
```

## 4. Instalasi
1. Virtual environment: `C:\venv_pcd` (Python 3.14).
2. Pasang library:
   ```
   C:\venv_pcd\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Arduino IDE: pasang board **ESP32** dan library **LiquidCrystal I2C**, lalu upload
   `esp32/esp32_deteksi_kantuk.ino` (board: ESP32 Dev Module).

### Wiring LCD I2C -> ESP32
| LCD I2C | ESP32 |
|---------|-------|
| GND | GND |
| VCC | 5V / VIN |
| SDA | GPIO 21 |
| SCL | GPIO 22 |

Alamat I2C `0x27`. Jika LCD tidak menampilkan apa pun, coba alamat `0x3F` atau putar potensiometer kontras di modul I2C.

## 5. Cara Menjalankan
- Klik dua kali `jalankan_kantuk.bat`, atau:
  ```
  C:\venv_pcd\Scripts\python.exe src\main.py
  ```
- Tombol: `s` simpan bukti ke `hasil/`, `q` / `ESC` keluar.
- **Mode simulasi otomatis**: jika `COM3` tidak ditemukan (ESP32 tidak dicolok), program tetap berjalan dan hanya mencetak status di terminal serta menampilkan tulisan "MODE SIMULASI" di jendela. Tutup Serial Monitor Arduino IDE sebelum menjalankan program, karena `COM3` hanya bisa dipakai satu aplikasi.

## 6. Parameter Utama
| Parameter | Nilai | File | Alasan |
|-----------|-------|------|--------|
| `GAUSSIAN_KERNEL_SIZE` | (5, 5) | preprocessing.py | Meredam noise sensor tanpa menghilangkan detail kelopak mata |
| `CLAHE_CLIP_LIMIT` | 3.0 | preprocessing.py | Kontras cukup kuat tapi noise tidak ikut meledak |
| `CLAHE_TILE_GRID_SIZE` | (8, 8) | preprocessing.py | Equalization lokal untuk pencahayaan tidak merata |
| `DROWSY_THRESHOLD` | 1.5 detik | detection.py | Lebih lama dari kedipan normal (0,1-0,4 dtk) |
| `EYE_ROI_RATIO` | 0.55 | detection.py | Mata dicari di 55% atas wajah, mengurangi false positive |
| `REOPEN_CONFIRM_FRAMES` | 3 | detection.py | Menahan flicker deteksi mata agar timer tidak ter-reset keliru |
| `SERIAL_PORT` / baud | COM3 / 115200 | utils.py | Sesuai konfigurasi hardware |
| `BLINK_INTERVAL_MS` | 300 | .ino | Kecepatan kedip backlight |

## 7. Protokol Serial
Teks ASCII diakhiri `\n`: `SAFE`, `DROWSY`, `NONE`. Python mengirim saat status berubah dan mengulang tiap 1 detik.

## 8. Tips Pengujian
- Pencahayaan depan wajah cukup, kamera setinggi mata, jarak 40-70 cm.
- Kacamata atau wajah miring dapat menurunkan akurasi Haar Cascade (keterbatasan metode klasik).
- Ambil bukti uji (terang, redup, backlight, mata tertutup > 1,5 dtk) dengan tombol `s`.

## 9. Atribusi
- **Model pretrained**: `haarcascade_frontalface_default.xml` dan `haarcascade_eye.xml` dari
  distribusi **OpenCV** (lisensi BSD / Intel License Agreement, dilatih berdasarkan metode Viola-Jones). Model tidak dilatih ulang pada proyek ini.
- **Bantuan AI**: kerangka kode dan dokumentasi dibuat dengan bantuan **Claude (Anthropic)**,
  kemudian ditinjau, diuji, dan dipahami oleh penulis.
- Library: OpenCV, NumPy, pySerial, LiquidCrystal I2C (Arduino).

## 10. Identitas
Nama: Alfi Syahrin Ramadan  NIM: 241011400317  Mata Kuliah: Pengolahan Citra Digital  Dosen: HARDIANSYAH S.Kom., M.M., M.Kom.
