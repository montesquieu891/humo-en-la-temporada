"""Region growing on SYNTHETIC images."""
import numpy as np
import pytest

from humo_platform.burn.delineate import Params, change_index, combine, delineate, grow

P = Params(seed=0.27, grow=0.15, min_ha=1.0)


def test_grows_beyond_the_seed_zone_through_connected_pixels_only():
    img = np.zeros((60, 60)); img[10:30, 10:40] = 0.2; img[12:16, 12:16] = 0.5; img[45:55, 45:55] = 0.5
    zone = np.zeros_like(img, bool); zone[11:18, 11:18] = True
    r = delineate(img, P, 0.04, zone)
    assert r.area_ha == pytest.approx(600 * 0.04) and not r.touches_edge and not r.mask[50, 50]
    assert delineate(img, P, 0.04).mask[50, 50]      # without a zone the other scar is found too
    assert r.lower_ha <= r.area_ha <= r.upper_ha and r.lower_ha > 0


def test_scattered_pixels_do_not_add_up_to_a_scar():
    img = np.zeros((100, 100)); img[::5, ::5] = 0.9   # 400 isolated pixels = 16 ha
    assert not delineate(img, P, 0.04).mask.any()


def test_search_limit_marks_the_area_as_truncated():
    img = np.full((40, 40), 0.4); allowed = np.zeros_like(img, bool); allowed[5:35, 5:35] = True
    r = delineate(img, P, 0.04, allowed=allowed)
    assert r.touches_edge and r.mask.sum() == 900
    assert delineate(img, P, 0.04).touches_edge


def test_unobserved_hole_widens_the_range_and_is_not_counted_as_burned():
    img = np.zeros((50, 50)); img[10:40, 10:40] = 0.5; img[20:26, 20:26] = np.nan
    r = delineate(img, P, 0.04)
    assert r.mask.sum() == 900 - 36 and r.unobserved_inside_ha == pytest.approx(36 * 0.04) and r.upper_ha >= 900 * 0.04


def test_background_of_a_mostly_burned_box_is_capped():
    pre, post = np.full((40, 40), 0.6), np.full((40, 40), 0.1); post[:5] = 0.6
    ok = np.ones_like(pre, bool)
    assert (change_index(pre, post, ok, P) >= P.seed).mean() > 0.8
    assert not (change_index(pre, post, ok, Params(bg_cap=None)) >= P.seed).any()   # what an uncapped median does


def test_missing_pixels_stay_missing_and_dates_combine():
    ok = np.array([[True, False]])
    x = change_index(np.array([[0.5, 0.5]]), np.array([[0.1, 0.1]]), ok, Params(bg_cap=0.0))
    assert np.isnan(x[0, 1])
    a, b = np.array([0.5, 0.5, np.nan, np.nan]), np.array([0.0, np.nan, 0.4, np.nan])
    assert combine([a, b], "first")[0] == 0.5 and np.isnan(combine([a, b], "first")[2])
    np.testing.assert_array_equal(combine([a, b], "second"), [0, .5, .4, np.nan])
    np.testing.assert_array_equal(combine([a, b], "both"), [0, .5, .4, np.nan])


def test_empty_input():
    assert not grow(np.full((5, 5), np.nan), 0.3, 0.1, 1).any()
    x = change_index(np.ones((3, 3)), np.ones((3, 3)), np.zeros((3, 3), bool), P)
    assert np.isnan(x).all()
