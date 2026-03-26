"""
plate_test.py  —  Parkify Fast Number Plate Reader
====================================================
Runs EasyOCR on a small resized frame (320px wide) in a
background thread. This makes OCR fast even on CPU while
the display stays smooth at all times.

Press Q to quit.
"""

import os
os.environ["EASYOCR_MODULE_PATH"] = "./models"

import cv2
import easyocr
import re
import requests
import time
import threading

# ──────────────────────────────────────────────
#  CONFIG
# ──────────────────────────────────────────────
CAMERA_URL     = "http://192.168.0.107:8080/video"
GATE_API       = "http://127.0.0.1:5000/gate/entry"
RFID_ID        = "RFID-JYBT6P"

SCAN_INTERVAL  = 0.8     # seconds between OCR attempts
COOLDOWN_SECS  = 15      # ignore same plate for this long
CONFIDENCE_MIN = 0.20    # lowered — we filter by regex anyway

# OCR processing width — smaller = faster, 320-480 is the sweet spot
OCR_WIDTH = 400

# Indian plate patterns (multiple formats for better catch rate)
PLATE_PATTERNS = [
    re.compile(r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$'),       # MH12AB1234
    re.compile(r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{3,4}$'),   # MH12A1234 or MH12AB123
    re.compile(r'^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{3,4}$'), # relaxed
]

def is_plate(text):
    """Check if cleaned text matches any Indian plate pattern."""
    return any(p.match(text) for p in PLATE_PATTERNS)


# ──────────────────────────────────────────────
#  OCR WORKER THREAD
#  Processes frames in background so display
#  never freezes. Uses a small resized image.
# ──────────────────────────────────────────────
class OcrWorker(threading.Thread):
    def __init__(self, reader):
        super().__init__(daemon=True)
        self.reader = reader
        self.lock = threading.Lock()
        self._frame = None
        self._result = None
        self._busy = False
        self._scan_count = 0

    def submit(self, frame):
        with self.lock:
            if not self._busy:
                self._frame = frame.copy()
                self._busy = True

    def get_result(self):
        with self.lock:
            r = self._result
            self._result = None
            return r

    def is_busy(self):
        with self.lock:
            return self._busy

    def run(self):
        while True:
            frame = None
            with self.lock:
                if self._frame is not None:
                    frame = self._frame
                    self._frame = None

            if frame is None:
                time.sleep(0.02)
                continue

            self._scan_count += 1
            result = self._process(frame)

            with self.lock:
                self._result = result
                self._busy = False

    def _process(self, frame):
        t0 = time.time()

        # Resize to small width for speed
        h, w = frame.shape[:2]
        scale = OCR_WIDTH / w
        small = cv2.resize(frame, (OCR_WIDTH, int(h * scale)))

        # Convert to grayscale + enhance contrast
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        # Run OCR with allowlist (2-3x faster than full charset)
        results = self.reader.readtext(
            gray,
            allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
            batch_size=1,
            workers=0,
        )

        elapsed = time.time() - t0

        # Log ALL detected text for debugging
        if results:
            print(f"[OCR #{self._scan_count}] {len(results)} text(s) in {elapsed:.1f}s:")
            for (bbox, text, prob) in results:
                cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                match = "✅ PLATE" if is_plate(cleaned) else "  ---"
                print(f"  {match}  '{text}' → '{cleaned}'  conf={prob:.2f}")
        else:
            print(f"[OCR #{self._scan_count}] No text found ({elapsed:.1f}s)")

        # Find best plate match
        for (bbox, text, prob) in results:
            if prob < CONFIDENCE_MIN:
                continue
            cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
            if is_plate(cleaned):
                return (cleaned, prob, elapsed)

        return None


# ──────────────────────────────────────────────
#  INIT
# ──────────────────────────────────────────────
print("=" * 50)
print("  Parkify — Number Plate Reader")
print("=" * 50)

print(f"  Camera : {CAMERA_URL}")
print(f"  OCR res: {OCR_WIDTH}px wide")
print()

print("[Parkify] Connecting to camera...")
cap = cv2.VideoCapture(CAMERA_URL)

if not cap.isOpened():
    print("[WARN] Cannot open IP cam — trying webcam (0)...")
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise SystemExit("[ERROR] No camera found!")

print("[Parkify] Loading OCR engine (one-time, please wait)...")
reader = easyocr.Reader(['en'], model_storage_directory='models', gpu=False)

worker = OcrWorker(reader)
worker.start()

recently_processed = {}
last_scan_time = 0
last_plate = None
last_plate_time = 0
gate_status = ""
gate_status_time = 0

print("[Parkify] ✓ Ready! Point camera at a license plate.")
print("[Parkify] Press Q to quit.\n")

# ──────────────────────────────────────────────
#  MAIN LOOP
# ──────────────────────────────────────────────
while True:
    ret, frame = cap.read()
    if not ret:
        time.sleep(0.3)
        continue

    now = time.time()
    display = frame.copy()

    # ── Submit frame for OCR (non-blocking) ──
    if now - last_scan_time >= SCAN_INTERVAL and not worker.is_busy():
        last_scan_time = now
        worker.submit(frame)

    # ── Check OCR result ──
    result = worker.get_result()
    if result:
        plate, confidence, elapsed = result
        last_plate = plate
        last_plate_time = now

        # Cooldown check
        last_hit = recently_processed.get(plate, 0)
        if now - last_hit < COOLDOWN_SECS:
            remaining = int(COOLDOWN_SECS - (now - last_hit))
            gate_status = f"Cooldown: {plate} ({remaining}s)"
            gate_status_time = now
        else:
            # Send to Flask
            try:
                resp = requests.post(
                    GATE_API,
                    json={"rfid_id": RFID_ID, "vehicle_number": plate},
                    timeout=5,
                )
                rj = resp.json()
                status = rj.get('status', '?')
                msg = rj.get('message', '')

                if status == 'gate_opened':
                    slot_code = rj.get('recommended_slot', '?')
                    zone      = rj.get('zone') or '—'
                    slot_line = f"Go to Slot: {slot_code}  Zone {zone}" if slot_code != 'FULL' else "Parking FULL — no slot assigned"
                    gate_status = f"GATE OPEN — Slot {slot_code}"
                    print("\n" + "=" * 50)
                    print(f"  WELCOME {rj.get('user', '').upper()}!")
                    print(f"  Vehicle  : {plate}")
                    print(f"  Fee      : ₹{rj.get('entry_fee', '?')}")
                    print(f"  Balance  : ₹{rj.get('balance', '?')}")
                    print(f"  {slot_line}")
                    print("=" * 50 + "\n")
                elif status == 'denied':
                    gate_status = f"DENIED — {msg}"
                    print(f"\n[✗ DENIED] {msg}\n")
                else:
                    gate_status = f"Response: {status}"

                recently_processed[plate] = now
                gate_status_time = now
            except requests.exceptions.ConnectionError:
                gate_status = "ERROR: Flask not running!"
                gate_status_time = now
                print("[ERROR] Flask not running!")
            except Exception as e:
                print(f"[ERROR] {e}")

    # ── HUD ──
    fh, fw = display.shape[:2]

    # Top bar — status
    cv2.rectangle(display, (0, 0), (fw, 45), (20, 20, 20), cv2.FILLED)
    scanning_txt = " [Scanning...]" if worker.is_busy() else ""
    cv2.putText(display, f" Parkify Gate{scanning_txt}",
                (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (80, 220, 80), 2, cv2.LINE_AA)

    # Bottom bar — detected plate (show for 8 seconds)
    if last_plate and (now - last_plate_time) < 8:
        cv2.rectangle(display, (0, fh - 55), (fw, fh), (0, 120, 0), cv2.FILLED)
        cv2.putText(display, f" PLATE: {last_plate}",
                    (10, fh - 18), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, (255, 255, 255), 2, cv2.LINE_AA)

    # Gate status bar (show for 10 seconds)
    if gate_status and (now - gate_status_time) < 10:
        color = (0, 120, 0) if "OPEN" in gate_status else (0, 0, 180)
        cv2.rectangle(display, (0, 50), (fw, 85), color, cv2.FILLED)
        cv2.putText(display, f" {gate_status}",
                    (8, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

    cv2.imshow("Parkify Gate Camera", display)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("\n[Parkify] Shutting down...")
        break

# ──────────────────────────────────────────────
cap.release()
cv2.destroyAllWindows()
print("[Parkify] Done.")