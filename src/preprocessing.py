"""
preprocessing.py
================
Modul pra-pengolahan citra (Digital Image Processing) untuk sistem deteksi kantuk.

Tiga teknik terintegrasi dalam satu pipeline (urutan TIDAK boleh diubah):

    Frame BGR --> [1] Grayscale --> [2] Gaussian Blur --> [3] CLAHE --> siap dideteksi

Mengapa berurutan seperti ini?
- Grayscale dulu: blur & CLAHE bekerja pada 1 kanal intensitas, sehingga lebih cepat
  (3x lebih sedikit data) dan Haar Cascade memang dilatih pada citra grayscale.
- Blur sebelum CLAHE: CLAHE menguatkan kontras lokal, termasuk bintik noise.
  Jika noise tidak dihaluskan lebih dulu, CLAHE akan ikut memperkuat noise tersebut.
- CLAHE terakhir: agar hasil akhir yang masuk ke detektor memiliki kontras stabil.
"""

import cv2
import numpy as np

# --- Parameter utama (ubah di sini bila dosen meminta modifikasi) -------------
GAUSSIAN_KERNEL_SIZE = (5, 5)   # Harus ganjil. (5,5) cukup halus tanpa menghilangkan
                                # detail kelopak mata; (9,9) terlalu blur -> mata hilang.
GAUSSIAN_SIGMA_X = 0            # 0 = sigma dihitung otomatis dari ukuran kernel.
CLAHE_CLIP_LIMIT = 3.0          # Batas penguatan kontras. Terlalu kecil (1.0) = efek lemah,
                                # terlalu besar (>5) = noise ikut menguat.
CLAHE_TILE_GRID_SIZE = (8, 8)   # Citra dibagi 8x8 blok; tiap blok di-equalize sendiri-sendiri
                                # sehingga sisi wajah yang gelap/terang ditangani terpisah.


def convert_to_grayscale(frame_bgr: np.ndarray) -> np.ndarray:
    """Teknik 1 - Konversi ruang warna BGR -> Grayscale.

    Menyederhanakan citra 3 kanal (B, G, R) menjadi 1 kanal intensitas:
        Y = 0.299*R + 0.587*G + 0.114*B
    Informasi warna tidak dibutuhkan untuk mendeteksi bentuk wajah/mata, sehingga
    komputasi lebih ringan dan hasil lebih stabil terhadap perbedaan warna kulit.
    """
    return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)


def apply_gaussian_blur(gray_image: np.ndarray,
                        kernel_size: tuple = GAUSSIAN_KERNEL_SIZE,
                        sigma_x: float = GAUSSIAN_SIGMA_X) -> np.ndarray:
    """Teknik 2 - Reduksi noise dengan Gaussian Blur.

    Webcam, terutama pada cahaya redup, menghasilkan bintik noise acak. Gaussian
    Blur merata-ratakan piksel tetangga dengan bobot distribusi Gaussian (piksel
    tengah berbobot paling besar), sehingga noise berkurang tetapi tepi tetap
    relatif terjaga dibanding mean filter biasa.
    """
    return cv2.GaussianBlur(gray_image, kernel_size, sigma_x)


def apply_clahe_enhancement(gray_image: np.ndarray,
                            clip_limit: float = CLAHE_CLIP_LIMIT,
                            tile_grid_size: tuple = CLAHE_TILE_GRID_SIZE) -> np.ndarray:
    """Teknik 3 - Perbaikan kontras adaptif dengan CLAHE.

    Histogram Equalization biasa bersifat global sehingga gagal saat wajah sebagian
    gelap (backlight / sisi wajah tersorot lampu). CLAHE bekerja per blok (tile)
    dan membatasi penguatan kontras dengan clipLimit agar noise tidak meledak.
    Hasilnya area mata tetap punya kontras cukup di berbagai kondisi cahaya.
    """
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)
    return clahe.apply(gray_image)


def preprocess_frame(frame_bgr: np.ndarray) -> dict:
    """Menjalankan seluruh pipeline pra-pengolahan dan mengembalikan tiap tahap.

    Returns
    -------
    dict dengan kunci:
        "gray"     : hasil Teknik 1
        "blurred"  : hasil Teknik 2
        "enhanced" : hasil Teknik 3 (citra final yang dipakai detektor)
    Tahap antara dikembalikan juga agar bisa ditampilkan/dijelaskan saat presentasi.
    """
    gray_image = convert_to_grayscale(frame_bgr)
    blurred_image = apply_gaussian_blur(gray_image)
    enhanced_image = apply_clahe_enhancement(blurred_image)
    return {"gray": gray_image, "blurred": blurred_image, "enhanced": enhanced_image}
