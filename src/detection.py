"""
detection.py
============
Deteksi wajah & mata memakai model pretrained Haar Cascade bawaan OpenCV,
serta logika durasi mata tertutup untuk menentukan status kantuk.

Status keluaran:
    "SAFE"   : wajah terdeteksi, pengemudi tidak mengantuk
    "DROWSY" : mata tertutup terus-menerus >= DROWSY_THRESHOLD detik
    "NONE"   : wajah tidak terdeteksi
"""

import time
from dataclasses import dataclass, field

import cv2

# --- Parameter utama ----------------------------------------------------------
DROWSY_THRESHOLD = 1.5      # detik. Kedipan normal berlangsung 0.1-0.4 detik, jadi 1.5 detik
                            # sudah jelas bukan kedipan biasa tetapi masih cukup cepat
                            # sebagai peringatan dini.
EYE_ROI_RATIO = 0.55        # Hanya 55% bagian ATAS wajah dicari matanya. Bagian bawah
                            # (hidung, mulut) sering memicu deteksi mata palsu.
FACE_SCALE_FACTOR = 1.2     # Langkah pengecilan piramida citra; makin kecil makin teliti
                            # tetapi lebih lambat.
FACE_MIN_NEIGHBORS = 5      # Makin besar makin ketat (lebih sedikit false positive).
FACE_MIN_SIZE = (100, 100)  # Abaikan "wajah" yang terlalu kecil (biasanya false positive).
EYE_SCALE_FACTOR = 1.1
EYE_MIN_NEIGHBORS = 8       # Mata kecil & rawan false positive, maka dibuat lebih ketat.
EYE_MIN_SIZE = (20, 20)
REOPEN_CONFIRM_FRAMES = 3   # Mata harus terdeteksi terbuka 3 frame berturut-turut sebelum
                            # timer direset. Mencegah deteksi mata "berkedip-kedip" (flicker)
                            # menggagalkan penghitungan saat mata sebenarnya tertutup.


@dataclass
class DetectionResult:
    """Hasil deteksi satu frame."""
    state: str = "NONE"                 # "SAFE" | "DROWSY" | "NONE"
    face_box: tuple = None              # (x, y, w, h) dalam koordinat frame
    eye_boxes: list = field(default_factory=list)   # daftar (x, y, w, h) koordinat frame
    eyes_open: bool = False
    closed_duration: float = 0.0        # detik mata tertutup berturut-turut


class DrowsinessDetector:
    """Detektor wajah + mata dan penghitung durasi mata tertutup."""

    def __init__(self, drowsy_threshold: float = DROWSY_THRESHOLD):
        self.drowsy_threshold = drowsy_threshold

        face_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        eye_path = cv2.data.haarcascades + "haarcascade_eye_tree_eyeglasses.xml"
        self.face_cascade = cv2.CascadeClassifier(face_path)
        self.eye_cascade = cv2.CascadeClassifier(eye_path)
        if self.face_cascade.empty() or self.eye_cascade.empty():
            raise RuntimeError("Model Haar Cascade gagal dimuat. Cek instalasi opencv-python.")

        self._eyes_closed_since = None   # timestamp awal mata tertutup
        self._open_streak = 0            # jumlah frame berturut-turut mata terbuka

    def _reset_timer(self):
        self._eyes_closed_since = None
        self._open_streak = 0

    def _detect_largest_face(self, enhanced_gray):
        """Mengembalikan wajah terbesar (pengemudi = wajah paling dekat kamera)."""
        faces = self.face_cascade.detectMultiScale(
            enhanced_gray,
            scaleFactor=FACE_SCALE_FACTOR,
            minNeighbors=FACE_MIN_NEIGHBORS,
            minSize=FACE_MIN_SIZE,
        )
        if len(faces) == 0:
            return None
        return max(faces, key=lambda box: box[2] * box[3])

    def _detect_eyes_in_face(self, enhanced_gray, face_box):
        """Mencari mata hanya pada ROI 55% bagian atas wajah (opsional ROI Cropping)."""
        face_x, face_y, face_w, face_h = face_box
        roi_height = int(face_h * EYE_ROI_RATIO)
        eye_roi = enhanced_gray[face_y:face_y + roi_height, face_x:face_x + face_w]

        eyes = self.eye_cascade.detectMultiScale(
            eye_roi,
            scaleFactor=EYE_SCALE_FACTOR,
            minNeighbors=EYE_MIN_NEIGHBORS,
            minSize=EYE_MIN_SIZE,
        )
        # Konversi koordinat ROI -> koordinat frame penuh
        return [(face_x + int(ex), face_y + int(ey), int(ew), int(eh)) for (ex, ey, ew, eh) in eyes]

    def detect(self, enhanced_gray) -> DetectionResult:
        """Memproses satu frame hasil preprocessing dan menentukan status."""
        result = DetectionResult()
        face_box = self._detect_largest_face(enhanced_gray)

        if face_box is None:
            self._reset_timer()
            result.state = "NONE"
            return result

        result.face_box = tuple(int(v) for v in face_box)
        result.eye_boxes = self._detect_eyes_in_face(enhanced_gray, result.face_box)
        eyes_found = len(result.eye_boxes) > 0
        now = time.time()

        if eyes_found:
            # Mata terlihat -> hitung streak; reset timer hanya jika sudah stabil.
            self._open_streak += 1
            if self._open_streak >= REOPEN_CONFIRM_FRAMES:
                self._eyes_closed_since = None
            result.eyes_open = True
        else:
            # Mata tidak terlihat -> dianggap tertutup, mulai/lanjutkan timer.
            self._open_streak = 0
            if self._eyes_closed_since is None:
                self._eyes_closed_since = now
            result.eyes_open = False

        if self._eyes_closed_since is not None:
            result.closed_duration = now - self._eyes_closed_since

        result.state = "DROWSY" if result.closed_duration >= self.drowsy_threshold else "SAFE"
        return result
