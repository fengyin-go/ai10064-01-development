"""生效率统计领域服务：摘要生产效率指标计算、趋势分析和效率报告生成。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class EfficiencyService(BaseModuleService):
    MODULE = "efficiency"
    ENTITY = "生效率统计"
    OPERATION_TERM = "生成报告"
    ACTION_HOLD = None
    LIST_FIELDS = ["统计周期", "总文档数", "通过率", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["统计周期", "总文档数", "通过率"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成报告": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def compute_efficiency(self, period: str) -> dict[str, Any]:
        """计算指定周期的摘要生产效率。"""
        docs = store.rows("document")
        summaries = store.rows("summary_gen")
        total_docs = len([d for d in docs if d.get("提交日期", "").startswith(period[:7])])
        generated = len([s for s in summaries if s.get("status") == "已确认"])
        pass_rate = round(generated / max(total_docs, 1), 4)
        return {
            "period": period,
            "total_docs": total_docs,
            "summaries_generated": generated,
            "pass_rate": pass_rate,
            "efficiency_score": round(pass_rate * 100, 1),
        }

    def get_efficiency_trend(self) -> list[dict[str, Any]]:
        """获取生效率趋势数据。"""
        rows = store.rows(self.MODULE)
        trend = []
        for row in rows:
            period = row.get("统计周期", "")
            docs_count = int(row.get("总文档数", "0")) if row.get("总文档数", "0").isdigit() else 0
            rate = row.get("通过率", "0")
            try:
                rate_val = float(rate.rstrip("%")) / 100 if "%" in str(rate) else float(rate)
            except (ValueError, TypeError):
                rate_val = 0.0
            trend.append({"period": period, "docs": docs_count, "rate": rate_val})
        return sorted(trend, key=lambda x: x["period"])

    def benchmark_analysis(self) -> dict[str, Any]:
        """基准分析：比较各周期的生产效率。"""
        trend = self.get_efficiency_trend()
        if not trend:
            return {"avg_rate": 0.0, "best_period": "无", "worst_period": "无"}
        rates = [t["rate"] for t in trend]
        best = max(trend, key=lambda t: t["rate"])
        worst = min(trend, key=lambda t: t["rate"])
        return {
            "avg_rate": round(sum(rates) / len(rates), 4),
            "best_period": best["period"],
            "best_rate": best["rate"],
            "worst_period": worst["period"],
            "worst_rate": worst["rate"],
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["benchmark"] = self.benchmark_analysis()
        return base