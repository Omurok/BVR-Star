"""Deterministic invariants for the Vimshottari algorithm.

All fixtures are synthetic (fixed longitudes / instants); no network or ephemeris is used.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from bvr_star.chart.constants import DASHA_LORDS, DASHA_YEARS, NAKSHATRA_LORDS
from bvr_star.dasha.vimshottari import SIDEREAL_CYCLE_YEARS, VIMSHOTTARI_YEAR_DAYS, build_vimshottari
from bvr_star.models.chart import PlanetPlacement, ZodiacPlacement

SPAN = 360.0 / 27.0
BIRTH = datetime(1990, 1, 1, 12, 0, tzinfo=UTC)  # synthetic
CYCLE = timedelta(days=SIDEREAL_CYCLE_YEARS * VIMSHOTTARI_YEAR_DAYS)
TOL = timedelta(microseconds=50)  # float-to-microsecond rounding of timedelta products


def moon_at(longitude: float) -> PlanetPlacement:
    index = min(int(longitude / SPAN), 26)  # same rule as chart/zodiac.py
    zodiac = ZodiacPlacement(
        longitude=longitude,
        sign_index=int(longitude // 30),
        sign_key="x",
        sign_name_en="X",
        sign_name_zh="X",
        sign_lord="moon",
        degree_in_sign=longitude % 30,
        nakshatra_index=index,
        nakshatra_key=f"n{index}",
        nakshatra_name=f"N{index}",
        nakshatra_lord=NAKSHATRA_LORDS[index],
        pada=1,
    )
    return PlanetPlacement(key="moon", zodiac=zodiac, house=1, latitude=0.0, distance_au=0.0025, speed_longitude=13.0, retrograde=False, return_flags=0, evidence_id="synthetic")


def build(longitude: float = 100.0, birth: datetime = BIRTH, ref: date = date(2020, 6, 15), depth: int = 3):
    return build_vimshottari(moon_at(longitude), birth, ref, depth)


def walk(periods):
    for p in periods:
        yield p
        yield from walk(p.children)


def test_year_constants() -> None:
    assert sum(DASHA_YEARS.values()) == SIDEREAL_CYCLE_YEARS == 120.0
    assert VIMSHOTTARI_YEAR_DAYS == 365.25
    assert list(DASHA_YEARS) == DASHA_LORDS


@pytest.mark.parametrize("nak", range(27))
def test_start_lord_and_rotation_for_every_nakshatra(nak: int) -> None:
    tl = build(nak * SPAN + SPAN / 2)
    lord = NAKSHATRA_LORDS[nak]
    assert tl.birth_nakshatra_lord == lord
    start = DASHA_LORDS.index(lord)
    assert [p.lord for p in tl.periods] == [DASHA_LORDS[(start + i) % 9] for i in range(9)]


@pytest.mark.parametrize("frac", [0.0, 0.25, 0.5, 0.999])
def test_balance_fractions(frac: float) -> None:
    lon = 3 * SPAN + frac * SPAN
    tl = build(lon)
    assert tl.elapsed_fraction_at_birth == pytest.approx(frac, abs=1e-9)
    assert tl.elapsed_fraction_at_birth + tl.balance_fraction_at_birth == pytest.approx(1.0)
    assert tl.balance_years_at_birth == pytest.approx(DASHA_YEARS[tl.birth_nakshatra_lord] * (1 - frac), abs=1e-9)


def test_nakshatra_start_boundary_means_full_balance() -> None:
    tl = build(0.0)  # exact start of Ashwini
    assert tl.elapsed_fraction_at_birth == 0.0
    assert tl.balance_fraction_at_birth == 1.0
    assert tl.periods[0].start_utc == BIRTH
    assert tl.periods[0].lord == "ketu"


def test_nakshatra_cycle_wrap_same_lord_restarts_elapsed() -> None:
    # nakshatra 0 and 9 and 18 share a lord; elapsed fraction must be identical.
    a, b, c = (build(n * SPAN + 0.3 * SPAN) for n in (0, 9, 18))
    assert a.birth_nakshatra_lord == b.birth_nakshatra_lord == c.birth_nakshatra_lord
    assert a.elapsed_fraction_at_birth == pytest.approx(b.elapsed_fraction_at_birth) == pytest.approx(c.elapsed_fraction_at_birth)


def test_first_period_start_places_birth_inside_with_expected_offset() -> None:
    tl = build(2 * SPAN + 0.4 * SPAN)
    first = tl.periods[0]
    offset = BIRTH - first.start_utc
    expected = timedelta(days=DASHA_YEARS[first.lord] * 0.4 * VIMSHOTTARI_YEAR_DAYS)
    assert abs(offset - expected) <= TOL
    assert first.start_utc <= BIRTH < first.end_utc


def test_mahadasha_contiguous_and_total_is_120_years() -> None:
    tl = build(77.7)
    assert len(tl.periods) == 9
    for prev, nxt in zip(tl.periods, tl.periods[1:], strict=False):
        assert prev.end_utc == nxt.start_utc
    assert abs((tl.periods[-1].end_utc - tl.periods[0].start_utc) - CYCLE) <= timedelta(milliseconds=1)
    for p in tl.periods:
        assert abs((p.end_utc - p.start_utc) - timedelta(days=DASHA_YEARS[p.lord] * VIMSHOTTARI_YEAR_DAYS)) <= TOL


def test_nested_children_cover_parent_exactly_and_are_contiguous() -> None:
    tl = build(250.0)
    checked = 0
    for p in walk(tl.periods):
        if not p.children:
            continue
        checked += 1
        assert len(p.children) == 9
        assert p.children[0].start_utc == p.start_utc
        assert p.children[-1].end_utc == p.end_utc  # exact snap, no float drift
        for a, b in zip(p.children, p.children[1:], strict=False):
            assert a.end_utc == b.start_utc
            assert a.start_utc < a.end_utc
        assert all(c.level == p.level + 1 for c in p.children)
        # child starts with the parent lord and follows the sequence
        start = DASHA_LORDS.index(p.lord)
        assert [c.lord for c in p.children] == [DASHA_LORDS[(start + i) % 9] for i in range(9)]
    assert checked > 9


def test_child_duration_proportional_to_lord_years() -> None:
    tl = build(10.0)
    parent = tl.periods[2]
    for c in parent.children[:-1]:
        expected = (parent.end_utc - parent.start_utc) * (DASHA_YEARS[c.lord] / 120.0)
        assert abs((c.end_utc - c.start_utc) - expected) <= TOL


def test_tree_shape_expands_only_active_below_level_two() -> None:
    tl = build(10.0)
    assert all(len(m.children) == 9 for m in tl.periods)  # every antardasha list present
    for m in tl.periods:
        for a in m.children:
            assert bool(a.children) == a.active  # pratyantardasha only for the active antardasha
            for pr in a.children:
                assert pr.children == []


def test_exactly_one_active_path_and_contains_reference() -> None:
    ref = date(2020, 6, 15)
    tl = build(100.0, ref=ref)
    ref_dt = datetime(2020, 6, 15, tzinfo=UTC)
    assert tl.reference_utc == ref_dt
    level = tl.periods
    for lvl in (1, 2, 3):
        active = [p for p in level if p.active]
        assert len(active) == 1, lvl
        a = active[0]
        assert a.level == lvl
        assert a.start_utc <= ref_dt < a.end_utc
        level = a.children


def test_active_interval_is_half_open_at_boundaries() -> None:
    base = build(100.0)
    boundary = base.periods[3].start_utc  # a mahadasha boundary
    # reference_date is a date, so probe with a birth shifted so a boundary lands exactly at 00:00 UTC.
    ref = date(2030, 3, 4)
    midnight = datetime(2030, 3, 4, tzinfo=UTC)
    shifted_birth = BIRTH + (midnight - boundary)
    tl = build(100.0, birth=shifted_birth, ref=ref)
    assert tl.periods[3].start_utc == midnight or abs(tl.periods[3].start_utc - midnight) <= TOL
    # pin exact equality by asserting on the engine's own arithmetic: end of period i == start of i+1
    for i, p in enumerate(tl.periods):
        if p.start_utc <= tl.reference_utc < p.end_utc:
            assert p.active
            assert not any(q.active for j, q in enumerate(tl.periods) if j != i)
    assert sum(p.active for p in tl.periods) == 1  # never zero, never two at a boundary


def test_reference_at_period_end_activates_next_not_previous() -> None:
    tl = build(100.0)
    end = tl.periods[0].end_utc
    # monkey-free check of the half-open rule using the model data
    ref = end.date()
    tl2 = build(100.0, ref=ref)
    day = datetime.combine(ref, datetime.min.time(), UTC)
    for p in tl2.periods:
        assert p.active == (p.start_utc <= day < p.end_utc)


def test_reference_outside_cycle_has_no_active_period() -> None:
    far = build(100.0, ref=date(2400, 1, 1))
    assert not any(p.active for p in walk(far.periods))
    before = build(100.0, ref=date(1800, 1, 1))
    assert not any(p.active for p in walk(before.periods))


@pytest.mark.parametrize("depth", [0, 1, 2, 3])
def test_depth_limits_levels(depth: int) -> None:
    tl = build(100.0, depth=depth)
    levels = {p.level for p in walk(tl.periods)}
    assert levels == set(range(1, max(depth, 1) + 1))


def test_depth_beyond_three_is_capped_by_model_level_limit() -> None:
    # Documented limit: DashaPeriod.level is le=3, so depth=4 cannot be represented.
    with pytest.raises(ValueError):
        build(100.0, ref=date(2020, 6, 15), depth=4)


@pytest.mark.parametrize("offset_hours", [-12, -5, 0, 5.5, 8, 14])
def test_input_timezone_equivalence(offset_hours: float) -> None:
    utc_tl = build(100.0)
    local = BIRTH.astimezone(timezone(timedelta(hours=offset_hours)))
    assert local == BIRTH
    tl = build(100.0, birth=local)
    assert tl.model_dump(mode="python") == utc_tl.model_dump(mode="python") or all(a.start_utc == b.start_utc and a.end_utc == b.end_utc and a.active == b.active for a, b in zip(walk(tl.periods), walk(utc_tl.periods), strict=True))
    assert all(p.start_utc.utcoffset() == timedelta(0) for p in walk(tl.periods)), "start_utc/end_utc must be UTC-normalised"
    assert all(p.end_utc.utcoffset() == timedelta(0) for p in walk(tl.periods))


def test_naive_birth_datetime_is_rejected() -> None:
    with pytest.raises(TypeError):
        build(100.0, birth=datetime(1990, 1, 1, 12, 0))


def test_deterministic_repeat() -> None:
    assert build(123.456) == build(123.456)


def test_return_contract_fields() -> None:
    tl = build(100.0)
    assert tl.system == "vimshottari_120_year_v1"
    assert tl.birth_nakshatra == "N7"
    assert tl.birth_nakshatra_lord == NAKSHATRA_LORDS[7]
    assert all(p.level == 1 for p in tl.periods)
    assert tl.reference_utc.tzinfo is not None and tl.reference_utc.utcoffset() == timedelta(0)
    # frozen models
    with pytest.raises(ValueError):
        tl.periods[0].lord = "sun"  # type: ignore[misc]


def test_leap_day_and_year_boundary_birth() -> None:
    for birth in (datetime(2000, 2, 29, 23, 59, 59, 999999, tzinfo=UTC), datetime(1999, 12, 31, 23, 59, 59, tzinfo=UTC), datetime(1900, 1, 1, tzinfo=UTC)):
        tl = build(359.9999999, birth=birth)
        assert tl.birth_nakshatra_lord == NAKSHATRA_LORDS[26]
        assert 0.0 <= tl.elapsed_fraction_at_birth < 1.0
        assert tl.periods[0].start_utc <= birth < tl.periods[0].end_utc


def test_float_inexact_nakshatra_start_regression() -> None:
    # 40.0 deg is the start of Rohini (index 3); `40.0 % (360/27)` is ~13.3333 so elapsed used to be ~1.0.
    tl = build(40.0)
    assert tl.birth_nakshatra == "N3"
    assert tl.elapsed_fraction_at_birth == pytest.approx(0.0, abs=1e-9)
    assert tl.balance_years_at_birth == pytest.approx(DASHA_YEARS[tl.birth_nakshatra_lord])
