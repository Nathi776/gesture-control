# Gesture Control

Gesture Control uses a webcam and MediaPipe hand tracking to control scrolling and zooming. It displays the camera feed with hand landmarks and gesture status, and provides a small settings window for tuning gesture thresholds.

## Features

- Scroll up and down with finger gestures.
- Zoom in and out with an index-finger and thumb gesture.
- Optional fist-hold gesture to close the active window with `Alt+F4`.
- Pause/resume and quit hotkeys.
- Settings window with values saved to `settings.json`.
- Live HUD showing active/paused status, FPS, and the detected gesture.

## Gestures

| Gesture | Action |
| --- | --- |
| Index and middle fingers extended | Scroll up |
| Index, middle, and ring fingers extended | Scroll down |
| Index finger extended, thumb close to index | Zoom out |
| Index finger extended, thumb far from index | Zoom in |
| All fingers tucked; hold for the configured duration | Close the active window, if enabled |

The close gesture is disabled by default. Enable **Enable close gesture (Alt+F4)** in the settings window before using it. When enabled, it sends `Alt+F4` to the currently focused window, so save your work first.

## Hotkeys

| Hotkey | Action |
| --- | --- |
| `Ctrl+Alt+G` | Pause or resume gesture actions |
| `Ctrl+Alt+Q` | Quit the application |
| `Q` | Quit while the **Gesture Control** camera window is focused |

## Requirements

- Python with `pip`
- A webcam
- The `hand_landmarker.task` model file in the project directory, alongside `main.py`

The project dependencies are listed in `requirements.txt`. Tkinter is also required for the settings window.

## Setup on Windows

Open PowerShell in the project directory and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

If PowerShell prevents virtual-environment activation, use Command Prompt instead:

```bat
py -m venv .venv
.\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Settings

The settings window provides controls for scroll speed, zoom thresholds and interval, gesture confirmation frames, and close-gesture hold time. Click **Save settings** to write the current values to `settings.json`; the application also saves settings when it exits.

The camera defaults to device index `0`. The app uses that device automatically; camera selection and resolution controls are not currently available.

## Troubleshooting

- **Model file not found:** Ensure `hand_landmarker.task` is present beside `main.py`.
- **Camera will not open:** Check that a webcam is connected, is not being used by another application, and is allowed by Windows camera privacy settings.
- **Camera stops providing frames:** The controller reports the failure and exits, releasing its resources. Check the camera connection and restart the app.
- **Gestures are not recognized reliably:** Improve lighting, keep the hand in view, and adjust thresholds and confirmation settings in the settings window.
- **The fist gesture does not close a window:** Enable the close-gesture checkbox. The app does not send `Alt+F4` while this option is off.

## Tests

Run the unit tests from the project directory:

```powershell
python -m unittest discover -s tests -v
```
