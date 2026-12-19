"""LLM 抽取 / 合并 / 锚点 全链路测试（用假 Provider，无需真实 LLM）。

运行：.venv/Scripts/python.exe tests/test_llm_extract.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.llm.base import LLMProvider           # noqa: E402
from app.extract.llm_extract import llm_extract  # noqa: E402
from app.extract.extractor import extract_rules, merge  # noqa: E402
from app.pipeline import applicable_rule       # noqa: E402


class FakeProvider(LLMProvider):
    def __init__(self, response: str):
        self.response = response

    def complete(self, prompt, system=None, json_mode=False):
        return self.response


# 模拟 LLM 返回：带 ```json 包裹 + 含出生日期噪声
SAMPLE = '''```json
{
  "doc_type": "判决书",
  "court": "北京市朝阳区人民法院",
  "cause": "民间借贷纠纷",
  "parties": [{"role": "原告", "name": "张三"}, {"role": "被告", "name": "李四"}],
  "dates": [
    {"date": "1985-03-02", "label": "出生日期"},
    {"date": "2026-06-01", "label": "立案日期"},
    {"date": "2026-12-01", "label": "判决日期"}
  ],
  "summary": "张三诉李四民间借贷纠纷，判令李四偿还借款本金及利息。"
}
```'''


def main() -> None:
    # 1. LLM JSON 解析（含 fence 剥离 + 校验）
    out = llm_extract("任意文本", FakeProvider(SAMPLE))
    assert out.court == "北京市朝阳区人民法院"
    assert out.cause == "民间借贷纠纷"
    assert len(out.parties) == 2 and out.parties[0].name == "张三"
    assert out.dates[2].label == "判决日期"

    # 2. 合并：规则字段保留，LLM 补语义 + 打标签
    rules = extract_rules("（2026）京0105民初12345号 判决书 人民币100000元 二〇二六年十二月一日")
    merged = merge(rules, out)
    assert merged.case_number == "（2026）京0105民初12345号"  # 规则字段仍为准
    assert merged.court == "北京市朝阳区人民法院"
    assert merged.parties[0].name == "张三"
    assert merged.doc_type.value == "判决书"
    assert any("判决日期" in (d.label or "") for d in merged.dates)

    # 3. 只产生核验任务。即使模型把判决落款标成送达，也不能触发期限。
    assert applicable_rule(merged) == "appeal_judgment"
    out.dates[-1].label = "送达日期"
    assert not any(d.label == "送达日期" for d in merge(rules, out).dates)
    assert len(merged.dates) == 1

    print("LLM 抽取/合并/锚点 测试通过 OK")


if __name__ == "__main__":
    main()
