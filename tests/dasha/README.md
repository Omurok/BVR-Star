# Vimshottari tests

- Fixtures: fully synthetic and offline (fixed Moon longitudes, synthetic birth instants, no ephemeris/network).
- Known numeric limits: periods use a 365.25-day Vimshottari year; child boundaries come from float
  `timedelta` multiplication (≤ ~50 µs vs. the ideal value, hence `TOL`); the last child is snapped to
  the parent end so nesting is exactly contiguous. `elapsed_fraction` is clamped to [0, 1-1e-12].
- `DashaPeriod.level` is capped at 3 by the model, so `depth>3` raises `ValueError`.
- `reference_date` is interpreted as 00:00 UTC; active intervals are half-open `[start, end)`.
- `birth_utc` must be timezone-aware (`TypeError` otherwise); any offset is normalised to UTC.
