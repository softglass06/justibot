"""规则抽取收件事实。可选模型仅补充缺失的描述信息。"""
from __future__ import annotations

from ..deadline.dates import parse_date
from ..llm.factory import get_provider
from ..models.schemas import ExtractedFields, Party
from .classify import classify
from .events import extract_dates
from .llm_extract import LLMOutput, llm_extract
from .metadata import extract_metadata
from .validators import find_amounts

_DESCRIPTIVE_LABELS = {"出生日期", "立案日期", "判决日期", "裁定日期", "借款日期"}


def extract_rules(text: str) -> ExtractedFields:
    doc_type, conf = classify(text)
    fields = ExtractedFields(doc_type=doc_type, confidence=conf, raw_text=text)

    extract_metadata(fields)
    fields.amounts = find_amounts(text)
    fields.dates = extract_dates(text, doc_type)
    return fields


def merge(fields: ExtractedFields, llm: LLMOutput) -> ExtractedFields:
    """禁止模型增删日期、改变文书类型或补写任何期限锚点。"""
    merged = fields.model_copy(deep=True)
    merged.court = fields.court or llm.court
    merged.cause = fields.cause or llm.cause
    if llm.parties and not fields.parties:
        merged.parties = [Party(role=p.role, name=p.name) for p in llm.parties]
    if (merged.parties != fields.parties) or (merged.cause != fields.cause):
        merged.extra["model_case_hints"] = True
    merged.summary = llm.summary or fields.summary

    hints = {parse_date(d.date): d.label for d in llm.dates if d.label in _DESCRIPTIVE_LABELS}
    for event in merged.dates:
        if event.label == "日期" and event.date in hints:
            event.label = hints[event.date]
    return merged


def extract(text: str) -> ExtractedFields:
    """抽取入口：规则兜底 + LLM 增强（LLM 不可用时自动回退规则）。"""
    fields = extract_rules(text)
    provider = get_provider()
    if provider is None:
        return fields
    try:
        return merge(fields, llm_extract(text, provider))
    except Exception:
        return fields
