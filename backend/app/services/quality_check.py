"""质量核验领域服务：覆盖率计算、准确性评估、综合评分与核验报告生成。"""
from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class QualityCheckService(BaseModuleService):
    MODULE = "quality_check"
    ENTITY = "质量核验"
    OPERATION_TERM = "提交核验"
    ACTION_HOLD = None
    LIST_FIELDS = ["摘要编号", "核验结果", "核验人员", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["摘要编号", "核验结果", "核验人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交核验": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def evaluate_coverage(self, original: str, summary: str) -> float:
        """计算摘要对原文关键信息的覆盖率（基于字符级 n-gram 重合度）。"""
        if not original or not summary:
            return 0.0
        orig_ngrams = {original[i:i + 2] for i in range(len(original) - 1) if not original[i:i + 2].isspace()}
        sum_ngrams = {summary[i:i + 2] for i in range(len(summary) - 1) if not summary[i:i + 2].isspace()}
        if not orig_ngrams:
            return 0.0
        return round(len(sum_ngrams & orig_ngrams) / len(orig_ngrams), 4)

    def evaluate_accuracy(self, original: str, summary: str) -> float:
        """评估摘要准确性：检查是否有虚构内容（n-gram 是否在原文中出现过）。"""
        if not original or not summary:
            return 0.0
        orig_ngrams = {original[i:i + 2] for i in range(len(original) - 1)}
        sum_ngrams = {summary[i:i + 2] for i in range(len(summary) - 1)}
        if not sum_ngrams:
            return 1.0
        return round(len(sum_ngrams & orig_ngrams) / len(sum_ngrams), 4)

    def evaluate_conciseness(self, original: str, summary: str) -> float:
        """评估简洁度：摘要长度是否在合理压缩比范围内。"""
        if not original:
            return 0.0
        ratio = len(summary) / len(original)
        if ratio <= 0.1:
            return 0.9
        if ratio <= 0.3:
            return 0.7
        if ratio <= 0.5:
            return 0.5
        return max(0.1, 1.0 - ratio)

    def compute_quality_report(self, original: str, summary: str) -> dict[str, Any]:
        """生成综合质量核验报告。"""
        coverage = self.evaluate_coverage(original, summary)
        accuracy = self.evaluate_accuracy(original, summary)
        conciseness = self.evaluate_conciseness(original, summary)
        overall = round(coverage * 0.35 + accuracy * 0.35 + conciseness * 0.3, 4)
        if overall >= 0.8:
            grade = "优秀"
        elif overall >= 0.6:
            grade = "良好"
        elif overall >= 0.4:
            grade = "一般"
        else:
            grade = "较差"
        issues = []
        if coverage < 0.3:
            issues.append("覆盖率不足")
        if accuracy < 0.5:
            issues.append("准确性偏低")
        if conciseness < 0.3:
            issues.append("简洁度不足")
        return {"coverage": coverage, "accuracy": accuracy, "conciseness": conciseness, "overall": overall, "grade": grade, "issues": issues}

    def get_quality_trend(self) -> list[dict[str, Any]]:
        """获取质量核验趋势。"""
        rows = store.rows(self.MODULE)
        confirmed = [r for r in rows if r.get("status") == "已确认"]
        pending = [r for r in rows if r.get("status") == "待确认"]
        return [
            {"status": "已确认", "count": len(confirmed)},
            {"status": "待确认", "count": len(pending)},
            {"total_checked": len(confirmed) + len(pending)},
        ]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["quality_trend"] = self.get_quality_trend()
        return base