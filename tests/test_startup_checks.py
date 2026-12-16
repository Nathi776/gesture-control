import tempfile
import unittest
from pathlib import Path

from startup_checks import require_camera_open, require_model_file


class FakeCamera:
    def __init__(self, opened):
        self.opened = opened

    def isOpened(self):
        return self.opened


class StartupCheckTests(unittest.TestCase):
    def test_existing_model_file_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "hand_landmarker.task"
            model_path.touch()
            require_model_file(str(model_path))

    def test_missing_model_file_reports_expected_path(self):
        missing_path = "missing-hand-landmarker.task"
        with self.assertRaisesRegex(FileNotFoundError, missing_path):
            require_model_file(missing_path)

    def test_camera_that_did_not_open_reports_camera_index(self):
        with self.assertRaisesRegex(RuntimeError, "camera 0"):
            require_camera_open(FakeCamera(False), 0)

    def test_open_camera_is_accepted(self):
        require_camera_open(FakeCamera(True), 0)


if __name__ == "__main__":
    unittest.main()
