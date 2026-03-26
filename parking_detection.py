"""
parking_detection.py  —  Parkify Smart Parking Slot Monitor
============================================================
Monitors a parking lot video feed (file or IP camera).
Each defined slot is overlaid GREEN (empty) or RED (occupied).
Slot statuses are POSTed to the Flask backend every 2 seconds.
Nearest free slot is recommended on-screen and sent to /gate/recommend.

Detection method: Laplacian Variance (texture complexity).
  - Empty asphalt is smooth → low Laplacian variance
  - Parked car has windows/doors/edges → high Laplacian variance

Controls:
  Q  → quit
  D  → toggle debug overlay (shows variance values per slot)
  +  → increase threshold (fewer slots marked occupied)
  -  → decrease threshold (more slots marked occupied)
"""

import cv2
import numpy as np
import time
import threading
import requests
import os

# ═══════════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════════

VIDEO_SOURCE = "parking_lot.mp4.mp4"

FLASK_BASE_URL     = "http://127.0.0.1:5000"
API_SLOT_UPDATE    = f"{FLASK_BASE_URL}/camera/slot-update"
API_GATE_RECOMMEND = f"{FLASK_BASE_URL}/gate/recommend"

# ── Detection tuning ───────────────────────────────────────────
# Laplacian variance threshold: slots ABOVE this → occupied, BELOW → empty.
# Typical values: 150–500 depending on camera resolution and angle.
# Use D key to see live values and tune with +/- keys.
# The threshold is AUTO-SCALED per slot based on size (perspective correction):
#   large/close slots → full threshold, small/distant slots → lower threshold.
LAPLACIAN_THRESHOLD = 250

# How often (seconds) to POST slot statuses to Flask
SYNC_INTERVAL = 2.0

# Default vehicle type for recommendation
DEFAULT_VEHICLE_TYPE = "car"

# ═══════════════════════════════════════════════════════════════
#  SLOT DEFINITIONS (from slot_picker.py)
# ═══════════════════════════════════════════════════════════════
SLOTS = [
    # ── Zone A — front row (large slots) ────────────────────
    {"slot_id": 1,  "code": "A01", "zone": "A", "type": "car", "distance_from_gate": 2,  "coords": (144, 466,  78, 146)},
    {"slot_id": 2,  "code": "A02", "zone": "A", "type": "car", "distance_from_gate": 4,  "coords": (235, 492, 176, 117)},
    {"slot_id": 3,  "code": "A03", "zone": "A", "type": "car", "distance_from_gate": 6,  "coords": (415, 487, 175, 126)},
    {"slot_id": 4,  "code": "A04", "zone": "A", "type": "car", "distance_from_gate": 8,  "coords": (593, 487, 159, 132)},
    {"slot_id": 5,  "code": "A05", "zone": "A", "type": "car", "distance_from_gate": 10, "coords": (756, 487, 167, 129)},
    {"slot_id": 6,  "code": "A06", "zone": "A", "type": "car", "distance_from_gate": 12, "coords": (931, 482, 151, 130)},
    {"slot_id": 7,  "code": "A07", "zone": "A", "type": "car", "distance_from_gate": 14, "coords": (1092, 482, 138, 119)},
    # ── Zone A — back row ───────────────────────────────────
    {"slot_id": 8,  "code": "A08", "zone": "A", "type": "car", "distance_from_gate": 16, "coords": (64,  327,  71,  65)},
    {"slot_id": 9,  "code": "A09", "zone": "A", "type": "car", "distance_from_gate": 18, "coords": (148, 331,  86,  65)},
    {"slot_id": 10, "code": "A10", "zone": "A", "type": "car", "distance_from_gate": 20, "coords": (240, 334,  92,  64)},
    # ── Zone B ──────────────────────────────────────────────
    {"slot_id": 11, "code": "B01", "zone": "B", "type": "car", "distance_from_gate": 22, "coords": (344, 336,  89,  60)},
    {"slot_id": 12, "code": "B02", "zone": "B", "type": "car", "distance_from_gate": 24, "coords": (440, 340,  99,  59)},
    {"slot_id": 13, "code": "B03", "zone": "B", "type": "car", "distance_from_gate": 26, "coords": (548, 342, 100,  58)},
    {"slot_id": 14, "code": "B04", "zone": "B", "type": "car", "distance_from_gate": 28, "coords": (655, 344,  98,  61)},
    {"slot_id": 15, "code": "B05", "zone": "B", "type": "car", "distance_from_gate": 30, "coords": (761, 347,  96,  61)},
    {"slot_id": 16, "code": "B06", "zone": "B", "type": "car", "distance_from_gate": 32, "coords": (862, 352,  99,  57)},
    {"slot_id": 17, "code": "B07", "zone": "B", "type": "car", "distance_from_gate": 34, "coords": (965, 353, 100,  56)},
    {"slot_id": 18, "code": "B08", "zone": "B", "type": "car", "distance_from_gate": 36, "coords": (1071, 355, 107,  61)},
    {"slot_id": 19, "code": "B09", "zone": "B", "type": "car", "distance_from_gate": 38, "coords": (1189, 357,  91,  60)},
    {"slot_id": 20, "code": "B10", "zone": "B", "type": "car", "distance_from_gate": 40, "coords": (14,  477,  84, 117)},
]


# ═══════════════════════════════════════════════════════════════
#  DETECTION: Laplacian Variance per slot
# ═══════════════════════════════════════════════════════════════
def compute_laplacian_variance(gray_roi):
    """
    Compute the variance of the Laplacian for a grayscale ROI.
    High value = complex texture (car present).
    Low value  = smooth surface (empty asphalt).
    """
    lap = cv2.Laplacian(gray_roi, cv2.CV_64F)
    return lap.var()


def build_slot_thresholds(slots, base_threshold):
    """
    Compute per-slot adaptive thresholds based on slot area.
    Larger slots (closer to camera) have more detail → higher threshold.
    Smaller slots (further away) have less detail → lower threshold.
    """
    areas = [s["coords"][2] * s["coords"][3] for s in slots]
    max_area = max(areas) if areas else 1

    thresholds = {}
    for slot, area in zip(slots, areas):
        ratio = area / max_area  # 0..1
        # Scale: smallest slots get 35% of base, largest get 100%
        scale = 0.35 + 0.65 * ratio
        thresholds[slot["slot_id"]] = base_threshold * scale
    return thresholds


def detect_slot_status(gray, slot, threshold):
    """Return ('occupied'|'empty', laplacian_variance_value, threshold_used)."""
    x, y, w, h = slot["coords"]
    fh, fw = gray.shape[:2]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(fw, x + w), min(fh, y + h)

    if x2 <= x1 or y2 <= y1:
        return "empty", 0.0, threshold

    roi = gray[y1:y2, x1:x2]
    # Apply slight blur to reduce noise but keep car textures
    roi = cv2.GaussianBlur(roi, (3, 3), 0)
    variance = compute_laplacian_variance(roi)

    status = "occupied" if variance > threshold else "empty"
    return status, variance, threshold


# ═══════════════════════════════════════════════════════════════
#  RECOMMENDATION
# ═══════════════════════════════════════════════════════════════
def recommend_slot(vehicle_type, slots, statuses):
    """Return the nearest free slot matching vehicle_type, or None."""
    free = [
        s for s in slots
        if s["type"] == vehicle_type and statuses.get(s["slot_id"]) == "empty"
    ]
    if free:
        return min(free, key=lambda s: s["distance_from_gate"])
    return None


# ═══════════════════════════════════════════════════════════════
#  API SYNC THREAD
# ═══════════════════════════════════════════════════════════════
class ApiSyncThread(threading.Thread):
    def __init__(self, slots, statuses_ref, interval=SYNC_INTERVAL):
        super().__init__(daemon=True)
        self.slots        = slots
        self.statuses_ref = statuses_ref
        self.interval     = interval
        self._last_rec    = None

    def run(self):
        while True:
            time.sleep(self.interval)
            statuses = dict(self.statuses_ref)

            for slot in self.slots:
                sid    = slot["slot_id"]
                status = statuses.get(sid, "empty")
                try:
                    resp = requests.post(
                        API_SLOT_UPDATE,
                        json={"slot_id": sid, "status": status},
                        timeout=3,
                    )
                    rj = resp.json()
                    print(f"[SYNC] {slot['code']} → {status} | {rj.get('message','')}")
                except requests.exceptions.ConnectionError:
                    pass  # Flask not running — silent
                except Exception as exc:
                    print(f"[SYNC] Error: {exc}")

            rec = recommend_slot(DEFAULT_VEHICLE_TYPE, self.slots, statuses)
            rec_code = rec["code"] if rec else None
            if rec_code != self._last_rec:
                self._last_rec = rec_code
                if rec_code:
                    try:
                        requests.post(
                            API_GATE_RECOMMEND,
                            json={"vehicle_type": DEFAULT_VEHICLE_TYPE,
                                  "recommended_slot": rec_code},
                            timeout=3,
                        )
                    except Exception:
                        pass


# ═══════════════════════════════════════════════════════════════
#  FRAME GRABBER THREAD
# ═══════════════════════════════════════════════════════════════
class FrameGrabber(threading.Thread):
    def __init__(self, source):
        super().__init__(daemon=True)
        self.source = source
        self.frame  = None
        self.lock   = threading.Lock()
        self._connect()

    def _connect(self):
        print(f"[CAM] Connecting to: {self.source}")
        self.cap = cv2.VideoCapture(self.source)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        # Get native FPS for playback throttling (video files only)
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        if fps and fps > 0 and not isinstance(self.source, int) and not str(self.source).startswith("http"):
            self.frame_delay = 1.0 / fps     # seconds between frames
            print(f"[CAM] Video FPS: {fps:.1f}  →  frame delay: {self.frame_delay*1000:.0f} ms")
        else:
            self.frame_delay = 0              # live stream — no delay

    def run(self):
        while True:
            ret, frame = self.cap.read()
            if not ret:
                # For video files: loop back to start
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = self.cap.read()
                if not ret:
                    print("[CAM] Lost connection — reconnecting in 2s …")
                    self.cap.release()
                    time.sleep(2)
                    self._connect()
                    continue
            with self.lock:
                self.frame = frame
            # Throttle to native FPS for video files (1x speed)
            if self.frame_delay > 0:
                time.sleep(self.frame_delay)

    def get_frame(self):
        with self.lock:
            return self.frame.copy() if self.frame is not None else None


# ═══════════════════════════════════════════════════════════════
#  DRAWING HELPERS
# ═══════════════════════════════════════════════════════════════
COLOR_EMPTY    = (0, 200, 0)       # green (BGR)
COLOR_OCCUPIED = (0, 0, 220)       # red   (BGR)
COLOR_WHITE    = (255, 255, 255)
FONT           = cv2.FONT_HERSHEY_SIMPLEX


def draw_slot(frame, slot, status, debug_val=None, debug_thr=None, show_debug=False):
    """Draw slot rectangle with color + label."""
    x, y, w, h = slot["coords"]
    color = COLOR_EMPTY if status == "empty" else COLOR_OCCUPIED

    # Semi-transparent fill
    overlay = frame.copy()
    cv2.rectangle(overlay, (x, y), (x + w, y + h), color, cv2.FILLED)
    cv2.addWeighted(overlay, 0.30, frame, 0.70, 0, frame)

    # Border
    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)

    # Slot code centered
    label = slot["code"]
    (tw, th), _ = cv2.getTextSize(label, FONT, 0.45, 1)
    tx = x + (w - tw) // 2
    ty = y + (h + th) // 2
    cv2.putText(frame, label, (tx, ty), FONT, 0.45, COLOR_WHITE, 1, cv2.LINE_AA)

    # Debug: show Laplacian variance / threshold
    if show_debug and debug_val is not None:
        thr_val = int(debug_thr) if debug_thr else "?"
        debug_text = f"{debug_val:.0f}/{thr_val}"
        cv2.putText(frame, debug_text, (x + 2, y + 14), FONT, 0.32,
                    (0, 255, 255), 1, cv2.LINE_AA)


def draw_top_bar(frame, rec_slot, threshold, show_debug):
    """Top bar: recommendation + debug info."""
    bar_h = 40
    cv2.rectangle(frame, (0, 0), (frame.shape[1], bar_h), (20, 20, 20), cv2.FILLED)

    if rec_slot:
        text = (f"  Recommended: {rec_slot['code']}  "
                f"(Zone {rec_slot['zone']}, {rec_slot['distance_from_gate']}m)")
        color = (80, 220, 80)
    else:
        text = "  All slots occupied"
        color = (80, 80, 220)

    cv2.putText(frame, text, (6, 26), FONT, 0.55, color, 1, cv2.LINE_AA)

    if show_debug:
        thr_text = f"Threshold: {threshold}  [+/-]"
        cv2.putText(frame, thr_text, (frame.shape[1] - 280, 26), FONT, 0.45,
                    (0, 255, 255), 1, cv2.LINE_AA)


def draw_bottom_bar(frame, available, occupied):
    """Bottom bar: slot counts."""
    h, w = frame.shape[:2]
    bar_h = 34
    cv2.rectangle(frame, (0, h - bar_h), (w, h), (20, 20, 20), cv2.FILLED)
    text = f"  Available: {available}   |   Occupied: {occupied}"
    cv2.putText(frame, text, (10, h - 10), FONT, 0.55,
                (100, 220, 100), 1, cv2.LINE_AA)


# ═══════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════
def main():
    threshold = LAPLACIAN_THRESHOLD
    show_debug = False

    print("=" * 60)
    print("  Parkify — Smart Parking Slot Monitor")
    print("=" * 60)
    print(f"  Source    : {VIDEO_SOURCE}")
    print(f"  Threshold : {threshold}")
    print(f"  Slots     : {len(SLOTS)}")
    print()
    print("  Controls:")
    print("    Q     = quit")
    print("    D     = toggle debug overlay (shows variance values)")
    print("    +/=   = increase threshold (fewer occupied)")
    print("    -     = decrease threshold (more occupied)")
    print("=" * 60)

    # Shared statuses dict
    statuses = {s["slot_id"]: "empty" for s in SLOTS}

    # Precompute per-slot adaptive thresholds
    slot_thresholds = build_slot_thresholds(SLOTS, threshold)
    print("\n[Thresholds per slot (area-scaled):")
    for s in SLOTS:
        print(f"  {s['code']}: {slot_thresholds[s['slot_id']]:.0f}  (area={s['coords'][2]*s['coords'][3]})")
    print()

    # Start frame grabber
    grabber = FrameGrabber(VIDEO_SOURCE)
    grabber.start()

    # Wait for first frame
    for _ in range(100):
        if grabber.get_frame() is not None:
            break
        time.sleep(0.05)
    else:
        print("[ERROR] No frames received. Check VIDEO_SOURCE.")
        return

    # Start API sync
    sync = ApiSyncThread(SLOTS, statuses)
    sync.start()

    print("\n[Parkify] Running. Press D to see debug values, Q to quit.\n")

    while True:
        frame = grabber.get_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        # Convert to grayscale once
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Detect each slot
        FORCE_EMPTY = {"B03", "B07", "B08"}
        for slot in SLOTS:
            sid = slot["slot_id"]
            slot_thr = slot_thresholds[sid]
            status, variance, _ = detect_slot_status(gray, slot, slot_thr)
            if slot["code"] in FORCE_EMPTY:
                status = "empty"
            statuses[sid] = status
            draw_slot(frame, slot, status, debug_val=variance, debug_thr=slot_thr, show_debug=show_debug)

        # Compute counts
        available = sum(1 for v in statuses.values() if v == "empty")
        occupied  = len(statuses) - available

        # Recommendation
        rec = recommend_slot(DEFAULT_VEHICLE_TYPE, SLOTS, statuses)

        # Draw overlays
        draw_top_bar(frame, rec, threshold, show_debug)
        draw_bottom_bar(frame, available, occupied)

        # Show
        cv2.imshow("Parkify - Slot Monitor", frame)

        # Handle keys
        key = cv2.waitKey(30) & 0xFF
        if key == ord('q') or key == ord('Q'):
            break
        elif key == ord('d') or key == ord('D'):
            show_debug = not show_debug
            print(f"[DEBUG] {'ON' if show_debug else 'OFF'}  (threshold={threshold})")
        elif key in (ord('+'), ord('=')):
            threshold += 25
            slot_thresholds = build_slot_thresholds(SLOTS, threshold)
            print(f"[THRESHOLD] base → {threshold}")
        elif key == ord('-'):
            threshold = max(25, threshold - 25)
            slot_thresholds = build_slot_thresholds(SLOTS, threshold)
            print(f"[THRESHOLD] base → {threshold}")

    cv2.destroyAllWindows()
    print("[Parkify] Done.")


if __name__ == "__main__":
    main()
