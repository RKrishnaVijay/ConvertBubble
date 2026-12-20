"""Pure maths for the widget (no Qt), so it can be unit-tested.

Angles are in degrees, Qt style: 0 = 3 o'clock, positive = counter-clockwise.
Screen y grows downwards, so we flip dy when computing an angle.
"""
import math


RING_SPAN = -360.0  # full ring, going clockwise


def ring_start(n: int) -> float:
    """Start angle so that item 0 is centred at 12 o'clock."""
    return 90.0 + 180.0 / n if n else 90.0


def fit_center(x: float, y: float, radius: float,
               area: tuple[int, int, int, int]) -> tuple[float, float]:
    """Move a circle's centre the least amount so the whole circle is on screen."""
    left, top, width, height = area

    def clamp(v, lo, hi):
        return (lo + hi) / 2 if lo > hi else max(lo, min(v, hi))
    return (clamp(x, left + radius, left + width - radius),
            clamp(y, top + radius, top + height - radius))


def segments(n: int, start: float, span: float) -> list[tuple[float, float]]:
    """Split the arc into n equal (start_angle, sweep) pieces."""
    step = span / n
    return [(start + i * step, step) for i in range(n)]


def segment_at(dx: float, dy: float, n: int, start: float, span: float,
               r_in: float, r_out: float) -> int | None:
    """Which segment is the point (dx, dy) from the centre in? None if none."""
    if n == 0 or not (r_in <= math.hypot(dx, dy) <= r_out):
        return None
    angle = math.degrees(math.atan2(-dy, dx))
    # How far along the arc the point is, measured in the arc's own direction.
    along = (angle - start) % 360 if span > 0 else (start - angle) % 360
    if along >= abs(span):
        return None
    return min(int(along / (abs(span) / n)), n - 1)


def mid_angle(i: int, n: int, start: float, span: float) -> float:
    """Centre angle of segment i, where its label goes."""
    return start + (i + 0.5) * span / n


def snap(x: int, y: int, size: int, area: tuple[int, int, int, int],
         margin: int, keep_clear: int) -> tuple[int, int]:
    """Snap a bubble at top-left (x, y) to the nearest left/right edge of area.

    area is (left, top, width, height) of the screen's usable space.
    keep_clear keeps the bubble's centre that far from the top and bottom,
    so it never hides in a corner.
    """
    left, top, width, height = area
    on_left = x + size / 2 < left + width / 2
    new_x = left + margin if on_left else left + width - size - margin
    lo = top + keep_clear - size // 2
    hi = top + height - keep_clear - size // 2
    if lo > hi:  # tiny screen: just centre vertically
        lo = hi = top + (height - size) // 2
    return new_x, max(lo, min(y, hi))
