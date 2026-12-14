import json
import os
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

import math
import pyautogui

import tkinter as tk

from pynput import keyboard

pyautogui.PAUSE = 0

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "hand_landmarker.task")

FINGER_TIPS = [8, 12, 16, 20]
FINGER_PIPS = [6, 10, 14, 18]

# --- Virtual Mouse Constants ---
SCREEN_W, SCREEN_H = pyautogui.size()
MOUSE_SMOOTHING = 0.15  # Lower = smoother but slower, Higher = more responsive but jittery (0.1 to 0.3 is ideal)
CLICK_THRESHOLD_CM = 3.5 # Distance between thumb and index to trigger a click
CLICK_COOLDOWN = 0.2     # Seconds to wait before allowing another click

# Add to your SAVED_NAMES list so it persists in settings.json
SAVED_NAMES = ["SCROLL_AMOUNT", "ZOOM_OUT_BELOW", "ZOOM_IN_ABOVE", 
               "ZOOM_INTERVAL", "CONFIRM_FRAMES", "CLOSE_HOLD", 
               "MOUSE_SMOOTHING", "CLICK_THRESHOLD_CM"]

# Helper functions for smooth mouse movement
def map_value(value, in_min, in_max, out_min, out_max):
    """Maps a value from one range to another."""
    return (value - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

def lerp(start, end, t):
    """Linear interpolation for smoothing."""
    return start + (end - start) * t

# Mouse state variables
mouse_x, mouse_y = SCREEN_W // 2, SCREEN_H // 2
was_pinched = False
last_click_time = 0.0

def fingers_up(hand):
    fingers = []

    # Thumb: is the tip farther from the pinky base than the thumb's middle joint?
    thumb_tip = hand[4]
    thumb_ip = hand[3]
    pinky_base = hand[17]
    d_tip = math.hypot(thumb_tip.x - pinky_base.x, thumb_tip.y - pinky_base.y)
    d_ip = math.hypot(thumb_ip.x - pinky_base.x, thumb_ip.y - pinky_base.y)
    fingers.append(d_tip > d_ip)

    # Other four fingers: is the tip above the middle joint?
    for tip, pip in zip(FINGER_TIPS, FINGER_PIPS):
        fingers.append(hand[tip].y < hand[pip].y)

    return fingers

def pinch_distance(world):
    a, b = world[4], world[8]
    return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))

def classify(fingers, dist_cm):
    index, middle, ring, pinky = fingers[1:]
    if index and middle and not ring and not pinky:
        return "up"
    if index and middle and ring and not pinky:
        return "down"
    if index and not middle and not ring and not pinky:
        if dist_cm < ZOOM_OUT_BELOW:
            return "zoom_out"
        if dist_cm > ZOOM_IN_ABOVE:
            return "zoom_in"

    return None

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

options = vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
    running_mode=vision.RunningMode.VIDEO,
    num_hands=1,
    min_hand_detection_confidence=0.7,
    min_hand_presence_confidence=0.7,
    min_tracking_confidence=0.7,
)
landmarker = vision.HandLandmarker.create_from_options(options)

cap = cv2.VideoCapture(0)

SCROLL_AMOUNT = 25
CONFIRM_FRAMES = 6
STOP_FRAMES = 6

ZOOM_OUT_BELOW = 3.0
ZOOM_IN_ABOVE = 9.5
ZOOM_AMOUNT = 120
ZOOM_INTERVAL = 0.15
last_zoom = 0.0

LABELS = {
    "up": "SCROLL UP",
    "down": "SCROLL DOWN",
    "zoom_in": "ZOOM IN",
    "zoom_out": "ZOOM OUT",
}

CLOSE_ENABLED = False
CLOSE_HOLD = 1.5
CLOSE_COOLDOWN = 4.0
FIST_GRACE = 0.3

fist_start = None
last_fist_seen = 0.0
last_close = 0.0
fist_armed = True

mode = None
candidate = None
candidate_count = 0

SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
SAVED_NAMES = ["SCROLL_AMOUNT", "ZOOM_OUT_BELOW", "ZOOM_IN_ABOVE",
               "ZOOM_INTERVAL", "CONFIRM_FRAMES", "CLOSE_HOLD"]


def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        return
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        print("Could not read settings file, using defaults")
        return
    for name in SAVED_NAMES:
        if name in data:
            try:
                globals()[name] = type(globals()[name])(data[name])
            except (TypeError, ValueError):
                pass


def save_settings():
    data = {name: globals()[name] for name in SAVED_NAMES}
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f, indent=2)
    print("Settings saved")

enabled = True
running = True

def toggle():
    global enabled
    enabled = not enabled
    print("Gesture ON" if enabled else "Gestures PAUSED")

def stop():
    global running
    running = False

hotkeys = keyboard.GlobalHotKeys({
    "<ctrl>+<alt>+g": toggle,
    "<ctrl>+<alt>+q": stop,
})
hotkeys.start()

load_settings()

root = tk.Tk()
root.title("Gesture Settings")
root.protocol("WM_DELETE_WINDOW", stop)


def add_slider(label, name, low, high, step):
    def on_change(value):
        globals()[name] = type(globals()[name])(float(value))

    scale = tk.Scale(root, label=label, from_=low, to=high, resolution=step,
                     orient="horizontal", length=320, command=on_change)
    scale.set(globals()[name])
    scale.pack(padx=10, pady=4)


add_slider("Scroll speed", "SCROLL_AMOUNT", 5, 100, 1)
add_slider("Zoom out below (cm)", "ZOOM_OUT_BELOW", 1, 6, 0.5)
add_slider("Zoom in above (cm)", "ZOOM_IN_ABOVE", 7, 14, 0.5)
add_slider("Zoom interval (seconds)", "ZOOM_INTERVAL", 0.05, 0.5, 0.05)
add_slider("Gesture hold before acting (frames)", "CONFIRM_FRAMES", 3, 15, 1)
add_slider("Close hold time (seconds)", "CLOSE_HOLD", 1, 4, 0.5)

close_var = tk.BooleanVar(value=CLOSE_ENABLED)
tk.Checkbutton(root, text="Enable close gesture (Alt+F4)",
               variable=close_var).pack(pady=8)
tk.Button(root, text="Save settings", command=save_settings).pack(pady=4)

try:

    while running:
        success, frame = cap.read()
        if not success:
            print("Could not read from camera")
            break

        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = int(time.monotonic() * 1000)
        result = landmarker.detect_for_video(mp_image, timestamp_ms)

        seen = None
        is_fist = False
        if result.hand_landmarks:
            for i, hand in enumerate(result.hand_landmarks):
                points = [(int(lm.x * w), int(lm.y * h)) for lm in hand]
                for a, b in HAND_CONNECTIONS:
                    cv2.line(frame, points[a], points[b], (0, 255, 0), 2)
                for p in points:
                    cv2.circle(frame, p, 4, (0, 0, 255), -1)

                fingers = fingers_up(hand)
                label = "".join("1" if f else "0" for f in fingers)
                is_fist = not any(fingers)
                cv2.putText(frame, label, (10, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

                world = result.hand_world_landmarks[i]
                dist_cm = pinch_distance(world) * 100
                cv2.putText(frame, f"pinch {dist_cm:.1f} cm", (10, 120),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

                seen = classify(fingers, dist_cm)

        if not enabled:
            seen = None
            is_fist = False

        if seen == candidate:
            candidate_count += 1
        else:
            candidate = seen
            candidate_count = 1

        if candidate is not None and candidate_count >= CONFIRM_FRAMES:
            mode = candidate
        elif candidate is None and candidate_count >= STOP_FRAMES:
            mode = None

        if mode is not None and seen == mode:
            if mode == "up":
                pyautogui.scroll(SCROLL_AMOUNT)
            elif mode == "down":
                pyautogui.scroll(-SCROLL_AMOUNT)
            elif time.time() - last_zoom > ZOOM_INTERVAL:
                last_zoom = time.time()
                pyautogui.keyDown("ctrl")
                try:
                    pyautogui.scroll(ZOOM_AMOUNT if mode == "zoom_in" else -ZOOM_AMOUNT)
                finally:
                    pyautogui.keyUp("ctrl")

        if mode is not None:
            cv2.putText(frame, LABELS[mode], (10, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        elif seen is not None:
            cv2.putText(frame, f"READY {LABELS[seen]}", (10, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 165, 255), 2)
        
        if not enabled:
            cv2.putText(frame, "PAUSED (Ctrl+Alt+G)", (10, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)


        now = time.time()
        if is_fist:
            last_fist_seen = now
        released = now - last_fist_seen > FIST_GRACE
        in_cooldown = now - last_close < CLOSE_COOLDOWN

        if released:
            fist_armed = True

        if is_fist and fist_armed and not in_cooldown:
            if fist_start is None:
                fist_start = now
        elif fist_start is not None and released:
            fist_start = None

        if fist_start is not None:
            held = now - fist_start
            bar = int(min(held / CLOSE_HOLD, 1) * 200)
            cv2.rectangle(frame, (10, 150), (210, 170), (255, 255, 255), 2)
            cv2.rectangle(frame, (10, 150), (10 + bar, 170), (0, 0, 255), -1)
            cv2.putText(frame, "CLOSING...", (10, 200),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            if held >= CLOSE_HOLD:
                if CLOSE_ENABLED:
                    pyautogui.hotkey("alt", "f4")
                else:
                    print("TEST: would close the active window now")
                last_close = now
                fist_start = None
                fist_armed = False

        cv2.imshow("Gesture Control", frame)

        CLOSE_ENABLED = close_var.get()
        root.update()

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:
    cap.release()
    cv2.destroyAllWindows()
    hotkeys.stop()
    save_settings()
    root.destroy()