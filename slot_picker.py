"""
slot_picker.py  —  Parkify Line-Based Slot Picker
==================================================
Pick parking slots by drawing straight separator lines only.
Then press G to auto-generate slot rectangles between lines.

Controls:
  Click + drag  -> draw one separator line
  G             -> generate slots from drawn lines
  Z             -> undo last line
  C             -> clear all lines + slots
  Q             -> quit and print final SLOTS list
"""

import os
import sys
import cv2
import numpy as np
import json

# Video file — resolved relative to this script's folder
_SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
VIDEO_SOURCE = os.path.join(_SCRIPT_DIR, "parking_lot.mp4.mp4")
SLOTS_OUTPUT_JSON = os.path.join(_SCRIPT_DIR, "slots_manual.json")

# ── State ──────────────────────────────────────────────────────
separator_lines = []   # list of (x1, y1, x2, y2)
slots = []             # generated list of (x, y, w, h)

drawing = False
start_pt = (0, 0)
current_pt = (0, 0)
frame_orig = None      # clean copy — never drawn on

# ── Tuning for generation from drawn lines ─────────────────────
ROW_CLUSTER_GAP = 55
X_MERGE_GAP = 22
MIN_SLOT_WIDTH = 45
MAX_SLOT_WIDTH = 230
MIN_SLOT_HEIGHT = 32
MAX_ROWS = 3


def slot_code(index):
    zone = chr(ord('A') + index // 10)
    num  = (index % 10) + 1
    return f"{zone}{num:02d}"


def merge_close_positions(values, min_gap):
    if not values:
        return []
    values = sorted(values)
    merged = [values[0]]
    for v in values[1:]:
        if abs(v - merged[-1]) <= min_gap:
            merged[-1] = int((merged[-1] + v) / 2)
        else:
            merged.append(v)
    return merged


def line_x_at_y(x1, y1, x2, y2, y):
    if y2 == y1:
        return None
    t = (y - y1) / float(y2 - y1)
    return x1 + t * (x2 - x1)


def cluster_rows(y_values, gap=ROW_CLUSTER_GAP, max_rows=MAX_ROWS):
    if not y_values:
        return []
    y_values = sorted(y_values)
    groups = [[y_values[0]]]
    for y in y_values[1:]:
        if abs(y - groups[-1][-1]) <= gap:
            groups[-1].append(y)
        else:
            groups.append([y])
    groups = sorted(groups, key=len, reverse=True)[:max_rows]
    centers = [int(sum(g) / len(g)) for g in groups]
    return sorted(centers)


def generate_slots_from_lines(lines, frame_shape):
    """Generate slot rectangles from straight separator lines."""
    h, w = frame_shape[:2]
    if len(lines) < 4:
        return []

    # Keep only separator-like lines (mostly vertical/diagonal).
    sep = []
    for x1, y1, x2, y2 in lines:
        dx = float(x2 - x1)
        dy = float(y2 - y1)
        length = (dx * dx + dy * dy) ** 0.5
        if length < 25:
            continue
        angle = abs(np.degrees(np.arctan2(dy, dx)))
        if 35 <= angle <= 145:
            sep.append((x1, y1, x2, y2))

    if len(sep) < 4:
        return []

    row_centers = cluster_rows([(y1 + y2) // 2 for x1, y1, x2, y2 in sep])
    if not row_centers:
        return []

    inferred = []
    for rix, y_mid in enumerate(row_centers, start=1):
        row_half = 46 if y_mid > int(h * 0.55) else 34
        by1 = max(0, y_mid - row_half)
        by2 = min(h, y_mid + row_half)
        if by2 - by1 < MIN_SLOT_HEIGHT:
            continue

        xs = []
        for x1, y1, x2, y2 in sep:
            low, high = min(y1, y2), max(y1, y2)
            if high < by1 or low > by2:
                continue
            xx = line_x_at_y(x1, y1, x2, y2, y_mid)
            if xx is not None:
                xs.append(int(xx))
        xs = [x for x in xs if 0 <= x < w]
        xs = merge_close_positions(xs, X_MERGE_GAP)
        if len(xs) < 2:
            continue

        six = 1
        for xa, xb in zip(xs[:-1], xs[1:]):
            left = xa + 2
            right = xb - 2
            sw = right - left
            sh = by2 - by1
            if sw < MIN_SLOT_WIDTH or sw > MAX_SLOT_WIDTH or sh < MIN_SLOT_HEIGHT:
                continue
            inferred.append((left, by1, sw, sh, rix, six))
            six += 1

    # Sort top-to-bottom then left-to-right and strip metadata.
    inferred = sorted(inferred, key=lambda t: (t[1], t[0]))
    return [(x, y, ww, hh) for (x, y, ww, hh, _, _) in inferred]


def redraw(canvas):
    """Redraw lines, generated slots, and current line."""
    for x1, y1, x2, y2 in separator_lines:
        cv2.line(canvas, (x1, y1), (x2, y2), (255, 220, 0), 2, cv2.LINE_AA)

    for i, (x, y, w, h) in enumerate(slots):
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 220, 80), 2)
        cv2.putText(
            canvas, slot_code(i), (x + 4, y + 18),
            cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA
        )

    if drawing:
        sx, sy = start_pt
        ex, ey = current_pt
        cv2.line(canvas, (sx, sy), (ex, ey), (0, 180, 255), 2, cv2.LINE_AA)

    # HUD
    h, w = canvas.shape[:2]
    cv2.rectangle(canvas, (0, h - 52), (w, h), (20, 20, 20), cv2.FILLED)
    cv2.putText(canvas,
                f"  Lines: {len(separator_lines)}   Slots: {len(slots)}",
                (8, h - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                (160, 220, 160), 1, cv2.LINE_AA)
    cv2.putText(canvas,
                "  Draw line: mouse drag  |  G=generate  Z=undo line  C=clear  Q=finish",
                (8, h - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (160, 220, 160), 1, cv2.LINE_AA)


def mouse_cb(event, x, y, flags, param):
    global drawing, start_pt, current_pt, frame_orig

    if event == cv2.EVENT_LBUTTONDOWN:
        drawing  = True
        start_pt = (x, y)
        current_pt = (x, y)

    elif event == cv2.EVENT_MOUSEMOVE and drawing:
        current_pt = (x, y)
        canvas = frame_orig.copy()
        redraw(canvas)
        cv2.imshow("Slot Picker", canvas)

    elif event == cv2.EVENT_LBUTTONUP and drawing:
        drawing = False
        sx, sy = start_pt
        ex, ey = x, y
        length = ((ex - sx) ** 2 + (ey - sy) ** 2) ** 0.5
        if length > 8:  # ignore tiny accidental lines
            separator_lines.append((sx, sy, ex, ey))
            slots.clear()  # regenerate after edits
            print(f"  [LINE {len(separator_lines):02d}] ({sx},{sy}) -> ({ex},{ey})")
        canvas = frame_orig.copy()
        redraw(canvas)
        cv2.imshow("Slot Picker", canvas)


def print_slots():
    print("\n" + "═" * 60)
    print("# ── Copy this into parking_detection.py ──────────────────")
    print("SLOTS = [")
    for i, (x, y, w, h) in enumerate(slots):
        code = slot_code(i)
        zone = code[0]
        print(f'    {{')
        print(f'        "slot_id":            {i + 1},')
        print(f'        "code":               "{code}",')
        print(f'        "zone":               "{zone}",')
        print(f'        "type":               "car",')
        print(f'        "distance_from_gate": {(i + 1) * 2},')
        print(f'        "coords":             ({x}, {y}, {w}, {h}),')
        print(f'    }},')
    print("]")
    print("═" * 60)


def save_slots_json(path):
    payload = []
    for i, (x, y, w, h) in enumerate(slots):
        code = slot_code(i)
        payload.append({
            "slot_id": i + 1,
            "code": code,
            "zone": code[0],
            "type": "car",
            "distance_from_gate": (i + 1) * 2,
            "coords": [int(x), int(y), int(w), int(h)],
        })
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"[Slot Picker] Saved {len(payload)} slots -> {path}")


# ── Main ───────────────────────────────────────────────────────
# Allow overriding via command-line argument: python slot_picker.py path/to/video.mp4
if len(sys.argv) > 1:
    VIDEO_SOURCE = os.path.abspath(sys.argv[1])

print(f"[Slot Picker] Opening: {VIDEO_SOURCE}")
cap = cv2.VideoCapture(VIDEO_SOURCE)
if not cap.isOpened():
    raise SystemExit(
        f"[ERROR] Cannot open video: {VIDEO_SOURCE}\n"
        f"        File exists: {os.path.exists(VIDEO_SOURCE)}\n"
        f"        Try: pip install opencv-python --upgrade"
    )

ret, frame_orig = cap.read()
cap.release()
if not ret:
    raise SystemExit("[ERROR] Could not read first frame.")

print(f"[Slot Picker] Frame size: {frame_orig.shape[1]}×{frame_orig.shape[0]}")
print("[Slot Picker] Draw straight separator lines (mouse drag).")
print("[Slot Picker] Press G to generate slot rectangles from lines.")
print("[Slot Picker] Z = undo line  |  C = clear all  |  Q = quit & print\n")

cv2.namedWindow("Slot Picker", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Slot Picker", min(frame_orig.shape[1], 1280),
                                min(frame_orig.shape[0],  720))
cv2.setMouseCallback("Slot Picker", mouse_cb)

canvas = frame_orig.copy()
redraw(canvas)
cv2.imshow("Slot Picker", canvas)

while True:
    key = cv2.waitKey(20) & 0xFF

    if key == ord('q') or key == ord('Q'):
        break

    elif key == ord('g') or key == ord('G'):
        slots = generate_slots_from_lines(separator_lines, frame_orig.shape)
        print(f"  [GEN] Generated {len(slots)} slots from {len(separator_lines)} lines.")
        canvas = frame_orig.copy()
        redraw(canvas)
        cv2.imshow("Slot Picker", canvas)

    elif key == ord('z') or key == ord('Z'):
        if separator_lines:
            removed = separator_lines.pop()
            slots.clear()
            print(f"  [UNDO] Removed line: {removed}")
            canvas = frame_orig.copy()
            redraw(canvas)
            cv2.imshow("Slot Picker", canvas)

    elif key == ord('c') or key == ord('C'):
        separator_lines.clear()
        slots.clear()
        print("  [CLEAR] Cleared all lines and generated slots.")
        canvas = frame_orig.copy()
        redraw(canvas)
        cv2.imshow("Slot Picker", canvas)

cv2.destroyAllWindows()
save_slots_json(SLOTS_OUTPUT_JSON)
print_slots()
