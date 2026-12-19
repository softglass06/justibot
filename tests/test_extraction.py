"""离线文书、日期证据及保守归案回归。可直接运行或用 unittest discover。"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.case.matcher import match_case
from app.extract.extractor import extract_rules, merge
from app.extract.llm_extract import LLMDate, LLMOutput
from app.models.schemas import DocType


NUMBER = "（2026）沪0115民初10241号"
RECEIPT = """上海市浦东新区人民法院
送 达 回 证
(２０２６) 沪 ０１１５ 民 初 １０２４１ 号
送达文书：民事判决书
受送达人：周予安
签收日期：2026年9月16日。"""


class TestExtraction(unittest.TestCase):
    def test_title_precedes_body(self):
        sample = (ROOT / "samples/民事判决书示例.txt").read_text(encoding="utf-8")
        f = extract_rules(sample)
        self.assertEqual(f.doc_type, DocType.judgment)
        self.assertEqual([p.name for p in f.parties], ["张三", "李四"])
        self.assertEqual((f.court, f.cause), ("北京市朝阳区人民法院", "民间借贷纠纷"))
        self.assertNotIn("送达日期", [e.label for e in f.dates])
        self.assertEqual(extract_rules("劳动合同\n甲方：甲\n乙方：乙").doc_type, DocType.contract)
        self.assertEqual(extract_rules("民事上诉状\n不服原判决书，原判决书错误").doc_type, DocType.appeal)

    def test_receipt(self):
        f = extract_rules(RECEIPT)
        self.assertEqual((f.doc_type, f.case_number), (DocType.receipt, NUMBER))
        self.assertEqual(f.extra["recipient"], "周予安")
        self.assertEqual(f.extra["served_type"], "判决书")
        self.assertEqual(f.dates[0].label, "送达日期")
        self.assertEqual(f.dates[0].raw, "签收日期：2026年9月16日")
        f = extract_rules("送达回证\n受送达人于2026年9月16日签收")
        self.assertEqual(f.extra["recipient"], "")
        self.assertEqual(f.dates[0].label, "送达日期")
        for title, expected in (("裁定书", "裁定书"), ("起诉状副本", "起诉状"),
                                ("材料", ""), ("判决书、裁定书", ""), ("判决书、开庭传票", "")):
            doc = RECEIPT.replace("民事判决书", title).replace("周予安", "甲、乙")
            self.assertEqual(extract_rules(doc).extra, {"recipient": "", "served_type": expected})

    def test_no_guessing(self):
        for clause in (
            "2026年1月5日出生", "立案日期：2026年1月5日", "落款 2026-01-05",
            "受送达人应于2026年1月5日前签收", "如果于2026年1月5日送达",
            "预计送达日期：2026-01-05", "将于2026-01-05送达", "签收日期：2026-01-05（无效）",
            "2026年1月5日\n可在送达之日起十五日内上诉", "送达日期：2026年2月30日",
            "送达日期：2026-01-123", "签收日期：2026-01-05前",
        ):
            with self.subTest(clause=clause):
                f = extract_rules("送达回证\n" + clause)
                self.assertNotIn("送达日期", [e.label for e in f.dates])
        f = extract_rules("民事判决书\n起诉状副本送达日期：2026年1月5日")
        self.assertEqual(f.dates[0].label, "日期")

    def test_context_and_provenance(self):
        doc = "开庭传票\n送达日期：2026/9/28\n开庭时间：\n二〇二六年九月二十八日 09:30\n2026年9月28日出生"
        f = extract_rules(doc)
        self.assertEqual(f.doc_type, DocType.hearing_notice)
        self.assertEqual([e.label for e in f.dates], ["送达日期", "开庭日期", "出生日期"])
        for event in f.dates:
            self.assertIn(event.raw, doc)
        self.assertIn("开庭时间", f.dates[1].raw)

    def test_explicit_deadlines(self):
        for text, label in (
            ("传票\n本院定于2026年9月30日上午9时开庭", "开庭日期"),
            ("举证通知书\n举证截止日期：2026年9月30日。", "举证截止"),
            ("举证通知书\n请于2026年9月30日前提交证据。", "举证截止"),
            ("举证通知书\n举证期限为2026年9月16日至2026年9月30日止。", "举证截止"),
        ):
            with self.subTest(text=text):
                f = extract_rules(text)
                self.assertEqual([e.date.day for e in f.dates if e.label == label], [30])

    def test_no_model_anchors(self):
        f = extract_rules(RECEIPT + "\n落款 2026-09-22")
        model = LLMOutput(doc_type="裁定书", dates=[
            LLMDate(date="2026-09-16", label="出生日期"),
            LLMDate(date="2026-09-19", label="送达日期"),
            LLMDate(date="2026-09-22", label="开庭日期"),
        ])
        self.assertEqual(merge(f, model), f)

    def test_only_unambiguous_cases(self):
        body = "民事判决书\n案由：劳动合同纠纷\n原告：周予安\n被告：上海澄禾设计有限公司。"
        case = extract_rules(body + "\n" + NUMBER).model_dump()
        self.assertIs(match_case(extract_rules(RECEIPT), [case]), case)
        self.assertIs(match_case(extract_rules(body), [case]), case)
        self.assertIsNone(match_case(extract_rules(body), [case, case.copy()]))
        self.assertIsNone(match_case(extract_rules(body.replace("原告", "被告")), [case]))
        conflict = NUMBER.replace("10241", "10999")
        for text in (body + "\n" + conflict, body + "\n" + NUMBER + "\n" + conflict,
                     body.replace("周予安", "小甲"), "案由：劳动合同纠纷", "原告：周予安"):
            self.assertIsNone(match_case(extract_rules(text), [case]))


if __name__ == "__main__":
    unittest.main()
