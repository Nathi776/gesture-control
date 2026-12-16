import os


def require_model_file(model_path):
    if not os.path.isfile(model_path):
        raise FileNotFoundError(
            f"Hand landmarker model not found: {model_path}. "
            "Place hand_landmarker.task next to main.py."
        )


def require_camera_open(camera, camera_index):
    if not camera.isOpened():
        raise RuntimeError(
            f"Could not open camera {camera_index}. Check that it is connected, "
            "not in use by another application, and allowed by your camera "
            "privacy settings."
        )
