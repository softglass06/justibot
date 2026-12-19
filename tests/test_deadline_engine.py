"""确定性核心自测（纯标准库，可直接运行）：
    python tests/test_deadline_engine.py
"""
import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.deadline.calendar_cn import adjust_last_day, is_rest_day  # noqa: E402
from app.deadline.dates import find_dates, parse_date  # noqa: E402
from app.deadline.engine import DeadlineEngine  # noqa: E402


class DeadlineTests(unittest.TestCase):
    def setUp(self):
        self.eng = DeadlineEngine(warn_days=7, urgent_days=3)

    def test_parse_dates(self):
        for text in ("2024年1月15日", "2024-01-15", "二〇二四年一月十五日"):
            self.assertEqual(parse_date(text), date(2024, 1, 15))
        self.assertEqual(parse_date("2024/1/5"), date(2024, 1, 5))
        self.assertEqual(parse_date("2024.3.14"), date(2024, 3, 14))
        self.assertEqual(parse_date("二〇二四年十二月三十一日"), date(2024, 12, 31))
        txt = "本院于2024年3月1日立案，定于2024年3月20日开庭。"
        self.assertEqual([d for _, d in find_dates(txt)], [date(2024, 3, 1), date(2024, 3, 20)])

    def test_next_day_and_only_adjust_the_end(self):
        # 国庆假期在期间内，计入自然日。第 15 日恰为周六补班。
        d = self.eng.compute("defense", date(2026, 9, 25), today=date(2026, 10, 3))
        self.assertEqual(d.due_date, date(2026, 10, 10))
        self.assertEqual(d.nominal_date, d.due_date)
        self.assertTrue(d.calendar_verified)
        self.assertIn("次日起算", d.calculation)
        self.assertIn("调休上班日", d.calculation)
        self.assertEqual(d.days_left, 7)
        self.assertEqual(d.priority, "warning")

    def test_holidays_and_makeup_weekends(self):
        for anchor, nominal, due in [
            ("2025-01-14", "2025-01-29", "2025-02-05"),  # 跨月春节
            ("2025-09-16", "2025-10-01", "2025-10-09"),  # 国庆中秋合并
            ("2025-12-17", "2026-01-01", "2026-01-04"),  # 跨年，元旦后周日补班
            ("2026-02-01", "2026-02-16", "2026-02-24"),
            ("2026-09-16", "2026-10-01", "2026-10-08"),
            ("2026-12-17", "2027-01-01", "2027-01-04"),
            ("2027-01-21", "2027-02-05", "2027-02-14"),  # 春节后周日补班
            ("2027-05-25", "2027-06-09", "2027-06-10"),  # 端午单日
        ]:
            with self.subTest(anchor=anchor):
                d = self.eng.compute("appeal_judgment", date.fromisoformat(anchor))
                self.assertEqual(d.nominal_date.isoformat(), nominal)
                self.assertEqual(d.due_date.isoformat(), due)
                self.assertTrue(d.calendar_verified)
                self.assertIn("顺延", d.calculation)

    def test_ordinary_weekend_and_reminder_status(self):
        # 12 月 9 日 + 10 日是星期六，调整后 12 月 21 日为当天到期。
        for day, expected_priority, expected_status in [
            (13, "normal", "pending"), (14, "warning", "pending"),
            (18, "critical", "pending"), (21, "critical", "pending"),
            (22, "critical", "overdue"),
        ]:
            with self.subTest(day=day):
                d = self.eng.compute("appeal_ruling", date(2026, 12, 9), today=date(2026, 12, day))
                self.assertEqual(d.nominal_date, date(2026, 12, 19))
                self.assertEqual(d.due_date, date(2026, 12, 21))
                self.assertEqual(d.days_left, 21 - day)
                self.assertEqual((d.priority, d.status), (expected_priority, expected_status))

    def test_calendar_never_skips_a_workday(self):
        day = date(2025, 1, 1)
        while day < date(2028, 1, 1):
            due, verified = adjust_last_day(day)
            self.assertTrue(verified, day)
            self.assertGreaterEqual(due, day)
            self.assertIs(is_rest_day(due), False, day)
            for offset in range((due - day).days):
                self.assertIs(is_rest_day(day + timedelta(days=offset)), True, day)
            day += timedelta(days=1)

    def test_no_invented_adjustments_for_uncovered_years(self):
        d = self.eng.compute("appeal_judgment", date(2024, 1, 1), today=date(2024, 1, 5))
        self.assertEqual(d.due_date, date(2024, 1, 16))
        self.assertEqual(d.days_left, 11)
        self.assertEqual(d.priority, "critical")
        self.assertFalse(d.calendar_verified)
        self.assertIn("人工", d.calculation)
        future = self.eng.compute("defense", date(2027, 12, 17))
        self.assertEqual(future.due_date, date(2028, 1, 1))
        self.assertFalse(future.calendar_verified)

    def test_explicit_dates_are_preserved(self):
        for kind in ("hearing", "evidence"):
            for notice_date in (date(2026, 10, 1), date(2024, 1, 5)):
                d = self.eng.compute(kind, notice_date, today=date(2026, 10, 2))
                self.assertEqual(d.due_date, notice_date)
                self.assertEqual(d.nominal_date, notice_date)
                self.assertTrue(d.calendar_verified)
                self.assertEqual(d.status, "overdue")
                if notice_date.year == 2026:
                    self.assertIn("核实", d.calculation)

    def test_unsupported_intervals_do_not_use_approximate_day_counts(self):
        for key in ("retrial", "enforcement", "unknown"):
            self.assertIsNone(self.eng.compute(key, date(2026, 1, 1)))
        self.assertIsNone(self.eng.compute("defense", date.max))


if __name__ == "__main__":
    unittest.main()
