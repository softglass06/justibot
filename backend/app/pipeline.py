"""文书入库只创建核验任务。任何日期都不能绕过经办和复核直接进入台账。"""
from __future__ import annotations

import json
import re

from .ingest.loader import load_document
from .extract.extractor import extract, extract_rules
from .extract.validators import normalize_case_number
from .case.matcher import match_case
from .models.schemas import DocType, ExtractedFields
from .db.store import Store, digest


RULES = {
    DocType.judgment: "appeal_judgment",
    DocType.ruling: "appeal_ruling",
    DocType.complaint: "defense",
    DocType.hearing_notice: "hearing",
    DocType.proof_notice: "evidence",
}


def applicable_rule(fields: ExtractedFields):
    rule = RULES.get(fields.doc_type)
    text = re.sub(r"\s+", "", fields.raw_text)
    if rule in ("appeal_judgment", "appeal_ruling", "defense"):
        if re.search(r"刑事(?:附带民事)?|行政(?:判决书|裁定书|起诉状)|民终\d+号|"
                     r"一审终审|小额诉讼|本(?:判决|裁定)(?:为|系)终审|不得上诉|涉外|"
                     r"境内.{0,5}(?:无|没有)住所|(?:三十|30|３０)日内.{0,36}上诉", text):
            return None
        if rule == "appeal_ruling" and not (
            re.search(r"不予受理|管辖权.{0,6}异议|驳回.{0,12}起诉", text)
            and re.search(r"(?<!三)十日内.{0,36}上诉|10日内.{0,36}上诉", text)
        ):
            return None
    return rule


def register(store, did, fields, legacy=False):
    key = applicable_rule(fields)
    stage = "check" if key else "filed"
    store.conn.execute(
        "INSERT INTO intake(document_id,digest,rule_key,stage) VALUES(?,?,?,?)",
        (did, digest(fields.raw_text), key, stage))
    note = "历史文书重新核验，旧推算日期未沿用" if legacy else fields.doc_type.value
    store.log(did, "接收文书", note, {})


def migrate(store: Store):
    """保留原表及原文，用新规则重读旧抽取快照。"""
    sql = """SELECT id,fields,case_id FROM documents
             WHERE NOT EXISTS (SELECT 1 FROM intake WHERE document_id=documents.id)"""
    if not store.conn.execute(sql).fetchone():
        return
    with store.write():
        for row in store.rows(sql):
            fields = extract_rules(json.loads(row["fields"]).get("raw_text", ""))
            store.conn.execute("UPDATE documents SET doc_type=?,fields=? WHERE id=?",
                               (fields.doc_type.value, fields.model_dump_json(), row["id"]))
            case = store.get_case(row["case_id"])
            if case:
                store.save_case(case, fields, case["name"])
            register(store, row["id"], fields, legacy=True)


def import_fields(store, fields, filename, case_id=None):
    """调用者持有写事务。按案号精确匹配回证，重复上传返回已有记录。"""
    case = store.get_case(case_id) if case_id is not None else match_case(fields, store.list_cases())
    if case_id is not None and not case:
        raise ValueError("指定案件不存在")
    if fields.extra.get("case_numbers") and not (
        case and normalize_case_number(case["case_number"] or "") in fields.extra["case_numbers"]
    ):
        raise ValueError("文书含多个案号，请指定对应的已有案件，或拆分文书后再导入")
    if case and fields.case_number and case["case_number"] and fields.case_number != normalize_case_number(case["case_number"]):
        raise ValueError("文书案号与指定案件冲突，请核对后重试")
    if fields.doc_type == DocType.receipt and not (case_id or fields.case_number):
        raise ValueError("回证缺少案号，请在导入时指定所属案件")
    existing = store.rows("""SELECT d.id,case_id FROM documents d
                             JOIN intake i ON d.id=i.document_id WHERE i.digest=?""",
                          digest(fields.raw_text))
    for old in existing:
        if (case and old["case_id"] == case["id"]) or (not case and not case_id):
            return old["id"], True
    case = store.save_case(case, fields, filename)
    did = store.conn.execute(
        "INSERT INTO documents(filename,doc_type,case_id,fields) VALUES (?,?,?,?)",
        (filename, fields.doc_type.value, case["id"], fields.model_dump_json())).lastrowid
    register(store, did, fields)
    if fields.doc_type == DocType.receipt:
        # 新回证只撤回相应待复核任务。已生效的提醒保留并显著标注，避免静默消失。
        for task in store.list_documents(case["id"]):
            if task["stage"] not in {"check", "review", "active"}:
                continue
            if not task["rule_key"].startswith("appeal_") and task["rule_key"] != "defense":
                continue
            if fields.extra.get("served_type") not in (None, "", task["doc_type"]):
                continue
            record = store.document(task["id"])["record"]
            if task["stage"] == "active":
                record["recheck"] = True
            store.transition(task["id"], "check" if task["stage"] == "review" else task["stage"],
                             record, "新增回证", filename)
    return did, False


def process_document(path: str, filename: str, store: Store, case_id: int | None = None):
    fields = extract(load_document(path))
    with store.write():
        did, duplicate = import_fields(store, fields, filename, case_id)
        item = store.document(did)
        return {"document": {k: item[k] for k in ("id", "filename", "doc_type", "stage", "case_id")},
                "duplicate": duplicate, "case": store.get_case(item["case_id"]),
                "fields": item["fields"], "deadlines": []}
