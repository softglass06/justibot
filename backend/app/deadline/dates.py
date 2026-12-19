"""中文/数字日期解析：把文书里的各种日期写法统一成 datetime.date。

支持：2024-01-15 / 2024/1/15 / 2024.1.15 / 2024年1月15日 / 二〇二四年一月十五日
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date

_CN_DIGIT = {"〇": 0, "零": 0, "一": 1, "二": 2, "两": 2, "三": 3,
             "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

_DATE_RE = re.compile(
    r"(?P<num>(?<!\d)\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}(?!\d))"
    r"|(?P<numcn>(?<!\d)\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}(?!\d)(?:\s*日)?)"
    r"|(?P<cn>[〇零一二三四五六七八九]{4}\s*年\s*"
    r"[〇零一二三四五六七八九十]{1,3}\s*月\s*[〇零一二三四五六七八九十]{1,3}\s*日?)"
)


def _cn_year(s: str) -> int | None:
    out = ""
    for ch in s:
        if ch in ("〇", "零"):
            out += "0"
        elif ch in _CN_DIGIT:
            out += str(_CN_DIGIT[ch])
        else:
            return None
    return int(out) if out else None


def _cn_digit(s: str) -> int | None:
    if s == "":
        return 0
    if len(s) == 1 and s in _CN_DIGIT:
        return _CN_DIGIT[s]
    return None


def _cn_small(s: str) -> int | None:
    """解析 1~31 的中文数字（一月/十五/二十/三十一）。"""
    s = s.strip()
    if s.isdigit():
        return int(s)
    if "十" in s:
        left, _, right = s.partition("十")
        tens = _cn_digit(left) if left else 1
        ones = _cn_digit(right) if right else 0
        if tens is None or ones is None:
            return None
        return tens * 10 + ones
    return _cn_digit(s) if len(s) == 1 else None


def _safe(y, m, d):
    try:
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def parse_date(text: str) -> date | None:
    m = _DATE_RE.search(text or "")
    if not m:
        return None
    if m.group("num"):
        y, mo, d = re.split(r"[-/.]", m.group("num"))
        return _safe(int(y), int(mo), int(d))
    if m.group("numcn"):
        m2 = re.match(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})", m.group("numcn"))
        return _safe(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
    if m.group("cn"):
        m3 = re.match(
            r"([〇零一二三四五六七八九]{2,4})\s*年\s*"
            r"([〇零一二三四五六七八九十]{1,3})\s*月\s*([〇零一二三四五六七八九十]{1,3})",
            m.group("cn"),
        )
        return _safe(_cn_year(m3.group(1)), _cn_small(m3.group(2)), _cn_small(m3.group(3)))
    return None


def iter_date_spans(text: str) -> Iterator[tuple[int, int, date]]:
    """保留原文偏移，同一日期可能出现在不同语境。"""
    for m in _DATE_RE.finditer(text or ""):
        d = parse_date(m.group(0))
        if d:
            yield m.start(), m.end(), d


def find_dates(text: str) -> list[tuple[str, date]]:
    """按出现顺序返回 [(原文片段, 日期)]。"""
    return [(text[start:end], day) for start, end, day in iter_date_spans(text)]
