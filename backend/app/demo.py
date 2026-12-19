"""虚构演示卷宗，冻结工作日，复用真实导入、试算、复核路径。"""
from datetime import date

from .extract.extractor import extract_rules
from .pipeline import import_fields
from .workflow import Decision, Submit, decide, submit, candidates

DEMO_DATE = date(2026, 9, 24)
JUDGMENT = """本院认为，应依约履行。
判决如下：被告支付原告相应款项。
如不服本判决，可在判决书送达之日起十五日内向本院递交上诉状。
审判员 赵某
二〇二六年九月十日"""


def seed(store, reset=False):
    # 所有演示文书、操作与本地工作区物理分库。
    if not reset and store.conn.execute("SELECT 1 FROM intake").fetchone():
        return
    with store.write():
        if reset:
            for table in ("intake", "history", "documents", "cases"):
                store.conn.execute(f"DELETE FROM {table}")
        elif store.conn.execute("SELECT 1 FROM intake").fetchone():
            return

        def add(n, title, text, name=None):
            court, number, cause, a, b = [
                ("浦东新区", "0115", "劳动合同纠纷", "周予安", "上海澄禾设计有限公司"),
                ("徐汇区", "0104", "房屋租赁合同纠纷", "林知夏", "方彦"),
                ("杨浦区", "0110", "买卖合同纠纷", "上海青川贸易有限公司", "吴景"),
                ("静安区", "0106", "民间借贷纠纷", "陈思远", "许宁"),
                ("长宁区", "0105", "服务合同纠纷", "宋屿", "上海汀蓝科技有限公司"),
                ("黄浦区", "0101", "承揽合同纠纷", "陆鸣", "方立"),
                ("虹口区", "0109", "物业服务合同纠纷", "陈晓", "上海秋林物业有限公司")
            ][n]
            head = f"上海市{court}人民法院\n{title}\n（2026）沪{number}民初{10241 + n * 113}号\n"
            if title != "送达回证":
                head += f"案由：{cause}\n原告：{a}\n被告：{b}\n"
            fields = extract_rules(head + text + "\n\n（虚构演示材料）")
            return import_fields(store, fields, name or f"{a}·{title}.txt")[0]

        def example(n, title, text, approve):
            did = add(n, title, text)
            doc = store.document(did)
            c = candidates(store, doc)[0]
            submit(store, did, Submit(version=0, source=did, anchor=c["anchor"],
                                      verified=True, owner="小林", reviewer="顾律师"))
            if approve:
                decide(store, did, Decision(version=1, action="approve", actor="顾律师"))

        example(6, "开庭传票", "开庭时间：2026年10月15日 14:00\n地点：第三法庭", True)
        example(5, "举证通知书", "举证截止日期：2026年9月25日", True)
        example(4, "开庭传票", "开庭时间：2026年9月29日 09:00\n地点：第二法庭", False)
        add(3, "举证通知书", "举证截止日期：2026年9月30日")
        add(2, "开庭传票", "开庭时间：2026年9月28日 09:30\n地点：第五法庭")
        add(1, "民事判决书", JUDGMENT)
        add(0, "民事判决书", JUDGMENT)
        for party, day in [("上海澄禾设计有限公司", 15), ("周予安", 16)]:
            add(0, "送达回证", f"送达文书：民事判决书\n受送达人：{party}\n签收日期：2026年9月{day}日",
                f"送达回证·{party}.txt")
