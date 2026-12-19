"""文书类型识别：关键词规则版（离线可用）。LLM 增强时用它做兜底/初判。"""
from __future__ import annotations

import re

from ..models.schemas import DocType

# 先认标题。回证会列明送达的文书，判决书末段也常出现“上诉状”。
_TITLES = {
    DocType.receipt: r"(?:电子)?送达(?:回证|回执|凭证|确认回执)",
    DocType.judgment: r"(?:民事|行政|刑事)?判决书",
    DocType.ruling: r"(?:民事|行政|刑事)?裁定书",
    DocType.mediation: r"(?:民事)?调解书",
    DocType.complaint: r"(?:民事)?起诉状(?:副本)?",
    DocType.appeal: r"(?:民事)?上诉状",
    DocType.defense: r"(?:民事)?答辩状",
    DocType.hearing_notice: r"(?:开庭)?传票|开庭通知书?",
    DocType.proof_notice: r"举证通知书?",
    DocType.evidence: r"证据(?:清单|目录|材料)",
    DocType.contract: r"[\u4e00-\u9fff]{0,16}(?:合同|协议)书?",
}
_TITLE_RE = re.compile(
    r"^(?:#{1,6})?(?:[^。；：:\n]{1,32}法院)?(?:《)?(?:"
    + "|".join(f"(?P<{dt.name}>{pattern})" for dt, pattern in _TITLES.items())
    + r")(?=$|[（(》【]|案号)", re.MULTILINE
)

_KEYWORDS: dict[DocType, tuple[str, ...]] = {
    DocType.receipt: ("送达回证", "送达回执", "送达凭证", "受送达人", "签收日期"),
    DocType.judgment: ("判决书", "判决如下", "本院认为", "驳回", "维持原判"),
    DocType.ruling: ("裁定书", "裁定如下", "准许撤回", "不予受理", "驳回起诉"),
    DocType.mediation: ("调解书", "调解协议", "达成如下协议"),
    DocType.complaint: ("起诉状", "诉讼请求", "事实与理由", "提起诉讼"),
    DocType.appeal: ("上诉状", "上诉人", "不服", "提起上诉"),
    DocType.defense: ("答辩状", "答辩意见", "答辩人"),
    DocType.hearing_notice: ("开庭通知", "传票", "开庭时间", "出庭", "开庭审理"),
    DocType.proof_notice: ("举证通知书", "举证期限", "举证责任"),
    DocType.evidence: ("证据清单", "证据名称", "证明目的", "证据材料"),
    DocType.contract: ("合同", "协议", "甲方", "乙方", "违约责任"),
}


def classify(text: str) -> tuple[DocType, float]:
    """返回 (文书类型, 置信度)。只看前 4000 字（标题 + 首部通常足够判断）。"""
    head = re.sub(r"[^\S\n]+", "", text[:4000].lstrip("\ufeff"))
    title = _TITLE_RE.search(head[:400])
    if title:
        return DocType[title.lastgroup], 1.0
    scores: dict[DocType, int] = {}
    for dt, kws in _KEYWORDS.items():
        scores[dt] = sum(head.count(k) for k in kws)
    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        return DocType.other, 0.0
    total = sum(scores.values())
    return best, round(scores[best] / total, 3)
