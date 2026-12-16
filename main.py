from contextlib import ExitStack
import json
import os
import time
import math
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

import pyautogui

import tkinter as tk

from pynput import keyboard
from gesture_logic import (
    CloseGestureState,
    ModeConfirmationState,
    fingers_up,
    is_fist,
    is_pinch_pose,
    scroll_increment,
    smooth_fps,
)
from startup_checks import require_camera_open, require_model_file

pyautogui.PAUSE = 0

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "hand_landmarker.task")
CAMERA_INDEX = 0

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

SCROLL_AMOUNT = 25
CONFIRM_FRAMES = 6
STOP_FRAMES = 6

ZOOM_OUT_BELOW = 3.0
ZOOM_IN_ABOVE = 9.5
ZOOM_AMOUNT = 120
ZOOM_INTERVAL = 0.15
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
FIST_PINCH_EXCLUSION_CM = 3.5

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

def add_slider(root, label, name, low, high, step):
    def on_change(value):
        globals()[name] = type(globals()[name])(float(value))

    scale = tk.Scale(root, label=label, from_=low, to=high, resolution=step,
                     orient="horizontal", length=320, command=on_change)
    scale.set(globals()[name])
    scale.pack(padx=10, pady=4)


def main():
    global running, enabled, CLOSE_ENABLED

    running = True
    enabled = True
    load_settings()
    require_model_file(MODEL_PATH)

    with ExitStack() as cleanup:
        cleanup.callback(save_settings)

        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.7,
            min_hand_presence_confidence=0.7,
            min_tracking_confidence=0.7,
        )
        landmarker = vision.HandLandmarker.create_from_options(options)
        cleanup.callback(landmarker.close)

        cap = cv2.VideoCapture(CAMERA_INDEX)
        cleanup.callback(cap.release)
        cleanup.callback(cv2.destroyAllWindows)
        require_camera_open(cap, CAMERA_INDEX)

        hotkeys = keyboard.GlobalHotKeys({
            "<ctrl>+<alt>+g": toggle,
            "<ctrl>+<alt>+q": stop,
        })
        cleanup.callback(hotkeys.stop)
        hotkeys.start()

        root = tk.Tk()
        cleanup.callback(root.destroy)
        root.title("Gesture Settings")
        root.protocol("WM_DELETE_WINDOW", stop)

        add_slider(root, "Scroll speed", "SCROLL_AMOUNT", 5, 100, 1)
        add_slider(root, "Zoom out below (cm)", "ZOOM_OUT_BELOW", 1, 6, 0.5)
        add_slider(root, "Zoom in above (cm)", "ZOOM_IN_ABOVE", 7, 14, 0.5)
        add_slider(root, "Zoom interval (seconds)", "ZOOM_INTERVAL", 0.05, 0.5, 0.05)
        add_slider(root, "Gesture hold before acting (frames)", "CONFIRM_FRAMES", 3, 15, 1)
        add_slider(root, "Close hold time (seconds)", "CLOSE_HOLD", 1, 4, 0.5)

        close_var = tk.BooleanVar(value=CLOSE_ENABLED)
        tk.Checkbutton(root, text="Enable close gesture (Alt+F4)",
                       variable=close_var).pack(pady=8)
        tk.Button(root, text="Save settings", command=save_settings).pack(pady=4)

        last_zoom = 0.0
        close_state = CloseGestureState()
        mode_state = ModeConfirmationState()
        scroll_remainder = 0.0
        previous_scroll_mode = None
        last_frame_time = time.monotonic()
        fps = 0.0

        while running:
            success, frame = cap.read()
            if not success:
                print(
                    f"Camera {CAMERA_INDEX} stopped returning frames. "
                    "Check the connection and restart the controller."
                )
                break

            now = time.monotonic()
            elapsed = now - last_frame_time
            last_frame_time = now
            fps = smooth_fps(fps, elapsed)

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = landmarker.detect_for_video(mp_image, int(now * 1000))

            seen = None
            is_fist_pose = False
            is_pinching = False
            if result.hand_landmarks:
                for i, hand in enumerate(result.hand_landmarks):
                    points = [(int(lm.x * w), int(lm.y * h)) for lm in hand]
                    for a, b in HAND_CONNECTIONS:
                        cv2.line(frame, points[a], points[b], (0, 255, 0), 2)
                    for p in points:
                        cv2.circle(frame, p, 4, (0, 0, 255), -1)

                    world = result.hand_world_landmarks[i]
                    fingers = fingers_up(world)
                    label = "".join("1" if f else "0" for f in fingers)
                    dist_cm = pinch_distance(world) * 100
                    is_pinching = is_pinch_pose(
                        fingers, dist_cm, FIST_PINCH_EXCLUSION_CM
                    )
                    is_fist_pose = is_fist(fingers)
                    cv2.putText(frame, label, (10, 40),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    cv2.putText(frame, f"pinch {dist_cm:.1f} cm", (10, 120),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

                    seen = classify(fingers, dist_cm)

            if not enabled:
                seen = None
                is_fist_pose = False

            mode = mode_state.update(seen, CONFIRM_FRAMES, STOP_FRAMES)

            scroll_mode = mode if mode in ("up", "down") and seen == mode else None
            if scroll_mode != previous_scroll_mode:
                scroll_remainder = 0.0
            if scroll_mode is not None:
                direction = 1 if scroll_mode == "up" else -1
                steps, scroll_remainder = scroll_increment(
                    direction * SCROLL_AMOUNT, elapsed, scroll_remainder
                )
                if steps:
                    pyautogui.scroll(steps)

            previous_scroll_mode = scroll_mode

            if mode in ("zoom_in", "zoom_out") and seen == mode:
                if now - last_zoom >= ZOOM_INTERVAL:
                    last_zoom = now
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

            status = "PAUSED" if not enabled else "ACTIVE"
            status_color = (0, 0, 255) if not enabled else (0, 255, 0)
            hud_gesture = "NONE"
            if mode is not None:
                hud_gesture = LABELS[mode]
            elif seen is not None:
                hud_gesture = f"READY {LABELS[seen]}"
            cv2.rectangle(frame, (10, h - 70), (310, h - 10),
                          (25, 25, 25), -1)
            cv2.putText(frame, f"{status} | FPS {fps:.1f}",
                        (20, h - 46), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, status_color, 2)
            cv2.putText(frame, f"GESTURE: {hud_gesture}",
                        (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX,
                        0.55, (255, 255, 255), 1)

            held, close_triggered = close_state.update(
                now, is_fist_pose, is_pinching,
                CLOSE_HOLD, CLOSE_COOLDOWN, FIST_GRACE,
            )
            if held is not None:
                bar = int(min(held / CLOSE_HOLD, 1) * 200)
                cv2.rectangle(frame, (10, 150), (210, 170), (255, 255, 255), 2)
                cv2.rectangle(frame, (10, 150), (10 + bar, 170), (0, 0, 255), -1)
                cv2.putText(frame, "CLOSING...", (10, 200),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

            if close_triggered:
                if CLOSE_ENABLED:
                    pyautogui.hotkey("alt", "f4")
                else:
                    print("TEST: would close the active window now")

            cv2.imshow("Gesture Control", frame)
            CLOSE_ENABLED = close_var.get()
            root.update()

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break


if __name__ == "__main__":
    main()
