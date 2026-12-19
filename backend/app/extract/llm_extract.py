"""LLM 结构化抽取：让模型输出 JSON，解析 + Pydantic 校验。

失败（非 JSON / 校验不过 / 网络错误）向上抛异常，由 extractor 兜底回退规则。
"""
from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field

from ..llm.base import LLMProvider

SYSTEM_PROMPT = (
    "你是一名中国法律文书解析助手。从法律文书中提取结构化信息，"
    "只输出 JSON，不要输出任何其他文字、解释或 markdown 代码块标记。"
)

_JSON_SCHEMA = """{
  "doc_type": "判决书",
  "court": "北京市朝阳区人民法院",
  "cause": "民间借贷纠纷",
  "parties": [{"role": "原告", "name": "张三"}],
  "dates": [{"date": "2026-12-01", "label": "判决日期"}],
  "summary": "一句话概括"
}"""

_FIELD_NOTES = (
    "字段说明：\n"
    "- doc_type 取：判决书/裁定书/送达回证/调解书/起诉状/上诉状/答辩状/证据材料/开庭通知/举证通知书/合同/其他\n"
    "- parties 的 role 取：原告/被告/上诉人/被上诉人/申请人/被申请人/第三人\n"
    "- dates 的 label 取：判决日期/裁定日期/送达日期/开庭日期/立案日期/出生日期/借款日期/举证截止/其他\n"
    "- 缺失字段用 null 或空数组，date 用 YYYY-MM-DD\n"
)


class LLMDate(BaseModel):
    date: str
    label: str = "其他"


class LLMParty(BaseModel):
    role: str = ""
    name: str = ""


class LLMOutput(BaseModel):
    doc_type: str | None = None
    court: str | None = None
    cause: str | None = None
    parties: list[LLMParty] = Field(default_factory=list)
    dates: list[LLMDate] = Field(default_factory=list)
    summary: str = ""


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if fence:
        raw = fence.group(1).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM 输出中未找到 JSON")
    return json.loads(raw[start:end + 1])


def _build_prompt(text: str) -> str:
    return (
        "请从下面的法律文书中提取结构化信息，输出一个 JSON 对象，字段结构如下：\n"
        + _JSON_SCHEMA + "\n\n"
        + _FIELD_NOTES + "\n"
        + "文书内容：\n" + text[:8000]
    )


def llm_extract(text: str, provider: LLMProvider) -> LLMOutput:
    prompt = _build_prompt(text)
    raw = provider.complete(prompt, system=SYSTEM_PROMPT, json_mode=True)
    data = _extract_json(raw)
    return LLMOutput.model_validate(data)
