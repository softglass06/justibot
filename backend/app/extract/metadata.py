"""民事文书首部和送达回证的离线字段。"""
from __future__ import annotations

import re

from ..models.schemas import DocType, ExtractedFields, Party
from .validators import find_case_numbers

_COURT = re.compile(r"^(?:审理法院[:：]|法院[:：])?([\u4e00-\u9fff]{2,32}?法院)", re.M)
_ROLES = r"原告|被告|第三人|被上诉人|上诉人|被申请人|申请人"
_PARTY = re.compile(
    rf"(?:^|[；;，,])({_ROLES})(?:[（(][^（）()\n]{{1,16}}[)）])?"
    r"(?:[一二三四五\d]+)?(?:[:：]|(?=[\u4e00-\u9fff·]{2,5}[，,](?:男|女|住)))"
    r"([^，,；;。:：\n]{1,60})", re.M
)
_CAUSE = re.compile(r"案由[:：]?([^，,；;。:：\n]{2,36}?纠纷|[^，,；;。:：\n]{2,36})")
_RECIPIENT = re.compile(
    rf"受送达人(?!签收|签字|已?于|应于|须于)(?:姓名|名称)?[:：]?(?:(?:{_ROLES})[:：]?)?"
    r"([^；;。:：\n]{1,60})"
)
_SERVED = re.compile(
    r"(?:送达文书(?:名称)?|送达材料|送达内容|文书名称|送达文件)(?:及件数)?[:：]?([^\n；;。]+)"
)


def _only(values: set[str]) -> str:
    return next(iter(values)) if len(values) == 1 else ""


def served_types(line: str) -> set[str]:
    """仅识别明示的文书名；一张回证可能列多种材料。"""
    kinds = (DocType.judgment, DocType.ruling, DocType.complaint, DocType.appeal,
             DocType.mediation, DocType.proof_notice, DocType.hearing_notice, DocType.defense)
    served = {kind.value for kind in kinds if kind.value in line}
    if "传票" in line:
        served.add(DocType.hearing_notice.value)
    return served


def extract_metadata(fields: ExtractedFields) -> None:
    numbers = find_case_numbers(fields.raw_text)
    if len(numbers) == 1:
        fields.case_number = numbers[0]
    elif numbers:
        fields.extra["case_numbers"] = numbers

    head = re.sub(
        rf"[ \t，,；;]+(?=(?:{_ROLES}|受送达人|送达文书|(?:签收|送达)(?:日期|时间)|案由|案号)\s*[:：])",
        "\n", fields.raw_text[:4000].lstrip("\ufeff"),
    )
    head = re.sub(r"[^\S\n]+", "", head)
    if court := _COURT.search(head[:240]):
        fields.court = court[1]
    if fields.doc_type == DocType.receipt or "受送达人" in head:
        recipient = _only(set(_RECIPIENT.findall(head)))
        fields.extra["recipient"] = "" if re.search(r"[、，,]|等人|待核|不详", recipient) else recipient
    if fields.doc_type == DocType.receipt:
        fields.extra["served_type"] = _only(served_types("\n".join(_SERVED.findall(head))))

    parties = dict.fromkeys(_PARTY.findall(head))
    fields.parties = [Party(role=role, name=name) for role, name in parties]
    if cause := _CAUSE.search(head):
        fields.cause = cause[1]
    else:
        # 常见叙述“原告张三与被告李四民间借贷纠纷一案”。
        for party in fields.parties:
            pattern = re.escape(party.name) + r"(?:之间的|之间|的)?([^与，,；;。：:\n]{1,24}纠纷)一案"
            if cause := re.search(pattern, head):
                fields.cause = cause[1]
                break
