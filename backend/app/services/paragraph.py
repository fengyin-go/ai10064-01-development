"""段落拆分领域服务：多语种文本分段、段落分析、分段统计。"""
from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ParagraphService(BaseModuleService):
    MODULE = "paragraph"
    ENTITY = "段落拆分"
    OPERATION_TERM = "拆分段落"
    ACTION_HOLD = None
    LIST_FIELDS = ["原文编号", "段落序号", "段落文本", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["原文编号", "段落序号", "段落文本"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"拆分段落": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    _LANG_PATTERNS: dict[str, re.Pattern] = {
        "zh": re.compile(r"[。！？\n]+"),
        "en": re.compile(r"[.!?]\s+|\n+"),
        "ja": re.compile(r"[。！？\n]+"),
        "ko": re.compile(r"[.!?]\s+|\n+"),
    }

    def split_by_language(self, text: str, lang: str = "zh", max_per_segment: int = 5) -> list[str]:
        """按语言规则将文本拆分为段落。"""
        if not text:
            return []
        pattern = self._LANG_PATTERNS.get(lang, self._LANG_PATTERNS["zh"])
        sentences = [s.strip() for s in pattern.split(text) if s.strip()]
        if not sentences:
            return [text]
        segments = []
        for i in range(0, len(sentences), max_per_segment):
            chunk = sentences[i:i + max_per_segment]
            sep = "。" if lang in ("zh", "ja") else ". "
            segments.append(sep.join(chunk) + ("。" if lang in ("zh", "ja") else "."))
        return segments

    def analyze_paragraph_stats(self, doc_ref: str) -> dict[str, Any]:
        """分析某文档的段落统计信息。"""
        rows = store.rows(self.MODULE)
        doc_rows = [r for r in rows if r.get("原文编号") == doc_ref]
        if not doc_rows:
            return {"count": 0}
        lengths = [len(r.get("段落文本", "")) for r in doc_rows]
        return {
            "total_paragraphs": len(doc_rows),
            "max_length": max(lengths),
            "min_length": min(lengths),
            "avg_length": round(sum(lengths) / len(lengths), 1),
            "total_chars": sum(lengths),
        }

    def detect_language(self, text: str) -> str:
        """检测文本语种。"""
        if not text:
            return "zh"
        chars = text.replace(" ", "").replace("\n", "")
        cjk = sum(1 for c in chars if "\u4e00" <= c <= "\u9fff")
        hangul = sum(1 for c in chars if "\uac00" <= c <= "\ud7af")
        kana = sum(1 for c in chars if "\u3040" <= c <= "\u309f" or "\u30a0" <= c <= "\u30ff")
        latin = sum(1 for c in chars if c.isascii() and c.isalpha())
        total = max(len(chars), 1)
        if cjk / total > 0.3:
            return "zh"
        if hangul / total > 0.3:
            return "ko"
        if kana / total > 0.1:
            return "ja"
        return "en"

    def get_doc_lang_distribution(self) -> dict[str, int]:
        """获取各语种文档数量分布。"""
        rows = store.rows(self.MODULE)
        lang_map: dict[str, int] = {}
        for row in rows:
            text = row.get("段落文本", "")
            lang = self.detect_language(text)
            lang_map[lang] = lang_map.get(lang, 0) + 1
        return lang_map

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["lang_distribution"] = self.get_doc_lang_distribution()
        return base