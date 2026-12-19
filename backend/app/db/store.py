"""单机工作区。旧期限表只保留存档，未复核的历史日期不进入新台账。"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date

from ..models.schemas import ExtractedFields


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def digest(text: str) -> str:
    return hashlib.sha256(text.strip().replace("\r\n", "\n").encode()).hexdigest()


class Store:
    def __init__(self, db_path: str, today: date | None = None):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.conn = sqlite3.connect(db_path, timeout=10, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.today = today or date.today()
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY, case_number TEXT, name TEXT, cause TEXT, parties TEXT,
                status TEXT DEFAULT '进行中', created_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY, filename TEXT, doc_type TEXT, case_id INTEGER,
                fields TEXT, stored_path TEXT, created_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS intake (
                document_id INTEGER PRIMARY KEY REFERENCES documents(id),
                digest TEXT NOT NULL, rule_key TEXT, stage TEXT NOT NULL,
                version INTEGER DEFAULT 0, record TEXT DEFAULT '{}'
            );
            CREATE INDEX IF NOT EXISTS intake_hash ON intake(digest);
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, document_id INTEGER, action TEXT, note TEXT,
                snapshot TEXT, at TEXT DEFAULT (datetime('now','localtime'))
            );
        """)

    def close(self):
        self.conn.close()

    @contextmanager
    def write(self):
        if self.conn.in_transaction:
            yield
            return
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            yield

    def rows(self, sql, *params):
        return [dict(r) for r in self.conn.execute(sql, params)]

    def list_cases(self):
        return self.rows("SELECT * FROM cases ORDER BY id DESC")

    def get_case(self, cid: int):
        rows = self.rows("SELECT * FROM cases WHERE id=?", cid)
        return rows[0] if rows else {}

    def save_case(self, case: dict | None, fields: ExtractedFields, filename: str):
        parties = encode([p.model_dump() for p in fields.parties])
        if case is None:
            cur = self.conn.execute(
                "INSERT INTO cases(case_number,name,cause,parties) VALUES(?,?,?,?)",
                (fields.case_number, fields.case_number or filename, fields.cause, parties))
            return self.get_case(cur.lastrowid)
        # 回证可能先于判决书入库，后到的文书补齐缺失字段。
        self.conn.execute("""
            UPDATE cases SET cause=coalesce(cause,?), case_number=coalesce(case_number,?),
            parties=CASE WHEN parties IS NULL OR parties='[]' THEN ? ELSE parties END
            WHERE id=?""", (fields.cause, fields.case_number, parties, case["id"]))
        return self.get_case(case["id"])

    def list_documents(self, case_id: int | None = None):
        sql = """SELECT d.id,filename,doc_type,case_id,created_at,stage,rule_key,version,
                 json_extract(fields,'$.court') AS court,
                 json_extract(fields,'$.extra.recipient') AS recipient
                 FROM documents d JOIN intake i ON d.id=i.document_id"""
        if case_id is None:
            return self.rows(sql + " ORDER BY d.id DESC")
        return self.rows(sql + " WHERE case_id=? ORDER BY d.id DESC", case_id)

    def document(self, did):
        rows = self.rows("""SELECT d.id,filename,doc_type,case_id,created_at,fields,
                          stage,rule_key,version,record FROM documents d JOIN intake i
                          ON d.id=i.document_id WHERE d.id=?""", did)
        if not rows:
            raise LookupError("文书不存在")
        item = rows[0]
        for key in ("fields", "record"):
            item[key] = json.loads(item[key])
        return item

    def log(self, did, action, note, record):
        self.conn.execute("INSERT INTO history(document_id,action,note,snapshot) VALUES (?,?,?,?)",
                          (did, action, note, encode(record)))

    def transition(self, did, stage, record, action, note):
        self.conn.execute("UPDATE intake SET stage=?,record=?,version=version+1 WHERE document_id=?",
                          (stage, encode(record), did))
        self.log(did, action, note, record)
