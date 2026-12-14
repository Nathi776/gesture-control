import math
import unittest
from types import SimpleNamespace

from gesture_logic import fingers_up, is_fist, is_pinch_pose, scroll_increment


def make_hand(angle, extended):
    hand = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
    hand[0] = SimpleNamespace(x=0.0, y=0.0, z=0.0)
    hand[3] = SimpleNamespace(x=0.4, y=0.0, z=0.0)
    hand[4] = SimpleNamespace(x=0.2, y=0.0, z=0.0)

    for offset, (tip, pip) in enumerate(zip((8, 12, 16, 20), (6, 10, 14, 18))):
        direction = angle + offset * 0.03
        distance = math.cos(direction), math.sin(direction)
        pip_distance = 0.6
        tip_distance = 1.0 if extended else 0.4
        hand[pip] = SimpleNamespace(
            x=distance[0] * pip_distance,
            y=distance[1] * pip_distance,
            z=0.0,
        )
        hand[tip] = SimpleNamespace(
            x=distance[0] * tip_distance,
            y=distance[1] * tip_distance,
            z=0.0,
        )
    return hand


class GestureLogicTests(unittest.TestCase):
    def test_extended_fingers_are_detected_when_hand_is_rotated(self):
        self.assertEqual(fingers_up(make_hand(math.pi / 2, True)),
                         [False, True, True, True, True])

    def test_close_fist_is_not_rejected_just_because_tips_are_close(self):
        fingers = fingers_up(make_hand(math.pi / 4, False))
        self.assertTrue(is_fist(fingers))
        self.assertFalse(is_pinch_pose(fingers, 2.0, 3.5))

    def test_extended_thumb_pinch_is_not_a_fist_and_cancels_close(self):
        fingers = [True, False, False, False, False]
        self.assertFalse(is_fist(fingers))
        self.assertTrue(is_pinch_pose(fingers, 2.0, 3.5))

    def test_scroll_rate_is_consistent_at_30_and_60_fps(self):
        totals = []
        for fps in (30, 60):
            remainder = 0.0
            total_steps = 0
            for _ in range(fps):
                steps, remainder = scroll_increment(25, 1 / fps, remainder)
                total_steps += steps
            totals.append(total_steps)
        self.assertEqual(totals, [750, 750])

    def test_scroll_does_not_catch_up_after_a_long_frame_stall(self):
        steps, remainder = scroll_increment(25, 1.0, 0.0)
        self.assertEqual(steps, 75)
        self.assertEqual(remainder, 0.0)


if __name__ == "__main__":
    unittest.main()
