"""生效率对照领域服务：不同模型版本间的生产效率对比分析和差异量化。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class EffCompareService(BaseModuleService):
    MODULE = "eff_compare"
    ENTITY = "生效率对照"
    OPERATION_TERM = "记录对比"
    ACTION_HOLD = None
    LIST_FIELDS = ["模型版本", "生效率值", "对比基线", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["模型版本", "生效率值", "对比基线"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"记录对比": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def compare_versions(self, version_a: str, version_b: str) -> dict[str, Any]:
        """对比两个模型版本的效率值。"""
        rows = store.rows(self.MODULE)
        a_row = next((r for r in rows if r.get("模型版本") == version_a), None)
        b_row = next((r for r in rows if r.get("模型版本") == version_b), None)
        if not a_row or not b_row:
            return {"error": "版本数据不足"}
        try:
            a_val = float(str(a_row.get("生效率值", "0")).rstrip("%"))
            b_val = float(str(b_row.get("生效率值", "0")).rstrip("%"))
        except (ValueError, TypeError):
            return {"error": "数值格式错误"}
        return {
            "version_a": version_a, "version_a_score": a_val,
            "version_b": version_b, "version_b_score": b_val,
            "delta": round(b_val - a_val, 2),
            "improvement": "版本B更优" if b_val > a_val else "版本A更优" if a_val > b_val else "持平",
        }

    def get_best_version(self) -> dict[str, Any]:
        """找出效率最高的模型版本。"""
        rows = store.rows(self.MODULE)
        if not rows:
            return {"best_version": "无数据"}
        scored = []
        for r in rows:
            try:
                val = float(str(r.get("生效率值", "0")).rstrip("%"))
                scored.append((r.get("模型版本", ""), val, r.get("对比基线", "")))
            except (ValueError, TypeError):
                continue
        if not scored:
            return {"best_version": "无法解析"}
        best = max(scored, key=lambda x: x[1])
        return {"best_version": best[0], "best_score": best[1], "baseline": best[2]}

    def version_rankings(self) -> list[dict[str, Any]]:
        """所有模型版本的效率排名。"""
        rows = store.rows(self.MODULE)
        ranked = []
        for r in rows:
            try:
                val = float(str(r.get("生效率值", "0")).rstrip("%"))
                ranked.append({"version": r.get("模型版本", ""), "score": val, "baseline": r.get("对比基线", "")})
            except (ValueError, TypeError):
                pass
        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["best_version"] = self.get_best_version()
        base["rankings"] = self.version_rankings()
        return base