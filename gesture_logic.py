import math


FINGER_TIPS = (8, 12, 16, 20)
FINGER_PIPS = (6, 10, 14, 18)
SCROLL_REFERENCE_FPS = 30
MAX_SCROLL_ELAPSED_SECONDS = 0.1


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
