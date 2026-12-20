import pytest

from convertbubble.ui.geometry import (RING_SPAN, fit_center, mid_angle, ring_start,
                                       segment_at, segments, snap)

R_IN, R_OUT = 40, 150


def test_segments_split_arc_evenly():
    assert segments(4, 90, -180) == [(90, -45), (45, -45), (0, -45), (-45, -45)]


def test_full_ring_item0_on_top_then_clockwise():
    hit = lambda dx, dy: segment_at(dx, dy, 4, ring_start(4), RING_SPAN, R_IN, R_OUT)
    assert hit(0, -100) == 0     # straight up
    assert hit(100, 0) == 1      # right
    assert hit(0, 100) == 2      # down
    assert hit(-100, 0) == 3     # left
    assert hit(-10, -100) == 0   # just left of top is still item 0


def test_single_item_fills_the_ring():
    for dx, dy in [(0, -100), (100, 0), (0, 100), (-100, 0)]:
        assert segment_at(dx, dy, 1, ring_start(1), RING_SPAN, R_IN, R_OUT) == 0


def test_fit_center_moves_ring_onto_screen():
    area = (0, 0, 1920, 1040)
    assert fit_center(30, 500, 170, area) == (170, 500)       # left edge: pushed right
    assert fit_center(1900, 10, 170, area) == (1750, 170)     # top-right corner
    assert fit_center(900, 500, 170, area) == (900, 500)      # already fits
    assert fit_center(10, 10, 170, (0, 0, 200, 200)) == (100, 100)  # tiny screen


@pytest.mark.parametrize("dist", [0, 20, 39, 151, 400])
def test_outside_ring_radius_is_no_hit(dist):
    assert segment_at(dist, 0, 3, 90, -180, R_IN, R_OUT) is None


def test_full_ring_and_no_items():
    assert segment_at(100, 0, 4, 0, 360, R_IN, R_OUT) == 0
    assert segment_at(0, 100, 4, 0, 360, R_IN, R_OUT) == 3   # straight down = 270 deg
    assert segment_at(100, 0, 0, 0, 360, R_IN, R_OUT) is None


def test_mid_angle_is_centre_of_segment():
    assert mid_angle(0, 2, 90, -180) == 45
    assert mid_angle(1, 2, 90, -180) == -45


AREA = (0, 0, 1920, 1040)


def test_snaps_to_nearest_side():
    assert snap(300, 500, 56, AREA, 6, 158)[0] == 6
    assert snap(1500, 500, 56, AREA, 6, 158)[0] == 1920 - 56 - 6


def test_snap_keeps_menu_room_at_top_and_bottom():
    assert snap(0, -50, 56, AREA, 6, 158)[1] == 158 - 28
    assert snap(0, 5000, 56, AREA, 6, 158)[1] == 1040 - 158 - 28
    assert snap(0, 400, 56, AREA, 6, 158)[1] == 400   # middle: unchanged


def test_snap_on_second_monitor_and_tiny_screen():
    assert snap(2000, 500, 56, (1920, 0, 1280, 1000), 6, 158)[0] == 1926
    assert snap(0, 0, 56, (0, 0, 800, 200), 6, 158)[1] == (200 - 56) // 2
