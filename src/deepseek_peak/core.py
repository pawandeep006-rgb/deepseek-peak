"""DeepSeek 4.1 1214 peak/off-peak schedule.

Reference schedule (OpenRouter -> DeepSeek official endpoint):

- Peak: 01:00-04:00 and 06:00-10:00 UTC, Monday-Friday.
- Off-peak: all other hours, weekends, and Chinese public holidays.

Holiday dates are the 2025-2026 China Standard Time (UTC+8) public holidays
used by the reference implementation psibi/deepseek-peak (source:
github.com/LKI/chinese-calendar). Dates outside that range are treated as
ordinary weekdays.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

UTC = timezone.utc
CHINA_STANDARD_TIME = timezone(timedelta(hours=8), name="China Standard Time")

# Peak windows as minutes from 00:00 UTC: [start, end).
PEAK_WINDOWS_MINUTES: tuple[tuple[int, int], ...] = ((60, 240), (360, 600))

HOLIDAYS_2025_2026: dict[str, str] = {
    # 2025
    "2025-01-01": "New Year's Day",
    "2025-01-28": "Spring Festival",
    "2025-01-29": "Spring Festival",
    "2025-01-30": "Spring Festival",
    "2025-01-31": "Spring Festival",
    "2025-02-01": "Spring Festival",
    "2025-02-02": "Spring Festival",
    "2025-02-03": "Spring Festival",
    "2025-02-04": "Spring Festival",
    "2025-04-04": "Tomb-sweeping Day",
    "2025-04-05": "Tomb-sweeping Day",
    "2025-04-06": "Tomb-sweeping Day",
    "2025-05-01": "Labour Day",
    "2025-05-02": "Labour Day",
    "2025-05-03": "Labour Day",
    "2025-05-04": "Labour Day",
    "2025-05-05": "Labour Day",
    "2025-05-31": "Dragon Boat Festival",
    "2025-06-01": "Dragon Boat Festival",
    "2025-06-02": "Dragon Boat Festival",
    "2025-10-01": "National Day",
    "2025-10-02": "National Day",
    "2025-10-03": "National Day",
    "2025-10-04": "National Day",
    "2025-10-05": "National Day",
    "2025-10-06": "Mid-autumn Festival",
    "2025-10-07": "National Day",
    "2025-10-08": "National Day",
    # 2026
    "2026-01-01": "New Year's Day",
    "2026-01-02": "New Year's Day",
    "2026-01-03": "New Year's Day",
    "2026-02-15": "Spring Festival",
    "2026-02-16": "Spring Festival",
    "2026-02-17": "Spring Festival",
    "2026-02-18": "Spring Festival",
    "2026-02-19": "Spring Festival",
    "2026-02-20": "Spring Festival",
    "2026-02-21": "Spring Festival",
    "2026-02-22": "Spring Festival",
    "2026-02-23": "Spring Festival",
    "2026-04-04": "Tomb-sweeping Day",
    "2026-04-05": "Tomb-sweeping Day",
    "2026-04-06": "Tomb-sweeping Day",
    "2026-05-01": "Labour Day",
    "2026-05-02": "Labour Day",
    "2026-05-03": "Labour Day",
    "2026-05-04": "Labour Day",
    "2026-05-05": "Labour Day",
    "2026-06-19": "Dragon Boat Festival",
    "2026-06-20": "Dragon Boat Festival",
    "2026-06-21": "Dragon Boat Festival",
    "2026-09-25": "Mid-autumn Festival",
    "2026-09-26": "Mid-autumn Festival",
    "2026-09-27": "Mid-autumn Festival",
    "2026-10-01": "National Day",
    "2026-10-02": "National Day",
    "2026-10-03": "National Day",
    "2026-10-04": "National Day",
    "2026-10-05": "National Day",
    "2026-10-06": "National Day",
    "2026-10-07": "National Day",
}

HOLIDAY_DATES: frozenset[str] = frozenset(HOLIDAYS_2025_2026)


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 timestamp into an aware UTC datetime.

    Naive timestamps are interpreted as UTC. A trailing `Z` is accepted.
    """

    text = value.strip()
    if not text:
        raise ValueError("timestamp is empty")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _to_utc(at: datetime | None = None) -> datetime:
    now = datetime.now(UTC) if at is None else at
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    return now.astimezone(UTC)


def is_peak(at: datetime | None = None) -> bool:
    """Return True when the given instant is in a DeepSeek peak window.

    The weekday and daily windows are evaluated in UTC. Chinese public
    holidays are matched against the calendar date in China Standard Time
    (UTC+8). A naive datetime is treated as UTC.
    """

    now = _to_utc(at)

    if now.astimezone(CHINA_STANDARD_TIME).date().isoformat() in HOLIDAY_DATES:
        return False
    if now.weekday() >= 5:
        return False

    minutes = now.hour * 60 + now.minute
    return any(start <= minutes < end for start, end in PEAK_WINDOWS_MINUTES)


def _next_transition(at: datetime | None, *, want_peak: bool) -> datetime:
    now = _to_utc(at)
    # Peak windows start and end on whole minutes; advance to the first one.
    cursor = now.replace(second=0, microsecond=0) + timedelta(minutes=1)

    if is_peak(now) != want_peak:
        while is_peak(cursor) != want_peak:
            cursor += timedelta(minutes=1)
        return cursor

    while is_peak(cursor) == want_peak:
        cursor += timedelta(minutes=1)
    while is_peak(cursor) != want_peak:
        cursor += timedelta(minutes=1)
    return cursor


def next_off_peak(at: datetime | None = None) -> datetime:
    """Return the next instant after *at* when off-peak hours begin.

    If *at* is inside a peak window, this is the end of that window. If *at*
    is already off-peak, this is the start of the following off-peak period
    (after the next peak window). The result is an aware UTC datetime aligned
    to a minute boundary.
    """

    return _next_transition(at, want_peak=False)


def next_peak(at: datetime | None = None) -> datetime:
    """Return the next instant after *at* when peak hours begin.

    If *at* is already off-peak, this is the start of the next peak window.
    If *at* is inside a peak window, this is the start of the following peak
    window. The result is an aware UTC datetime aligned to a minute boundary.
    """

    return _next_transition(at, want_peak=True)


def format_timestamp(value: datetime) -> str:
    """Format an aware datetime as ISO-8601 UTC with a trailing Z."""

    return _to_utc(value).isoformat(timespec="seconds").replace("+00:00", "Z")
