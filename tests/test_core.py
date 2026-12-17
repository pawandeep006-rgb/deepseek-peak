import unittest
from datetime import datetime, timedelta, timezone

from deepseek_peak.core import is_peak, parse_timestamp

UTC = timezone.utc
IST = timezone(timedelta(hours=5, minutes=30))


def utc_dt(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


class PeakScheduleTests(unittest.TestCase):
    def test_friday_boundaries(self) -> None:
        # 2026-12-18 is a Friday.
        cases = [
            (utc_dt(2026, 12, 18, 0, 59, 59), False),
            (utc_dt(2026, 12, 18, 1, 0, 0), True),
            (utc_dt(2026, 12, 18, 3, 59, 59), True),
            (utc_dt(2026, 12, 18, 4, 0, 0), False),
            (utc_dt(2026, 12, 18, 5, 59, 59), False),
            (utc_dt(2026, 12, 18, 6, 0, 0), True),
            (utc_dt(2026, 12, 18, 9, 59, 59), True),
            (utc_dt(2026, 12, 18, 10, 0, 0), False),
            (utc_dt(2026, 12, 18, 23, 59, 59), False),
        ]
        for instant, expected in cases:
            with self.subTest(instant=instant.isoformat()):
                self.assertIs(is_peak(instant), expected)

    def test_weekends_are_off_peak(self) -> None:
        self.assertIs(is_peak(utc_dt(2026, 12, 19, 2, 0)), False)  # Saturday
        self.assertIs(is_peak(utc_dt(2026, 12, 20, 7, 0)), False)  # Sunday

    def test_monday_is_peak(self) -> None:
        self.assertIs(is_peak(utc_dt(2026, 12, 21, 2, 0)), True)

    def test_chinese_public_holidays_are_off_peak(self) -> None:
        # Thursday 2026-10-01 (National Day), Friday 2026-09-25 (Mid-autumn),
        # Wednesday 2025-01-29 (Spring Festival).
        self.assertIs(is_peak(utc_dt(2026, 10, 1, 2, 0)), False)
        self.assertIs(is_peak(utc_dt(2026, 9, 25, 7, 0)), False)
        self.assertIs(is_peak(utc_dt(2025, 1, 29, 2, 0)), False)

    def test_day_after_holiday_is_peak(self) -> None:
        # Thursday 2026-10-08 is not in the holiday list.
        self.assertIs(is_peak(utc_dt(2026, 10, 8, 2, 0)), True)

    def test_timezone_conversion(self) -> None:
        # 06:30 IST = 01:00 UTC (peak); 09:30 IST = 04:00 UTC (off-peak).
        self.assertIs(is_peak(datetime(2026, 12, 18, 6, 30, tzinfo=IST)), True)
        self.assertIs(is_peak(datetime(2026, 12, 18, 9, 30, tzinfo=IST)), False)
        self.assertIs(
            is_peak(datetime(2026, 12, 17, 20, 30, tzinfo=timezone(timedelta(hours=-5)))),
            True,
        )

    def test_naive_datetime_is_utc(self) -> None:
        self.assertIs(is_peak(datetime(2026, 12, 18, 2, 0)), True)

    def test_now_returns_bool(self) -> None:
        self.assertIsInstance(is_peak(), bool)


class ParseTimestampTests(unittest.TestCase):
    def test_z_suffix(self) -> None:
        self.assertEqual(
            parse_timestamp("2026-12-18T01:00:00Z"),
            datetime(2026, 12, 18, 1, 0, tzinfo=UTC),
        )

    def test_offset(self) -> None:
        self.assertEqual(
            parse_timestamp("2026-12-18T06:30:00+05:30"),
            datetime(2026, 12, 18, 1, 0, tzinfo=UTC),
        )

    def test_naive_is_utc(self) -> None:
        self.assertEqual(
            parse_timestamp("2026-12-18T01:00:00"),
            datetime(2026, 12, 18, 1, 0, tzinfo=UTC),
        )

    def test_invalid(self) -> None:
        with self.assertRaises(ValueError):
            parse_timestamp("not-a-date")

    def test_empty(self) -> None:
        with self.assertRaises(ValueError):
            parse_timestamp("   ")
