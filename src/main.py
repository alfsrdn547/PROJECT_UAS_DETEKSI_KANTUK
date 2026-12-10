"""
main.py
=======
Program utama: Deteksi Kantuk Pengemudi Real-Time (Pengolahan Citra Digital + ESP32).

Alur per frame:
    Webcam -> preprocess_frame (Gray -> Gaussian Blur -> CLAHE)
           -> DrowsinessDetector (wajah -> ROI mata -> durasi mata tertutup)
           -> kirim status ke ESP32 (atau simulasi) -> tampilkan panel 3 bagian

Tombol:  [s] simpan bukti ke folder hasil/   [q] atau [ESC] keluar
"""

import cv2

from preprocessing import preprocess_frame
from detection import DrowsinessDetector
from utils import (ESP32Communicator, build_side_by_side_panel,
                   draw_detection_overlay, save_test_evidence)

CAMERA_INDEX = 0
WINDOW_NAME = "Deteksi Kantuk Pengemudi - UAS PCD (s: simpan | q: keluar)"


def open_camera(camera_index: int = CAMERA_INDEX):
    """Buka webcam; CAP_DSHOW dipakai karena lebih cepat & stabil di Windows."""
    capture = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    if not capture.isOpened():
        capture = cv2.VideoCapture(camera_index)   # fallback backend default
    if not capture.isOpened():
        raise RuntimeError("Webcam tidak dapat dibuka. Tutup aplikasi lain yang memakai kamera.")
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return capture


def main():
    detector = DrowsinessDetector()
    esp32 = ESP32Communicator()
    capture = open_camera()
    print("Program berjalan. Tekan 's' untuk simpan bukti, 'q' untuk keluar.")

    try:
        while True:
            frame_ok, frame_bgr = capture.read()
            if not frame_ok:
                print("Gagal membaca frame dari webcam.")
                break
            frame_bgr = cv2.flip(frame_bgr, 1)   # mirror agar natural seperti cermin

            # 1) Pra-pengolahan citra (3 teknik terintegrasi)
            processed = preprocess_frame(frame_bgr)

            # 2) Deteksi wajah/mata pada citra hasil preprocessing
            result = detector.detect(processed["enhanced"])

            # 3) Kirim status ke ESP32 (otomatis simulasi jika tidak terhubung)
            esp32.send_state(result.state)

            # 4) Visualisasi
            detection_frame = draw_detection_overlay(frame_bgr, result, esp32.simulation_mode)
            panel = build_side_by_side_panel(frame_bgr, processed["enhanced"], detection_frame)
            cv2.imshow(WINDOW_NAME, panel)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                save_test_evidence(panel, result.state)
    finally:
        esp32.send_state("NONE")   # kembalikan LCD ke kondisi netral
        esp32.close()
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
