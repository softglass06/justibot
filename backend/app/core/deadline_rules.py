"""境内普通民事一审的期限候选规则。适用条件和依据见 docs/法定期间知识库.md。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeadlineRule:
    key: str                 # 唯一标识
    label: str               # 中文名
    duration_days: int | None  # 期间天数；None 表示"显式日期"（开庭日/法院指定）
    start_rule: str          # 起算规则语义：next_day 次日 / same_day 当日
    anchor: str              # 锚点说明（从哪一天起算）
    doc_types: tuple[str, ...]  # 通常出现在哪些文书里
    article: str             # 《民事诉讼法》（2023 年修正）


DEADLINE_RULES: dict[str, DeadlineRule] = {
    "appeal_judgment": DeadlineRule(
        "appeal_judgment", "上诉期（判决书）", 15, "next_day", "送达之日起",
        ("判决书",), "第171条",
    ),
    "appeal_ruling": DeadlineRule(
        "appeal_ruling", "上诉期（裁定书）", 10, "next_day", "送达之日起",
        ("裁定书",), "第157、171条",
    ),
    "defense": DeadlineRule(
        "defense", "答辩期", 15, "next_day", "收到起诉状副本之日起",
        ("起诉状", "应诉通知书"), "第128条",
    ),
    "evidence": DeadlineRule(
        "evidence", "举证期限", None, "same_day", "法院指定",
        ("举证通知书",), "第68条",
    ),
    "hearing": DeadlineRule(
        "hearing", "开庭", None, "same_day", "开庭日",
        ("开庭通知", "传票"), "第139条",
    ),
}
