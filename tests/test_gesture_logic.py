import math
import unittest
from types import SimpleNamespace

from gesture_logic import (
    CloseGestureState,
    ModeConfirmationState,
    fingers_up,
    is_fist,
    is_pinch_pose,
    scroll_increment,
    smooth_fps,
)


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
    def test_smoothed_fps_updates_from_elapsed_time(self):
        fps = smooth_fps(0.0, 0.02)
        self.assertAlmostEqual(fps, 50.0)
        fps = smooth_fps(fps, 0.04)
        self.assertAlmostEqual(fps, 47.5)

    def test_mode_requires_confirmation_and_stop_frames(self):
        state = ModeConfirmationState()
        self.assertIsNone(state.update("up", 3, 2))
        self.assertIsNone(state.update("up", 3, 2))
        self.assertEqual(state.update("up", 3, 2), "up")
        self.assertEqual(state.update(None, 3, 2), "up")
        self.assertIsNone(state.update(None, 3, 2))

    def test_close_triggers_only_after_hold_duration(self):
        state = CloseGestureState()
        self.assertEqual(state.update(10.0, True, False, 1.5, 4.0, 0.3),
                         (0.0, False))
        held, triggered = state.update(11.49, True, False, 1.5, 4.0, 0.3)
        self.assertAlmostEqual(held, 1.49)
        self.assertFalse(triggered)
        held, triggered = state.update(11.5, True, False, 1.5, 4.0, 0.3)
        self.assertAlmostEqual(held, 1.5)
        self.assertTrue(triggered)

    def test_close_grace_preserves_hold_but_release_resets_it(self):
        state = CloseGestureState()
        state.update(10.0, True, False, 1.5, 4.0, 0.3)
        held, triggered = state.update(10.2, False, False, 1.5, 4.0, 0.3)
        self.assertAlmostEqual(held, 0.2)
        self.assertFalse(triggered)
        held, triggered = state.update(10.31, False, False, 1.5, 4.0, 0.3)
        self.assertIsNone(held)
        self.assertFalse(triggered)

    def test_pinch_cancels_close_hold(self):
        state = CloseGestureState()
        state.update(10.0, True, False, 1.5, 4.0, 0.3)
        held, triggered = state.update(10.2, False, True, 1.5, 4.0, 0.3)
        self.assertIsNone(held)
        self.assertFalse(triggered)
        held, triggered = state.update(10.3, True, False, 1.5, 4.0, 0.3)
        self.assertEqual((held, triggered), (0.0, False))

    def test_close_cooldown_blocks_retrigger(self):
        state = CloseGestureState()
        state.update(10.0, True, False, 1.0, 4.0, 0.3)
        _, triggered = state.update(11.0, True, False, 1.0, 4.0, 0.3)
        self.assertTrue(triggered)
        held, triggered = state.update(11.4, False, False, 1.0, 4.0, 0.3)
        self.assertIsNone(held)
        self.assertFalse(triggered)
        held, triggered = state.update(14.9, False, False, 1.0, 4.0, 0.3)
        self.assertIsNone(held)
        self.assertFalse(triggered)
        held, triggered = state.update(15.0, True, False, 1.0, 4.0, 0.3)
        self.assertEqual((held, triggered), (0.0, False))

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
