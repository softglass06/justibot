"""按每次日期出现的位置取证，关键日期只接受明确语义。"""
from __future__ import annotations

import re

from ..deadline.dates import iter_date_spans
from ..models.schemas import DateEvent, DocType
from .metadata import served_types

_BOUNDARY = re.compile(r"[。；;，,！？\r\n]")
_SERVICE = re.compile(r"(?:送达|签收)(?:日期|时间|日)(?:为|是|[:：])?$")
_HEARING = re.compile(r"(?:开庭|出庭|到庭|应到)(?:日期|时间|日)(?:为|是|[:：])?$")
_PROOF = re.compile(
    r"(?:举证(?:期限)?|提交证据)(?:截[止至]|届满|到期)(?:日期|时间|日)?(?:为|至|到|[:：])?$"
    r"|举证期限(?:为|至|到|[:：])$"
)


def _label(before: str, after: str, kind: DocType) -> str:
    if after.startswith("出生") or re.search(r"出生(?:日期|时间|于)[:：]?$", before):
        return "出生日期"
    if after.startswith("立案") or re.search(r"立案(?:日期|时间)[:：]?$", before):
        return "立案日期"
    if re.search(r"判决日期[:：]?$", before):
        return "判决日期"
    if re.search(r"裁定日期[:：]?$", before):
        return "裁定日期"

    # 假设、预定送达和被撤销的日期不能作为已发生的事实。
    if re.search(r"如果|假设|假如|若|如(?:于|送达|签收)|倘|原(?:定|开庭|送达|签收)|取消|作废|暂定|预计|拟于|计划|未于", before):
        return "日期"
    if re.search(r"取消|作废|暂定|未送达|未签收|失败|无效|延期", after):
        return "日期"

    if not re.match(r"前|后|起|至|之日起|以内|之前|以前", after) and not re.search(r"将于|应于|须于|需于", before):
        # “起诉状副本送达日期”等其他文书的送达事实不能套用到本判决。
        if _SERVICE.search(before) and (kind == DocType.receipt or served_types(before) <= {kind.value}):
            return "送达日期"
        if kind == DocType.receipt and (
            re.search(r"(?:实际送达|实际签收|已送达|已签收)于[:：]?$", before)
            or (before.endswith("于") and re.match(r"(?:已)?(?:签收|送达)", after))
        ):
            return "送达日期"
    if _HEARING.search(before):
        return "开庭日期"
    if kind == DocType.hearing_notice and (
        before.endswith(("开庭定于", "开庭改为", "开庭改至"))
        or (before.endswith(("定于", "将于", "于", "改至")) and "开庭" in after)
    ):
        return "开庭日期"
    if _PROOF.search(before) and not after.startswith(("起", "至", "到", "之日起")):
        return "举证截止"
    if kind == DocType.proof_notice and (
        (before.endswith("于") and re.match(r"(?:之)?前(?:完成举证|举证|提交证据)", after))
        or (re.search(r"举证期限.{1,24}至$", before) and after.startswith("止"))
    ):
        return "举证截止"
    return "日期"


def extract_dates(text: str, kind: DocType) -> list[DateEvent]:
    events = []
    seen = set()
    for start, end, day in iter_date_spans(text):
        # 只在当前分句内找标签，允许表单字段名和日期之间换行。
        left = text[max(0, start - 48):start]
        # 去掉字段冒号后的空白仅供分句，拼回原文时仍保留这些字符。
        prefix = left.rstrip() if left.rstrip().endswith(("：", ":")) else left
        before = _BOUNDARY.split(prefix)[-1] + left[len(prefix):]
        after = _BOUNDARY.split(text[end:end + 40])[0]
        label = _label("".join(before.split()), "".join(after.split()), kind)
        if (day, label) in seen:
            continue
        seen.add((day, label))
        raw = text[start - len(before):end + len(after)]
        events.append(DateEvent(date=day, label=label, raw=raw.strip()))
    return events
