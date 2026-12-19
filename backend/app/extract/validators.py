"""正则校验器：案号 / 金额 / 身份证。确定性兜底，供抽取层做二次校验。"""
from __future__ import annotations

import re
import unicodedata

# 案号：如 （2024）京0105民初1234号 / (2024)最高法民申567号
CASE_NUMBER_RE = re.compile(r"[（(]\d{4}[）)][\u4e00-\u9fff]{1,5}\d{0,6}[\u4e00-\u9fff]{1,8}\d{1,12}号")

# 金额：人民币/金额/共计/价款… + 数字 + 元/万元
AMOUNT_RE = re.compile(
    r"(?:人民币|金额|共计|合计|价款|标的|欠款|赔偿|支付)[^\d]{0,12}?"
    r"(\d[\d,]*(?:\.\d{1,2})?)\s*(万元|元)"
)

# 身份证号
ID_CARD_RE = re.compile(
    r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])"
    r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
)


def normalize_case_number(number: str) -> str:
    compact = "".join(unicodedata.normalize("NFKC", number).split())
    return compact.replace("(", "（").replace(")", "）")


def find_case_numbers(text: str) -> list[str]:
    return list(dict.fromkeys(CASE_NUMBER_RE.findall(normalize_case_number(text))))


def find_case_number(text: str) -> str | None:
    numbers = find_case_numbers(text)
    return numbers[0] if len(numbers) == 1 else None


def find_amounts(text: str) -> list[str]:
    return [m.group(0) for m in AMOUNT_RE.finditer(text)]
