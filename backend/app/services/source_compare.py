"""原文对照领域服务：原文段落与摘要对齐匹配、遗漏检测、对齐评分。"""
from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SourceCompareService(BaseModuleService):
    MODULE = "source_compare"
    ENTITY = "原文对照"
    OPERATION_TERM = "标记遗漏"
    ACTION_HOLD = None
    LIST_FIELDS = ["原文段落", "摘要对应", "遗漏标记", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["原文段落", "摘要对应", "遗漏标记"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"标记遗漏": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def align_segments(self, source_text: str, summary_text: str, max_gap: int = 5) -> list[dict[str, Any]]:
        """基于窗口滑动匹配实现原文段落与摘要段落的对齐。"""
        if not source_text or not summary_text:
            return []
        src_chars = [source_text[i:i + 2] for i in range(len(source_text) - 1)]
        results = []
        step = max(len(summary_text) // max_gap, 1)
        for pos in range(0, len(summary_text), step):
            window = summary_text[pos:pos + max_gap * 2]
            if not window:
                continue
            best_idx = -1
            best_score = 0
            for si in range(0, len(source_text) - len(window), max(1, len(window) // 4)):
                chunk = source_text[si:si + len(window)]
                score = sum(1 for a, b in zip(window, chunk) if a == b) / max(len(window), 1)
                if score > best_score:
                    best_score = score
                    best_idx = si
            results.append({
                "summary_pos": pos,
                "source_pos": best_idx,
                "match_score": round(best_score, 4),
                "matched": best_score > 0.3,
                "summary_span": window[:30],
                "source_span": source_text[best_idx:best_idx + 30] if best_idx >= 0 else "",
            })
        return results

    def detect_missing_content(self, source_text: str, summary_text: str) -> list[str]:
        """检测摘要中遗漏的原文关键内容（通过未匹配段落检测）。"""
        if not source_text or not summary_text:
            return ["原文或摘要为空"]
        src_sents = [s.strip() for s in re.split(r"[。！？\n]+", source_text) if len(s.strip()) > 5]
        if not src_sents:
            return []
        missing = []
        for sent in src_sents:
            if len(sent) < 8:
                continue
            ngrams = {sent[i:i + 2] for i in range(len(sent) - 1)}
            overlap = sum(1 for ng in ngrams if ng in summary_text)
            if overlap < len(ngrams) * 0.1:
                missing.append(sent[:40])
        return missing[:5]

    def compute_alignment_coverage(self, source_text: str, summary_text: str) -> float:
        """计算对齐覆盖率。"""
        if not source_text or not summary_text:
            return 0.0
        src_chars = set(source_text)
        sum_chars = set(summary_text)
        if not src_chars:
            return 0.0
        return round(len(src_chars & sum_chars) / len(src_chars), 4)

    def get_missing_summary(self) -> dict[str, Any]:
        """获取遗漏标记的统计汇总。"""
        rows = store.rows(self.MODULE)
        marked = [r for r in rows if r.get("遗漏标记", "") == "是"]
        return {"total_marked_missing": len(marked), "total_records": len(rows), "miss_rate": round(len(marked) / max(len(rows), 1), 4)}

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["missing_stats"] = self.get_missing_summary()
        return base