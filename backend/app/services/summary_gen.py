"""摘要生成领域服务：抽取式/生成式/混合摘要生成 + 生成历史追踪。"""
from __future__ import annotations

import re
from collections import Counter
from math import log
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SummaryGenService(BaseModuleService):
    MODULE = "summary_gen"
    ENTITY = "摘要生成"
    OPERATION_TERM = "生成摘要"
    ACTION_HOLD = None
    LIST_FIELDS = ["原文编号", "摘要文本", "生成方式", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["原文编号", "摘要文本", "生成方式"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成摘要": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def generate_extractive(self, text: str, max_len: int = 200) -> str:
        """抽取式摘要：选取 TF-IDF 最高的句子组合。"""
        if not text or len(text) < 20:
            return text
        sentences = [s.strip() for s in re.split(r"[。！？\n]+", text) if len(s.strip()) > 3]
        if not sentences:
            return text[:max_len]
        df = Counter()
        for sent in sentences:
            tokens = [sent[i:i + 2] for i in range(len(sent) - 1)]
            df.update(set(tokens))
        N = len(sentences)
        scored = []
        for idx, sent in enumerate(sentences):
            tokens = [sent[i:i + 2] for i in range(len(sent) - 1)]
            score = sum(log((N + 1) / (1 + df.get(t, 1))) for t in tokens)
            scored.append((idx, score, sent))
        scored.sort(key=lambda x: x[1], reverse=True)
        result = []
        total = 0
        for idx, score, sent in scored:
            if total + len(sent) > max_len:
                continue
            result.append((idx, sent))
            total += len(sent)
        result.sort(key=lambda x: x[0])
        return "。".join(s for _, s in result) + "。"

    def generate_abstractive(self, text: str, max_len: int = 200) -> str:
        """模拟生成式摘要：提取关键词后按模板生成。"""
        if not text or len(text) < 20:
            return text[:max_len]
        sentences = [s.strip() for s in re.split(r"[。！？\n.]+", text) if len(s.strip()) > 3]
        if not sentences:
            return text[:max_len]
        word_freq = Counter()
        for sent in sentences:
            tokens = [sent[i:i + 2] for i in range(len(sent) - 1)]
            word_freq.update(tokens)
        top_words = [w for w, _ in word_freq.most_common(5)]
        key1 = "、".join(top_words[:3])
        key2 = "、".join(top_words[3:]) if len(top_words) > 3 else top_words[0]
        return f"本文介绍了{key1}等相关内容，并探讨了{key2}等方面的要点。"

    def generate_hybrid(self, text: str, max_len: int = 200) -> str:
        """混合摘要：抽取式骨架 + 生成式补充。"""
        ext = self.generate_extractive(text, max_len // 2)
        abs_part = self.generate_abstractive(text, max_len - len(ext))
        return ext + " " + abs_part

    def get_summary_history(self, doc_ref: str) -> list[dict[str, Any]]:
        """获取某文档的所有摘要生成历史。"""
        rows = store.rows(self.MODULE)
        return [row for row in rows if row.get("原文编号") == doc_ref]

    def compute_compression_ratio(self, doc_ref: str, summary_text: str) -> float:
        """计算摘要压缩比（相对于关联文档）。"""
        rows = store.rows("document")
        doc = next((r for r in rows if r.get("登记编号") == doc_ref), None)
        if not doc or not doc.get("文档标题"):
            return 0.0
        return round(len(summary_text) / max(len(doc.get("文档标题", "")) * 80, 1), 4)

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        methods = Counter(row.get("生成方式", "") for row in rows)
        base["methods_distribution"] = dict(methods)
        base["unique_docs"] = len({row.get("原文编号") for row in rows})
        return base