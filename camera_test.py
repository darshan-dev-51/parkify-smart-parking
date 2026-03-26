import os
os.environ["EASYOCR_MODULE_PATH"] = "./models"

import cv2
import easyocr
import re
import requests
import time

# ──────────────────────────────────────────────
#  CONFIG
# ──────────────────────────────────────────────
CAMERA_URL      = "http://192.168.0.107:8080/video"
GATE_API        = "http://127.0.0.1:5000/gate/entry"
RFID_ID         = "RFID-JYBT6P"

SCAN_INTERVAL   = 2       # seconds between OCR scans
COOLDOWN_SECS   = 15      # cooldown after successful detection
CONFIDENCE_MIN  = 0.25    # LOWERED from 0.4 → catches more plates

# Indian plate pattern — relaxed to catch partial reads too
PLATE_PATTERN   = re.compile(r'^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{3,4}$')

# ──────────────────────────────────────────────
#  INIT
# ──────────────────────────────────────────────
print("[Parkify] Connecting to camera...")
cap = cv2.VideoCapture(CAMERA_URL)

if not cap.isOpened():
    print("[ERROR] Could not open camera. Trying webcam (0)...")
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] No camera found. Exiting.")
        exit()

reader = easyocr.Reader(['en'], model_storage_directory='models', gpu=False)
recently_processed = {}
last_scan_time = 0

print("[Parkify] Auto-detection started. Press 'q' to quit.")
print("[Parkify] All detected text will be shown — even non-plates.\n")

# ──────────────────────────────────────────────
#  MAIN LOOP
# ──────────────────────────────────────────────
while True:
    ret, frame = cap.read()
    if not ret:
        print("[ERROR] Failed to grab frame — retrying...")
        time.sleep(1)
        continue

    # Show live feed
    display = frame.copy()
    cv2.putText(display, "Parkify - Press Q to quit", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    cv2.imshow("Parkify Gate Camera", display)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("[Parkify] Exiting...")
        break

    now = time.time()
    if now - last_scan_time < SCAN_INTERVAL:
        continue

    last_scan_time = now
    print(f"[SCAN] Running OCR at {time.strftime('%H:%M:%S')}...")

    # ── Better preprocessing ──
    gray    = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray    = cv2.equalizeHist(gray)
    # Sharpen the image
    kernel  = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 1))
    gray    = cv2.dilate(gray, kernel, iterations=1)
    # Resize to help OCR
    scale   = 2
    gray    = cv2.resize(gray, (gray.shape[1]*scale, gray.shape[0]*scale),
                         interpolation=cv2.INTER_LINEAR)

    results = reader.readtext(gray)

    if not results:
        print("[SCAN] No text detected in this frame.")
        continue

    # Print ALL detected text for debugging
    print(f"[SCAN] Detected {len(results)} text region(s):")
    for (bbox, text, prob) in results:
        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
        print(f"       Raw: '{text}'  →  Cleaned: '{cleaned}'  Conf: {prob:.2f}")

        if prob < CONFIDENCE_MIN:
            print(f"       ↳ Skipped (confidence too low)")
            continue

        if not PLATE_PATTERN.match(cleaned):
            print(f"       ↳ Skipped (doesn't match plate pattern)")
            continue

        print(f"\n[DETECT] ✅ Valid Plate: {cleaned}  confidence: {prob:.2f}")

        # Cooldown check
        last_hit = recently_processed.get(cleaned, 0)
        if now - last_hit < COOLDOWN_SECS:
            remaining = int(COOLDOWN_SECS - (now - last_hit))
            print(f"[SKIP]   {cleaned} — cooldown active ({remaining}s left)")
            break

        # Send to backend
        try:
            response = requests.post(
                GATE_API,
                json={"rfid_id": RFID_ID, "vehicle_number": cleaned},
                timeout=5
            )
            result = response.json()
            print(f"[GATE]   {result.get('status', '?')} — {result.get('message', '')}")

            if result.get('status') == 'gate_opened':
                print(f"[INFO]   Entry fee deducted. Balance: ₹{result.get('balance', '?')}")
                recently_processed[cleaned] = now

            elif result.get('status') == 'denied':
                print(f"[DENIED] {result.get('message', 'unknown reason')}")
                recently_processed[cleaned] = now

        except requests.exceptions.ConnectionError:
            print("[ERROR]  Cannot reach backend. Is Flask running?")
        except requests.exceptions.Timeout:
            print("[ERROR]  Backend timed out.")
        except Exception as e:
            print(f"[ERROR]  {e}")

        break  # only process first valid plate per scan

# ──────────────────────────────────────────────
cap.release()
cv2.destroyAllWindows()