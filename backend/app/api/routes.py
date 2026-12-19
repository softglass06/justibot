"""FastAPI 入口。演示与本地案卷使用独立文件。"""
from __future__ import annotations

import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile

from .. import workflow
from ..core.config import settings
from ..db.store import Store
from ..demo import DEMO_DATE, seed
from ..ingest.loader import EXTS, MAX_SIZE
from ..pipeline import migrate, process_document

router = APIRouter()


def _store(x_workspace: str = Header(default="local")):
    if x_workspace not in ("local", "demo"):
        raise HTTPException(400, "未知的工作区")
    demo = x_workspace == "demo"
    if settings.demo_only and not demo:
        raise HTTPException(403, "评审演示模式已关闭本地数据访问")
    store = Store(os.path.join(settings.data_dir, "demo.db"), DEMO_DATE) if demo else Store(settings.db_path)
    try:
        if demo:
            seed(store)
        else:
            migrate(store)
        yield store
    finally:
        store.close()


DB = Annotated[Store, Depends(_store)]


@router.get("/health")
def health():
    return {"ok": True, "app": settings.app_name, "llm_mode": settings.llm_mode,
            "demo_only": settings.demo_only}


@router.get("/workbench")
def workbench(store: DB):
    return workflow.workbench(store)


@router.post("/demo/reset")
def reset(store: DB, x_workspace: str = Header(default="local")):
    if x_workspace != "demo":
        raise HTTPException(403, "只允许重置虚构演示数据")
    seed(store, reset=True)
    return {"ok": True}


@router.post("/documents")
def upload_document(store: DB, file: UploadFile = File(...), case_id: int | None = Form(None),
                    x_workspace: str = Header(default="local")):
    if x_workspace != "local":
        raise HTTPException(403, "请在本地工作区导入文书")
    filename = Path((file.filename or "").replace("\\", "/")).name
    ext = Path(filename).suffix.lower()
    if ext not in EXTS:
        raise ValueError("仅支持文字版 PDF、TXT、MD、CSV，请先识别图片或扫描件")
    data = file.file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "单份文书不能超过 10 MB")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "input" + ext)
        path.write_bytes(data)
        return process_document(str(path), filename, store, case_id)


@router.get("/documents/{did}")
def document(did: int, store: DB):
    doc = store.document(did)
    doc["history"] = store.rows(
        "SELECT action,note,at FROM history WHERE document_id=? ORDER BY id DESC", did)
    return doc


@router.get("/cases")
def list_cases(store: DB):
    return store.list_cases()


@router.get("/cases/{cid}/documents")
def case_documents(cid: int, store: DB):
    return store.list_documents(cid)


@router.get("/deadlines")
def list_deadlines(store: DB):
    return sorted(workflow.ledger(store), key=lambda row: row["due_date"])


@router.post("/tasks/{did}/preview")
def preview(did: int, data: workflow.Selection, store: DB):
    return workflow.preview(store, store.document(did), data)


@router.post("/tasks/{did}/submit")
def submit(did: int, data: workflow.Submit, store: DB):
    workflow.submit(store, did, data)
    return {"ok": True}


@router.post("/tasks/{did}/decision")
def decision(did: int, data: workflow.Decision, store: DB):
    workflow.decide(store, did, data)
    return {"ok": True}


@router.get("/tasks/{did}/calendar")
def calendar(did: int, store: DB, x_workspace: str = Header(default="local")):
    task = store.document(did)
    record = task["record"]
    if task["stage"] != "active" or record.get("recheck"):
        raise HTTPException(409, "仅能导出已复核且待办理的事项")
    # 导出的日历默认不含人名、案号和原文。开庭仅作日期提醒。
    due = date.fromisoformat(record["due"])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    label = workflow.DEADLINE_RULES[task["rule_key"]].label
    prefix = "演示·" if x_workspace == "demo" else ""
    data = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//JustiBot//Worklist//ZH",
        "BEGIN:VEVENT", f"UID:{x_workspace}-{did}@justibot.local", f"DTSTAMP:{stamp}",
        f"SEQUENCE:{task['version']}", f"DTSTART;VALUE=DATE:{due:%Y%m%d}",
        f"DTEND;VALUE=DATE:{due + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{prefix}案案通 · {label} #{did}", "CLASS:PRIVATE",
        "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:案案通期限提醒",
        "END:VALARM", "END:VEVENT", "END:VCALENDAR", ""]
    return Response("\r\n".join(data), media_type="text/calendar",
                    headers={"Content-Disposition": f'attachment; filename="justibot-{did}.ics"'})
