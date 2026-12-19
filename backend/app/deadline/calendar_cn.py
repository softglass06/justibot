"""国务院办公厅公布的全国放假与调休安排。通知链接见 docs/法定期间知识库.md。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Schedule:
    # 月、日补齐两位，区间包括首尾。补班日优先于普通周末。
    days_off: tuple[tuple[str, str], ...]
    makeup_days: tuple[str, ...]


SCHEDULES = {
    2025: Schedule(  # 国办发明电〔2024〕12号
        (("01-01", "01-01"), ("01-28", "02-04"), ("04-04", "04-06"),
         ("05-01", "05-05"), ("05-31", "06-02"), ("10-01", "10-08")),
        ("01-26", "02-08", "04-27", "09-28", "10-11"),
    ),
    2026: Schedule(  # 国办发明电〔2025〕7号
        (("01-01", "01-03"), ("02-15", "02-23"), ("04-04", "04-06"),
         ("05-01", "05-05"), ("06-19", "06-21"), ("09-25", "09-27"),
         ("10-01", "10-07")),
        ("01-04", "02-14", "02-28", "05-09", "09-20", "10-10"),
    ),
    2027: Schedule(  # 国办发明电〔2026〕10号
        (("01-01", "01-03"), ("02-05", "02-13"), ("04-03", "04-05"),
         ("05-01", "05-05"), ("06-09", "06-09"), ("09-15", "09-15"),
         ("10-01", "10-07")),
        ("01-31", "02-14", "05-08", "09-26", "10-09"),
    ),
}


def is_rest_day(day: date) -> bool | None:
    """未配置年份返回 None，不能只凭周末推断休假。"""
    schedule = SCHEDULES.get(day.year)
    if schedule is None:
        return None
    md = day.isoformat()[5:]
    if md in schedule.makeup_days:
        return False
    return day.weekday() >= 5 or any(start <= md <= end for start, end in schedule.days_off)


def adjust_last_day(nominal: date) -> tuple[date, bool]:
    """只检查期间末日及其连续休假日。无法核验时保留未经顺延的原日期。"""
    day = nominal
    while (rest := is_rest_day(day)) is True:
        day += timedelta(days=1)
    if rest is None:
        return nominal, False
    return day, True
