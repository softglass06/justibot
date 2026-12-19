"""送达凭证比对、双人署名复核和提醒台账。所有试算与转态均由服务端执行。"""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .core.config import settings
from .core.deadline_rules import DEADLINE_RULES
from .deadline.engine import DeadlineEngine
from .models.schemas import DocType

ENGINE = DeadlineEngine(settings.warn_days, settings.urgent_days)
LABELS = {"hearing": "开庭日期", "evidence": "举证截止"}
SERVICE = {"defense", "appeal_judgment", "appeal_ruling"}


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int
    source: int | None = None
    anchor: date
    recipient: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=400)


class Submit(Selection):
    owner: str = Field(min_length=1, max_length=30)
    reviewer: str = Field(min_length=1, max_length=30)
    verified: bool


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int
    action: Literal["approve", "return", "complete", "reopen", "exclude"]
    note: str = Field(default="", max_length=400)
    actor: str = Field(min_length=1, max_length=30)


def calculate(store, rule, anchor):
    if not 1900 <= anchor.year <= 2099:
        raise ValueError("日期超出可核验范围（1900 至 2099 年）")
    d = ENGINE.compute(rule, anchor, today=store.today)
    return {"anchor": anchor.isoformat(), "due": d.due_date.isoformat(),
            "start": (anchor + timedelta(days=rule in SERVICE)).isoformat(),
            "nominal": d.nominal_date.isoformat(), "verified_calendar": d.calendar_verified,
            "calculation": d.calculation, "shift": (d.due_date - d.nominal_date).days}


def candidates(store, task):
    """不因同案而采用其他种类文书的回证，也不自动替当事人选择。"""
    key = task["rule_key"]
    label = LABELS.get(key, "送达日期")
    sources = [task]
    if key in SERVICE:
        for item in store.list_documents(task["case_id"]):
            if item["doc_type"] == DocType.receipt.value:
                receipt = store.document(item["id"])
                if receipt["fields"].get("extra", {}).get("served_type") == task["doc_type"]:
                    sources.append(receipt)
    choices = []
    for source in sources:
        fields = source["fields"]
        recipient = fields.get("extra", {}).get("recipient") or ""
        for e in fields["dates"]:
            if e["label"] != label or not e["raw"] or e["raw"] not in fields["raw_text"]:
                continue
            day = date.fromisoformat(e["date"])
            if not 1900 <= day.year <= 2099 or (key in SERVICE and day > store.today):
                continue
            choices.append({"source": source["id"], "filename": source["filename"],
                            "excerpt": e["raw"], "recipient": recipient,
                            **calculate(store, key, day)})
    return sorted(choices, key=lambda c: (c["anchor"], c["source"]))


def workbench(store):
    tasks = []
    for row in store.rows("""SELECT d.id,d.case_id,d.filename,d.doc_type,i.stage,i.rule_key,
                  i.record,i.version,d.created_at,json_extract(d.fields,'$.court') AS court
                  FROM intake i JOIN documents d ON i.document_id=d.id
                  WHERE i.rule_key IS NOT NULL ORDER BY d.id DESC"""):
        key = row["rule_key"]
        rule = DEADLINE_RULES[key]
        row.update(label=rule.label, days=rule.duration_days,
                   record=json.loads(row["record"]), choices=[])
        if row["stage"] in ("check", "review", "active"):
            row["choices"] = candidates(store, store.document(row["id"]))
        if row["stage"] in ("review", "active", "done"):
            left = (date.fromisoformat(row["record"]["due"]) - store.today).days
            row.update(days_left=left, priority="critical" if left <= settings.urgent_days
                       else "warning" if left <= settings.warn_days else "normal")
        tasks.append(row)
    cases = store.list_cases()
    for case in cases:
        case["parties"] = json.loads(case["parties"] or "[]")
    return {"today": store.today, "tasks": tasks, "cases": cases, "documents": store.list_documents()}


def check_state(task, version, stage):
    if task["version"] != version or task["stage"] not in stage:
        raise RuntimeError("记录已变更，请刷新后重新核对")


def preview(store, task, sel):
    check_state(task, sel.version, {"check"})
    key = task["rule_key"]
    if key in SERVICE and sel.anchor > store.today:
        raise ValueError("送达日期不能晚于工作日历的今天")
    if sel.source is not None:
        for c in candidates(store, task):
            if c["source"] == sel.source and c["anchor"] == sel.anchor.isoformat():
                if c["recipient"] and c["recipient"] != sel.recipient:
                    raise ValueError("受送达人和原始凭证不一致")
                return {**c, "recipient": sel.recipient, "note": sel.note}
        raise ValueError("凭证与本案文书或日期不匹配，请核对原文")
    if len(sel.note) < 3:
        raise ValueError("请填写人工核验依据，如回证编号、页码及签收说明")
    return {**calculate(store, key, sel.anchor), "recipient": sel.recipient,
            "source": None, "filename": "人工补录", "note": sel.note, "excerpt": sel.note}


def submit(store, did, sel):
    with store.write():
        task = store.document(did)
        record = preview(store, task, sel)
        if not sel.verified:
            raise ValueError("请核实适用条件及原始凭证")
        if task["rule_key"] in SERVICE and not sel.recipient:
            raise ValueError("请填写我方受送达人")
        if sel.owner == sel.reviewer:
            raise ValueError("经办人与复核律师需分别署名")
        if not record["verified_calendar"]:
            raise ValueError("未配置到期年份调休表，请人工核实，此处仅可试算")
        record.update(owner=sel.owner, reviewer=sel.reviewer)
        store.transition(did, "review", record, "提交复核",
                         f"{sel.owner} → {sel.reviewer} · {record['recipient']} {record['anchor']} → {record['due']}")


ACTIONS = {
    "approve": ({"review"}, "active", "复核通过"),
    "return": ({"review", "active"}, "check", "退回核验"),
    "complete": ({"active"}, "done", "办结"),
    "reopen": ({"done", "excluded"}, "check", "重新核验"),
    "exclude": ({"check"}, "excluded", "无需跟进"),
}


def decide(store, did, decision):
    with store.write():
        task = store.document(did)
        stages, target, label = ACTIONS[decision.action]
        check_state(task, decision.version, stages)
        r = task["record"]
        if task["stage"] == "review" and decision.actor != r["reviewer"]:
            raise ValueError("请由指定复核律师署名处理")
        if decision.action != "approve" and not decision.note:
            raise ValueError("请填写操作原因或办理结果")
        if decision.action == "approve":
            current = calculate(store, task["rule_key"], date.fromisoformat(r["anchor"]))
            if current["due"] != r["due"] or not current["verified_calendar"]:
                raise ValueError("日历规则有变化，请退回重新核验")
        if decision.action == "complete" and r.get("recheck"):
            raise ValueError("新增了回证，请先退回核验")
        r["last_note"] = decision.note
        store.transition(did, target, r, label, f"{decision.actor} · {decision.note or '已核对送达或指定日期'}")


def ledger(store):
    return [dict(t, due_date=t["record"]["due"], anchor_date=t["record"]["anchor"],
                 status="done" if t["stage"] == "done" else "overdue" if t["days_left"] < 0 else "pending")
            for t in workbench(store)["tasks"] if t["stage"] in {"active", "done"}]
