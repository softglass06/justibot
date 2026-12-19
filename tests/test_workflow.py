"""离线 HTTP 流程回归，每个用例都在新建的临时目录中运行。"""
import json
import sqlite3
import sys
import unittest
from contextlib import ExitStack, closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import settings
from app.deadline.calendar_cn import SCHEDULES
from app.main import app


NUMBER = "（2026）沪0115民初1234号"
JUDGMENT = f"民事判决书\n{NUMBER}\n原告：甲方\n被告：乙方\n审判员 王某\n2026年9月10日"
RECEIPT = f"送达回证\n{NUMBER}\n送达文书：民事判决书\n受送达人：甲方\n签收日期：2026年9月16日"
MANUAL = dict(anchor="2026-09-16", recipient="甲方", note="纸质回证第2页，甲方签收")


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        folder = contexts.enter_context(TemporaryDirectory())
        contexts.enter_context(patch.multiple(settings, data_dir=folder, demo_only=False,
                                              llm_mode="rules"))
        clock = contexts.enter_context(patch("app.db.store.date", wraps=date))
        clock.today.return_value = date(2026, 9, 24)
        self.client = contexts.enter_context(TestClient(app))

    def get(self, path):
        response = self.client.get("/api/" + path)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def task(self, did):
        return next(t for t in self.get("workbench")["tasks"] if t["id"] == did)

    def upload(self, text, filename="材料.txt", *, case_id=None, status=200):
        response = self.client.post("/api/documents", files={"file": (filename, text)},
                                    data={} if case_id is None else {"case_id": case_id})
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def post_task(self, task, action, data, status=200):
        payload = {"version": task["version"], **data}
        response = self.client.post(f"/api/tasks/{task['id']}/{action}", json=payload)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def submit(self, task, selection, status=200, **changes):
        data = dict(owner="经办甲", reviewer="律师乙", verified=True)
        return self.post_task(task, "submit", {**data, **selection, **changes}, status)

    def decide(self, task, action, note="", actor="律师乙", status=200):
        data = dict(action=action, actor=actor, note=note)
        return self.post_task(task, "decision", data, status)

    def test_demo_receipts_to_private_calendar_and_completion(self):
        self.client.headers["X-Workspace"] = "demo"
        board = self.get("workbench")
        self.assertEqual(board["today"], "2026-09-24")
        task, = [t for t in board["tasks"] if len(t["choices"]) == 2]
        did = task["id"]
        calendar = f"/api/tasks/{did}/calendar"
        self.assertEqual(task["stage"], "check")
        before = self.get("deadlines")
        self.assertNotIn(did, [d["id"] for d in before])
        early, ours = task["choices"]
        self.assertEqual(early["due"], "2026-09-30")
        self.assertEqual((ours["recipient"], ours["nominal"], ours["shift"], ours["due"]),
                         ("周予安", "2026-10-01", 7, "2026-10-08"))
        source = self.get(f"documents/{ours['source']}")
        self.assertIn(ours["excerpt"], source["fields"]["raw_text"])
        sel = {k: ours[k] for k in ("source", "anchor", "recipient")}
        self.submit(task, sel, 422, recipient=early["recipient"])
        self.submit(task, sel, 422, anchor=early["anchor"])
        self.submit(task, sel, 422, due=early["due"])
        self.assertEqual(self.post_task(task, "preview", sel)["due"], ours["due"])
        self.decide(task, "approve", status=409)
        self.submit(task, sel)
        self.submit(task, sel, 409)
        review = self.task(did)
        self.assertEqual(review["stage"], "review")
        self.assertEqual(self.get("deadlines"), before)
        self.assertEqual(self.client.get(calendar).status_code, 409)
        self.decide(review, "approve", actor="经办甲", status=422)
        self.decide(review, "approve")
        self.decide(review, "approve", status=409)
        active = self.task(did)
        self.assertEqual(active["stage"], "active")
        saved, = [d for d in self.get("deadlines") if d["id"] == did]
        self.assertEqual((saved["status"], saved["due_date"]), ("pending", ours["due"]))
        event = self.client.get(calendar)
        self.assertEqual(event.status_code, 200)
        self.assertIn("DTSTART;VALUE=DATE:20261008\r\n", event.text)
        self.assertIn("DTEND;VALUE=DATE:20261009\r\n", event.text)
        for private in (ours["recipient"], source["fields"]["case_number"], "律师乙", "经办甲"):
            self.assertNotIn(private, event.text)
        self.decide(active, "complete", status=422)
        self.decide(active, "complete", "已递交，回执已归档")
        done, = [d for d in self.get("deadlines") if d["id"] == did]
        self.assertEqual(done["status"], "done")
        self.assertEqual(self.client.get(calendar).status_code, 409)
        self.decide(done, "reopen", "收到更正通知")
        self.assertEqual(self.get("deadlines"), before)
        self.assertEqual(self.task(did)["stage"], "check")

    def test_no_receipt_manual_entry_return_and_stale_version(self):
        upload = self.upload(JUDGMENT)
        self.assertEqual(upload["deadlines"], [])
        did = upload["document"]["id"]
        task = self.task(did)
        self.assertEqual(task["choices"], [])  # 判决落款不等于签收
        for change in (dict(note=" "), dict(recipient=""), dict(owner="律师乙 "),
                       dict(verified=False), dict(anchor="2026-09-25")):
            with self.subTest(change=change):
                self.submit(task, MANUAL, 422, **change)
        unknown = {**MANUAL, "anchor": "1999-05-01"}
        self.assertFalse(self.post_task(task, "preview", unknown)["verified_calendar"])
        self.submit(task, unknown, 422)
        self.submit(task, MANUAL)
        review = self.task(did)
        self.assertIsNone(review["record"]["source"])
        self.assertEqual(review["record"]["note"], MANUAL["note"])
        self.decide(review, "return", status=422)
        self.decide(review, "return", "请复核纸质回证")
        self.submit(task, MANUAL, 409)  # 状态又回到了 check，但版本已变化
        self.submit(self.task(did), MANUAL, anchor="2026-09-15")
        self.decide(review, "approve", status=409)
        self.assertEqual(self.get("deadlines"), [])
        self.decide(self.task(did), "approve")
        self.assertEqual(self.get("deadlines")[0]["due_date"], "2026-09-30")
        history = self.get(f"documents/{did}")["history"]
        self.assertTrue(any("请复核纸质回证" in entry["note"] for entry in history))

    def test_receipt_before_judgment_and_wrong_case_or_kind(self):
        first = self.upload(RECEIPT)["document"]
        wrong = self.upload(RECEIPT.replace("1234号", "1235号"))["document"]
        other = self.upload(RECEIPT.replace("判决书", "裁定书"))["document"]
        main = self.upload(JUDGMENT)["document"]
        self.assertEqual(main["case_id"], first["case_id"])
        task = self.task(main["id"])
        self.assertEqual([c["source"] for c in task["choices"]], [first["id"]])
        for doc in (wrong, other, main):
            self.submit(task, MANUAL, 422, source=doc["id"])
        self.upload(RECEIPT, case_id=wrong["case_id"], status=422)
        self.upload(RECEIPT.replace(NUMBER, ""), status=422)
        self.assertEqual(len(self.get("workbench")["documents"]), 4)

    def test_calendar_must_still_be_verifiable_at_approval(self):
        did = self.upload(JUDGMENT)["document"]["id"]
        self.submit(self.task(did), MANUAL)
        review = self.task(did)
        with patch.dict(SCHEDULES, clear=True):
            self.decide(review, "approve", status=422)
        self.assertEqual(self.task(did), review)
        self.assertEqual(self.get("deadlines"), [])

    def test_terminal_judgment_stays_in_archive(self):
        for clause in ("本判决为终审判决。", "本判决系终审判决。", "本案适用小额诉讼程序。",
                       "可在判决书送达之日起30日内向本院提起上诉。", "可在三十日内上诉。"):
            doc = self.upload(JUDGMENT + "\n" + clause)["document"]
            self.assertEqual(doc["stage"], "filed")
        self.assertEqual(self.get("workbench")["tasks"], [])
        self.assertEqual(self.get("deadlines"), [])

    def test_new_receipt_invalidates_review_but_keeps_active_reminder(self):
        did = self.upload(JUDGMENT)["document"]["id"]
        self.submit(self.task(did), MANUAL)
        review = self.task(did)
        self.upload(RECEIPT)
        self.decide(review, "approve", status=409)
        task = self.task(did)
        self.assertEqual(task["stage"], "check")
        self.assertTrue(self.upload(RECEIPT + "\n", "重复.txt")["duplicate"])
        self.assertEqual(self.task(did), task)
        self.submit(task, MANUAL, source=task["choices"][0]["source"])
        self.decide(self.task(did), "approve")
        self.upload(RECEIPT.replace("甲方", "乙方").replace("16日", "15日"))
        active = self.task(did)
        self.assertTrue(active["record"]["recheck"])
        self.assertEqual(self.get("deadlines")[0]["due_date"], "2026-10-08")
        self.assertEqual(self.client.get(f"/api/tasks/{did}/calendar").status_code, 409)
        self.decide(active, "complete", "已办", status=422)
        self.decide(active, "return", "请复核新增回证")
        self.assertEqual(self.get("deadlines"), [])
        self.assertEqual(len(self.task(did)["choices"]), 2)

    def test_legacy_snapshot_does_not_promote_inferred_deadline(self):
        # 用最小旧表模拟升级，刻意保留错误的旧字段和旧提醒。
        with closing(sqlite3.connect(settings.db_path)) as db, db:
            db.executescript("""
                CREATE TABLE documents (id INTEGER PRIMARY KEY, filename TEXT, doc_type TEXT,
                                        case_id INTEGER, fields TEXT, stored_path TEXT, created_at TEXT);
                CREATE TABLE deadlines (document_id INTEGER, due_date TEXT);
                INSERT INTO deadlines VALUES(1, '2026-09-25');
            """)
            snapshot = dict(raw_text=JUDGMENT, dates=[dict(label="送达日期", date="2026-09-10")])
            db.execute("INSERT INTO documents VALUES(1,'旧件.txt','判决书',NULL,?,NULL,NULL)",
                       (json.dumps(snapshot),))
        self.assertEqual(self.get("deadlines"), [])
        self.assertEqual(self.task(1)["stage"], "check")
        self.assertEqual(self.task(1)["choices"], [])
        self.assertEqual(len(self.get("documents/1")["history"]), 1)
        with closing(sqlite3.connect(settings.db_path)) as db:
            self.assertEqual(db.execute("SELECT due_date FROM deadlines").fetchone()[0], "2026-09-25")

    def test_bad_uploads_leave_no_partial_records(self):
        for name, data in (("空.txt", " \n"), ("图片.png", b"PNG"), ("乱码.txt", b"\0x"),
                           ("无正文.pdf", b"%PDF-1.4\n%%EOF")):
            with self.subTest(name=name):
                self.upload(data, name, status=422)
        with patch("app.api.routes.MAX_SIZE", 10):
            self.upload(b"a" * 11, status=413)
        self.upload(JUDGMENT, case_id=99, status=422)
        self.upload(JUDGMENT, case_id=0, status=422)
        board = self.get("workbench")
        for key in ("cases", "documents", "tasks"):
            self.assertEqual(board[key], [])

    def test_demo_isolation_and_public_demo_mode(self):
        self.upload(JUDGMENT)
        local = self.get("workbench")
        self.assertEqual(self.client.post("/api/demo/reset").status_code, 403)
        with patch.object(settings, "demo_only", True):
            self.assertEqual(self.client.get("/api/workbench").status_code, 403)
            self.assertEqual(self.client.get("/api/documents/1").status_code, 403)
            self.client.headers["X-Workspace"] = "demo"
            self.upload(JUDGMENT, status=403)
            task = next(t for t in self.get("workbench")["tasks"] if t["stage"] == "check")
            self.decide(task, "exclude", "无需跟进")
            self.assertEqual(self.task(task["id"])["stage"], "excluded")
            self.assertEqual(self.client.post("/api/demo/reset").status_code, 200)
            self.assertEqual(self.task(task["id"])["stage"], "check")
        del self.client.headers["X-Workspace"]
        self.assertEqual(self.get("workbench"), local)


if __name__ == "__main__":
    unittest.main()
