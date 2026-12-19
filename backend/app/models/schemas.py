"""数据模型（Pydantic v2）。贯穿 抽取 → 归案 → 期限 的契约。"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocType(str, Enum):
    judgment = "判决书"
    ruling = "裁定书"
    receipt = "送达回证"
    mediation = "调解书"
    complaint = "起诉状"
    appeal = "上诉状"
    defense = "答辩状"
    evidence = "证据材料"
    hearing_notice = "开庭通知"
    proof_notice = "举证通知书"
    contract = "合同"
    other = "其他"


class Party(BaseModel):
    role: str  # 原告 / 被告 / 上诉人 / 被上诉人 ...
    name: str


class DateEvent(BaseModel):
    date: date
    label: str = "日期"          # 如 判决日期 / 开庭日期
    rule_key: str | None = None  # 对应的期限规则 key（由推理阶段填）
    raw: str = ""                # 原文片段


class ExtractedFields(BaseModel):
    doc_type: DocType = DocType.other
    confidence: float = 0.0
    case_number: str | None = None
    court: str | None = None
    cause: str | None = None
    parties: list[Party] = Field(default_factory=list)
    dates: list[DateEvent] = Field(default_factory=list)
    amounts: list[str] = Field(default_factory=list)
    summary: str = ""
    raw_text: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class Case(BaseModel):
    id: int | None = None
    case_number: str | None = None
    name: str = "未命名案件"
    cause: str | None = None
    parties: list[Party] = Field(default_factory=list)
    status: str = "进行中"


class Deadline(BaseModel):
    id: int | None = None
    case_id: int | None = None
    case_number: str = ""
    rule_key: str
    label: str
    anchor_date: date | None = None
    due_date: date
    days_left: int
    priority: str  # critical / warning / normal
    status: str    # pending / overdue / done
    source_doc: str = ""
    nominal_date: date | None = None  # 调休顺延前的第 N 日
    calendar_verified: bool = False
    calculation: str = ""
