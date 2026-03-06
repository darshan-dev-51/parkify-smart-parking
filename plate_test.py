import os
os.environ["EASYOCR_MODULE_PATH"] = "./models"

import cv2
import easyocr
import re
import requests
import time

# ──────────────────────────────────────────────
#  CONFIG — change these as needed
# ──────────────────────────────────────────────
CAMERA_URL  = "http://192.168.0.107:8080/video"   # your IP cam stream
GATE_API    = "http://127.0.0.1:5000/gate/entry"
RFID_ID     = "RFID-JYBT6P"                      # RFID tag of the vehicle

SCAN_INTERVAL   = 2      # seconds between OCR scans (reduces CPU load)
COOLDOWN_SECS   = 15     # seconds to ignore the same plate after a successful hit
CONFIDENCE_MIN  = 0.4    # minimum EasyOCR confidence to accept a reading

# Indian plate pattern  e.g.  MH12AB1234
PLATE_PATTERN = re.compile(r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$')

# ──────────────────────────────────────────────
#  INIT
# ──────────────────────────────────────────────
cap    = cv2.VideoCapture(CAMERA_URL)
reader = easyocr.Reader(['en'], model_storage_directory='models')

# Track recently processed plates  →  { plate: last_processed_timestamp }
recently_processed = {}

last_scan_time = 0   # wall-clock time of the last OCR scan

print("[Parkify] Auto-detection started. Press 'q' to quit.")

# ──────────────────────────────────────────────
#  MAIN LOOP
# ──────────────────────────────────────────────
while True:
    ret, frame = cap.read()
    if not ret:
        print("[ERROR] Failed to grab frame — retrying...")
        time.sleep(1)
        continue

    cv2.imshow("Parkify Gate Camera", frame)

    # Quit on 'q'
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("[Parkify] Exiting...")
        break

    now = time.time()

    # Only run OCR every SCAN_INTERVAL seconds (saves CPU)
    if now - last_scan_time < SCAN_INTERVAL:
        continue

    last_scan_time = now

    # ── Pre-process frame for better OCR ──
    gray    = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray    = cv2.equalizeHist(gray)

    results = reader.readtext(gray)

    for (bbox, text, prob) in results:
        if prob < CONFIDENCE_MIN:
            continue

        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())  # strip spaces/dashes/dots

        if not PLATE_PATTERN.match(cleaned):
            continue

        print(f"[DETECT] Plate: {cleaned}  confidence: {prob:.2f}")

        # ── Cooldown check ──
        last_hit = recently_processed.get(cleaned, 0)
        if now - last_hit < COOLDOWN_SECS:
            remaining = int(COOLDOWN_SECS - (now - last_hit))
            print(f"[SKIP]   {cleaned} — cooldown active ({remaining}s left)")
            break

        # ── Send to backend ──
        try:
            response = requests.post(
                GATE_API,
                json={"rfid_id": RFID_ID, "vehicle_number": cleaned},
                timeout=5
            )
            result = response.json()
            print(f"[GATE]   {result.get('status', '?')} — {result.get('message', '')}")

            if result.get('status') == 'gate_opened':
                print(f"[INFO]   Entry fee deducted. New balance: ₹{result.get('balance', '?')}")
                recently_processed[cleaned] = now   # start cooldown only on success

            elif result.get('status') == 'denied':
                reason = result.get('message', 'unknown reason')
                print(f"[DENIED] {reason}")
                # Still set a short cooldown to avoid hammering the API
                recently_processed[cleaned] = now

        except requests.exceptions.ConnectionError:
            print("[ERROR]  Cannot reach backend. Is Flask running?")
        except requests.exceptions.Timeout:
            print("[ERROR]  Backend request timed out.")
        except Exception as e:
            print(f"[ERROR]  Unexpected error: {e}")

        break   # process only the first valid plate per scan

# ──────────────────────────────────────────────
cap.release()
cv2.destroyAllWindows()