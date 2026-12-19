"""按已核对的日期计算期限候选值，保留顺延前的日期与推算过程。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ..core.deadline_rules import DEADLINE_RULES
from .calendar_cn import adjust_last_day, is_rest_day


@dataclass
class ComputedDeadline:
    rule_key: str
    label: str
    anchor_date: date
    due_date: date
    days_left: int
    priority: str  # critical / warning / normal
    status: str    # pending / overdue
    nominal_date: date
    calendar_verified: bool
    calculation: str


class DeadlineEngine:
    def __init__(self, warn_days: int = 7, urgent_days: int = 3):
        self.warn_days = warn_days
        self.urgent_days = urgent_days

    def compute(
        self,
        rule_key: str,
        anchor_date: date,
        today: date | None = None,
        case_number: str = "",
        source_doc: str = "",
    ) -> ComputedDeadline | None:
        rule = DEADLINE_RULES.get(rule_key)
        if rule is None:
            return None
        today = today or date.today()

        if rule.duration_days is None:
            nominal = due = anchor_date
            verified = True  # 显式日期无须推算末日
            detail = f"按法院通知保留 {due} 提醒"
            if is_rest_day(due):
                detail += "。当日为休息日，请向法院核实"
        else:
            # 期间内的休假日也参与计数，只有最后一天可能需要顺延。
            span = timedelta(days=rule.duration_days)
            if anchor_date > date.max - span:
                return None
            nominal = anchor_date + span
            due, verified = adjust_last_day(nominal)
            detail = f"从 {anchor_date} 的次日起算，第 {rule.duration_days} 日为 {nominal}"
            if not verified:
                detail += "。缺少相应年份的调休日历，仅供参考，请人工核对末日"
            elif due != nominal:
                detail += f"，遇休假顺延至 {due}"
            if verified and due.weekday() >= 5:
                detail += "（调休上班日）"

        days_left = (due - today).days
        status = "overdue" if days_left < 0 else "pending"
        if not verified or days_left <= self.urgent_days:
            priority = "critical"
        elif days_left <= self.warn_days:
            priority = "warning"
        else:
            priority = "normal"

        basis = rule.article if rule.duration_days is None else f"第85条及{rule.article}"
        return ComputedDeadline(
            rule_key=rule_key, label=rule.label, anchor_date=anchor_date, due_date=due,
            days_left=days_left, priority=priority, status=status, nominal_date=nominal,
            calendar_verified=verified, calculation=f"{detail}。参见《民事诉讼法》{basis}。",
        )
