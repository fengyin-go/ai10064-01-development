"""关键词提取领域服务：TF-IDF 提取 + 权重排序 + 领域统计。"""
from __future__ import annotations

from collections import Counter
from math import log
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class KeywordExtService(BaseModuleService):
    MODULE = "keyword_ext"
    ENTITY = "关键词提取"
    OPERATION_TERM = "提取关键词"
    ACTION_HOLD = None
    LIST_FIELDS = ["关键词组", "权重排序", "所属文档", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["关键词组", "权重排序", "所属文档"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提取关键词": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def compute_tfidf_keywords(self, document_text: str, top_k: int = 10) -> list[dict[str, Any]]:
        """对文档文本进行 TF-IDF 关键词提取，返回带权重的结果。"""
        if not document_text or len(document_text) < 10:
            return []
        sentences = [s.strip() for s in document_text.replace("。", "\n").replace(".", "\n").split("\n") if s.strip()]
        if not sentences:
            return []
        df = Counter()
        for sent in sentences:
            tokens = [sent[i:i + 2] for i in range(len(sent) - 1) if "\u4e00" <= sent[i] <= "\u9fff"]
            df.update(set(tokens))
        N = len(sentences)
        term_scores: dict[str, float] = {}
        for term, doc_freq in df.items():
            if doc_freq < 2:
                continue
            tf = doc_freq / N
            idf = log((N + 1) / (1 + doc_freq))
            term_scores[term] = tf * idf
        sorted_terms = sorted(term_scores.items(), key=lambda x: x[1], reverse=True)
        return [
            {"word": t, "score": round(s, 6), "rank": i + 1}
            for i, (t, s) in enumerate(sorted_terms[:top_k])
        ]

    def get_keywords_by_document(self, doc_ref: str) -> list[dict[str, Any]]:
        """查询某文档的所有关键词提取记录。"""
        rows = store.rows(self.MODULE)
        return [row for row in rows if row.get("所属文档") == doc_ref]

    def keyword_coverage_stats(self) -> dict[str, Any]:
        """关键词覆盖统计：每个文档关联的关键词组数量。"""
        rows = store.rows(self.MODULE)
        doc_map: dict[str, int] = {}
        for row in rows:
            doc = row.get("所属文档", "")
            doc_map[doc] = doc_map.get(doc, 0) + 1
        return {
            "total_docs": len(doc_map),
            "avg_keywords_per_doc": round(sum(doc_map.values()) / max(len(doc_map), 1), 2),
            "doc_distribution": doc_map,
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        base["total_keyword_terms"] = len({row.get("关键词组", "") for row in rows})
        base["doc_coverage"] = self.keyword_coverage_stats()
        return base