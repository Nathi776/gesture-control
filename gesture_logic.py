import math


FINGER_TIPS = (8, 12, 16, 20)
FINGER_PIPS = (6, 10, 14, 18)
SCROLL_REFERENCE_FPS = 30
MAX_SCROLL_ELAPSED_SECONDS = 0.1
FPS_SMOOTHING = 0.1


class ModeConfirmationState:
    def __init__(self):
        self.mode = None
        self.candidate = None
        self.candidate_count = 0

    def update(self, seen, confirm_frames, stop_frames):
        if seen == self.candidate:
            self.candidate_count += 1
        else:
            self.candidate = seen
            self.candidate_count = 1

        if self.candidate is not None and self.candidate_count >= confirm_frames:
            self.mode = self.candidate
        elif self.candidate is None and self.candidate_count >= stop_frames:
            self.mode = None

        return self.mode


class CloseGestureState:
    def __init__(self):
        self.fist_start = None
        self.last_fist_seen = None
        self.last_close = None
        self.armed = True

    def update(self, now, is_fist, is_pinching, hold_seconds, cooldown, grace):
        if is_pinching:
            self.fist_start = None
            self.armed = True
        if is_fist:
            self.last_fist_seen = now

        released = (
            self.last_fist_seen is None
            or now - self.last_fist_seen > grace
        )
        in_cooldown = (
            self.last_close is not None
            and now - self.last_close < cooldown
        )

        if released:
            self.armed = True

        if is_fist and self.armed and not in_cooldown:
            if self.fist_start is None:
                self.fist_start = now
        elif self.fist_start is not None and released:
            self.fist_start = None

        if self.fist_start is None:
            return None, False

        held = now - self.fist_start
        if held >= hold_seconds:
            self.last_close = now
            self.fist_start = None
            self.armed = False
            return held, True

        return held, False


def _distance(a, b):
    return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))


def fingers_up(hand):
    wrist = hand[0]
    pinky_base = hand[17]
    fingers = [
        _distance(hand[4], pinky_base) > _distance(hand[3], pinky_base)
    ]
    fingers.extend(
        _distance(hand[tip], wrist) > _distance(hand[pip], wrist)
        for tip, pip in zip(FINGER_TIPS, FINGER_PIPS)
    )
    return fingers


def is_fist(fingers):
    if len(fingers) != 5:
        raise ValueError("Expected thumb and four finger states")
    return not any(fingers)


def is_pinch_pose(fingers, pinch_distance_cm, pinch_exclusion_cm):
    if len(fingers) != 5:
        raise ValueError("Expected thumb and four finger states")
    return fingers[0] and pinch_distance_cm < pinch_exclusion_cm


def scroll_increment(scroll_amount, elapsed_seconds, remainder):
    elapsed = min(max(elapsed_seconds, 0.0), MAX_SCROLL_ELAPSED_SECONDS)
    total = remainder + scroll_amount * SCROLL_REFERENCE_FPS * elapsed
    steps = math.trunc(total)
    return steps, total - steps


def smooth_fps(previous_fps, elapsed_seconds):
    if elapsed_seconds <= 0:
        return previous_fps
    instant_fps = 1.0 / elapsed_seconds
    if previous_fps <= 0:
        return instant_fps
    return previous_fps + FPS_SMOOTHING * (instant_fps - previous_fps)
