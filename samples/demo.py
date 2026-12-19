"""离线复验同案多份回证、无送达日期两种场景。全程使用内存数据库。"""
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.store import Store
from app.demo import DEMO_DATE, seed
from app.pipeline import process_document
from app.workflow import workbench


def main():
    with closing(Store(":memory:", DEMO_DATE)) as store:
        seed(store)
        sample = ROOT / "samples" / "民事判决书示例.txt"
        result = process_document(str(sample), sample.name, store)
        tasks = workbench(store)["tasks"]
        original = next(t for t in tasks if t["id"] == result["document"]["id"])
        assert original["stage"] == "check" and not original["choices"]
        print(sample.name, "只有落款，等待送达凭证，未登记上诉期限。")
        case = next(t for t in tasks if len(t["choices"]) == 2)
        print("同一案号，不同受送达人")
        for c in case["choices"]:
            print(c["recipient"], c["excerpt"], c["calculation"])
        assert [c["due"] for c in case["choices"]] == ["2026-09-30", "2026-10-08"]
        print("试算通过，尚未提交复核。")


if __name__ == "__main__":
    main()
