"""检索层：首版关键词检索；向量检索（embedding + 相似度）后续接入。

反虚构的关键约束落在这里：法条/案例只从检索结果里引用，不生成。
"""
from __future__ import annotations


def keyword_search(texts: list[dict], query: str, limit: int = 10) -> list[dict]:
    """texts: [{"id": ..., "text": ...}]，按关键词命中次数降序返回。"""
    q = query.strip()
    if not q:
        return []
    scored: list[tuple[int, dict]] = []
    for item in texts:
        n = (item.get("text") or "").count(q)
        if n > 0:
            scored.append((n, item))
    scored.sort(key=lambda x: -x[0])
    return [item for _, item in scored[:limit]]
