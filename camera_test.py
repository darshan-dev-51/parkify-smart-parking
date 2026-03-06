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
CAMERA_URL     = "http://10.95.65.10:8080/video"
GATE_API       = "http://127.0.0.1:5000/gate/entry"
RFID_ID        = "RFID-JYBT6P"

SCAN_INTERVAL  = 1.5    # seconds between OCR attempts
COOLDOWN_SECS  = 20     # ignore same plate for this long after success
CONFIDENCE_MIN = 0.35   # minimum EasyOCR confidence

PLATE_PATTERN  = re.compile(r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$')

# ──────────────────────────────────────────────
#  FRAME GRABBER THREAD
#  Runs in background — always fetches LATEST
#  frame from IP cam. Fixes the "locked frame"
#  bug where old image gets stuck forever.
# ──────────────────────────────────────────────
class FrameGrabber(threading.Thread):
    def __init__(self, url):
        super().__init__(daemon=True)
        self.url   = url
        self.frame = None
        self.lock  = threading.Lock()
        self._connect()

    def _connect(self):
        print(f"[CAM] Connecting to {self.url} ...")
        self.cap = cv2.VideoCapture(self.url)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # always read newest frame

    def run(self):
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("[CAM] Lost connection — reconnecting in 2s...")
                self.cap.release()
                time.sleep(2)
                self._connect()
                continue
            with self.lock:
                self.frame = frame   # always the latest frame

    def get_frame(self):
        with self.lock:
            return self.frame.copy() if self.frame is not None else None


# ──────────────────────────────────────────────
#  INIT
# ──────────────────────────────────────────────
grabber = FrameGrabber(CAMERA_URL)
grabber.start()

reader = easyocr.Reader(['en'], model_storage_directory='models', gpu=False)

recently_processed = {}  # { plate_string: timestamp }
last_scan_time     = 0

print("[Parkify] Auto gate running. Press 'q' to quit.")
print("[Parkify] Waiting for vehicles...\n")

# ──────────────────────────────────────────────
#  MAIN LOOP
# ──────────────────────────────────────────────
while True:
    frame = grabber.get_frame()

    if frame is None:
        time.sleep(0.1)
        continue

    # Always show the LIVE frame (not locked)
    cv2.imshow("Parkify Gate Camera", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("[Parkify] Shutting down...")
        break

    now = time.time()
    if now - last_scan_time < SCAN_INTERVAL:
        continue
    last_scan_time = now

    # ── Pre-process: resize for speed ──
    small = cv2.resize(frame, (640, 480))
    gray  = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray  = cv2.equalizeHist(gray)

    # ── OCR with allowlist = 2-3x faster ──
    results = reader.readtext(
        gray,
        allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
        batch_size=1,
        workers=0
    )

    plate_found = None
    for (bbox, text, prob) in results:
        if prob < CONFIDENCE_MIN:
            continue
        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
        if PLATE_PATTERN.match(cleaned):
            plate_found = (cleaned, prob)
            break

    if not plate_found:
        print(f"[SCAN]  No plate ...", end='\r')
        continue

    plate, confidence = plate_found
    print(f"\n[DETECT] Plate: {plate}  confidence: {confidence:.2f}")

    # ── Cooldown: prevent double deduction ──
    last_hit = recently_processed.get(plate, 0)
    if now - last_hit < COOLDOWN_SECS:
        remaining = int(COOLDOWN_SECS - (now - last_hit))
        print(f"[SKIP]   {plate} already processed — {remaining}s cooldown left")
        continue

    # ── Send to Flask backend ──
    print(f"[GATE]  Calling backend for {plate} ...")
    try:
        resp   = requests.post(GATE_API,
                               json={"rfid_id": RFID_ID, "vehicle_number": plate},
                               timeout=5)
        result = resp.json()
        status = result.get('status', '?')
        msg    = result.get('message', '')

        if status == 'gate_opened':
            fee     = result.get('entry_fee', '?')
            balance = result.get('balance', '?')
            print(f"[✓ OPEN]  {msg}")
            print(f"[WALLET]  Deducted ₹{fee} | Remaining: ₹{balance}")
            recently_processed[plate] = now

        elif status == 'denied':
            print(f"[✗ DENY]  {msg}")
            recently_processed[plate] = now  # cooldown to avoid spam

        else:
            print(f"[?]       Unexpected response: {result}")

    except requests.exceptions.ConnectionError:
        print("[ERROR]  Flask not running! Start with: python app.py")
    except requests.exceptions.Timeout:
        print("[ERROR]  Backend timed out.")
    except Exception as e:
        print(f"[ERROR]  {e}")

    print()

# ──────────────────────────────────────────────
cv2.destroyAllWindows()