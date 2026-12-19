"""三要素归案：案号精确匹配 → 当事人 + 案由辅助打分 → 新建案件。"""
from __future__ import annotations

import json

from ..extract.validators import normalize_case_number
from ..models.schemas import ExtractedFields


def _parties(parties) -> set[tuple[str, str]]:
    if isinstance(parties, str):
        try:
            parties = json.loads(parties)
        except ValueError:
            return set()
    out = set()
    for p in parties or []:
        if hasattr(p, "model_dump"):
            p = p.model_dump()
        if isinstance(p, dict) and p.get("role") and p.get("name"):
            out.add((p["role"].strip(), p["name"].strip()))
    return out


def score_case(doc: ExtractedFields, case: dict) -> float:
    """案号 100 分；无案号时，仅接受双方当事人和案由同时吻合。"""
    if doc.case_number:
        if normalize_case_number(doc.case_number) == normalize_case_number(case.get("case_number") or ""):
            return 100.0
        return -1.0

    if doc.extra.get("case_numbers") or doc.extra.get("model_case_hints"):
        return -1.0
    if not doc.cause or doc.cause != case.get("cause"):
        return -1.0
    parties = _parties(doc.parties)
    if len({name for _, name in parties}) < 2 or len({role for role, _ in parties}) < 2:
        return -1.0
    if parties == _parties(case.get("parties")):
        return 60.0
    return -1.0


def match_case(doc: ExtractedFields, cases: list[dict], threshold: float = 60.0) -> dict | None:
    """存在多个匹配案件时不自动归案。"""
    matches = [case for case in cases if score_case(doc, case) >= threshold]
    return matches[0] if len(matches) == 1 else None
