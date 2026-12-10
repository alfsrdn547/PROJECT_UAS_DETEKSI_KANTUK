"""
utils.py
========
Fungsi pendukung: komunikasi serial ke ESP32 (dengan mode simulasi),
visualisasi panel berdampingan, dan penyimpanan bukti pengujian.
"""

import os
import time
from datetime import datetime

import cv2
import numpy as np

try:
    import serial
    from serial import SerialException
except ImportError:          # pyserial belum terpasang -> otomatis mode simulasi
    serial = None
    SerialException = Exception

# --- Konfigurasi serial ---------------------------------------------------------
SERIAL_PORT = "COM3"
SERIAL_BAUD_RATE = 115200
RESEND_INTERVAL = 1.0        # detik; status dikirim ulang berkala agar ESP32 yang baru
                             # di-reset tetap sinkron.

PANEL_SIZE = (400, 300)      # (lebar, tinggi) tiap panel
STATE_COLORS = {             # BGR
    "SAFE": (0, 200, 0),
    "DROWSY": (0, 0, 255),
    "NONE": (160, 160, 160),
}

# Folder hasil/ berada di root proyek (satu tingkat di atas src/)
RESULT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hasil")


class ESP32Communicator:
    """Mengirim status ke ESP32 lewat serial. Aman jika ESP32 tidak terhubung."""

    def __init__(self, port: str = SERIAL_PORT, baud_rate: int = SERIAL_BAUD_RATE):
        self.port = port
        self.baud_rate = baud_rate
        self.connection = None
        self.simulation_mode = True
        self._last_state = None
        self._last_sent_time = 0.0
        self._connect()

    def _connect(self):
        if serial is None:
            print("[SERIAL] pyserial tidak ditemukan -> MODE SIMULASI.")
            return
        try:
            self.connection = serial.Serial(self.port, self.baud_rate, timeout=0.1, write_timeout=0.2)
            time.sleep(2.0)   # ESP32 auto-reset saat port dibuka; beri waktu booting
            self.simulation_mode = False
            print(f"[SERIAL] Terhubung ke ESP32 di {self.port} @ {self.baud_rate} baud.")
        except (SerialException, OSError) as error:
            self.connection = None
            self.simulation_mode = True
            print(f"[SERIAL] {self.port} tidak tersedia ({error}).")
            print("[SERIAL] Berjalan dalam MODE SIMULASI (tanpa ESP32).")

    def send_state(self, state: str):
        """Kirim 'SAFE' / 'DROWSY' / 'NONE' hanya saat berubah atau tiap RESEND_INTERVAL."""
        now = time.time()
        changed = state != self._last_state
        if not changed and (now - self._last_sent_time) < RESEND_INTERVAL:
            return
        self._last_state = state
        self._last_sent_time = now

        if self.simulation_mode:
            if changed:
                print(f"[SIMULASI] Status -> {state}")
            return
        try:
            self.connection.write((state + "\n").encode("ascii"))
        except (SerialException, OSError) as error:
            # Kabel dicabut saat program jalan: jangan crash, pindah ke simulasi.
            print(f"[SERIAL] Gagal kirim ({error}). Beralih ke MODE SIMULASI.")
            self.close()
            self.simulation_mode = True

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:
                pass
            self.connection = None


def _label_panel(panel_bgr, title: str):
    """Memberi judul di bagian atas panel."""
    cv2.rectangle(panel_bgr, (0, 0), (panel_bgr.shape[1], 24), (40, 40, 40), -1)
    cv2.putText(panel_bgr, title, (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return panel_bgr


def draw_detection_overlay(frame_bgr, result, simulation_mode: bool):
    """Menggambar kotak wajah/mata, status, dan durasi mata tertutup pada frame."""
    output = frame_bgr.copy()
    color = STATE_COLORS.get(result.state, (255, 255, 255))

    if result.face_box is not None:
        face_x, face_y, face_w, face_h = result.face_box
        cv2.rectangle(output, (face_x, face_y), (face_x + face_w, face_y + face_h), color, 2)
        # Garis batas ROI mata (55% atas wajah)
        roi_bottom = face_y + int(face_h * 0.55)
        cv2.line(output, (face_x, roi_bottom), (face_x + face_w, roi_bottom), (255, 255, 0), 1)
    for (eye_x, eye_y, eye_w, eye_h) in result.eye_boxes:
        cv2.rectangle(output, (eye_x, eye_y), (eye_x + eye_w, eye_y + eye_h), (255, 128, 0), 2)

    eye_text = "TERBUKA" if result.eyes_open else ("TERTUTUP" if result.face_box is not None else "-")
    cv2.putText(output, f"STATUS: {result.state}", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2, cv2.LINE_AA)
    cv2.putText(output, f"Mata: {eye_text}  {result.closed_duration:.1f}s", (10, 85),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    if simulation_mode:
        cv2.putText(output, "MODE SIMULASI (ESP32 tidak terhubung)", (10, output.shape[0] - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 215, 255), 1, cv2.LINE_AA)
    if result.state == "DROWSY":
        cv2.rectangle(output, (0, 0), (output.shape[1] - 1, output.shape[0] - 1), (0, 0, 255), 6)
        cv2.putText(output, "AWAS! MENGANTUK", (10, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                    (0, 0, 255), 3, cv2.LINE_AA)
    return output


def build_side_by_side_panel(original_frame, enhanced_gray, detection_frame):
    """Gabungkan [Input Asli | Hasil Preprocessing | Output Deteksi] dalam satu gambar."""
    enhanced_bgr = cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2BGR)  # agar bisa di-hstack dengan BGR
    panels = [
        _label_panel(cv2.resize(original_frame, PANEL_SIZE), "1. Input Asli"),
        _label_panel(cv2.resize(enhanced_bgr, PANEL_SIZE), "2. Preprocessing (Gray+Blur+CLAHE)"),
        _label_panel(cv2.resize(detection_frame, PANEL_SIZE), "3. Output Deteksi"),
    ]
    return np.hstack(panels)


def save_test_evidence(panel_image, state: str) -> str:
    """Simpan panel ke folder hasil/ dengan nama berisi waktu & status. Mengembalikan path."""
    os.makedirs(RESULT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(RESULT_DIR, f"bukti_{state}_{timestamp}.png")
    cv2.imwrite(file_path, panel_image)
    print(f"[SIMPAN] Bukti pengujian: {file_path}")
    return file_path
