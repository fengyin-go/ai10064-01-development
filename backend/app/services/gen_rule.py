"""生成规则领域服务：摘要生成规则配置、规则版本管理、规则适用性判断。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class GenRuleService(BaseModuleService):
    MODULE = "gen_rule"
    ENTITY = "生成规则"
    OPERATION_TERM = "发布规则"
    ACTION_HOLD = None
    LIST_FIELDS = ["规则名称", "适用类型", "生效日期", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["规则名称", "适用类型", "生效日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布规则": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_active_rules(self) -> list[dict[str, Any]]:
        """获取当前生效的规则列表。"""
        rows = store.rows(self.MODULE)
        from datetime import date
        today = date.today().isoformat()
        return [r for r in rows if r.get("status") == "已确认" and r.get("生效日期", "") <= today]

    def find_rules_for_type(self, summary_type: str) -> list[dict[str, Any]]:
        """查找适用于指定摘要类型的规则。"""
        active = self.get_active_rules()
        return [r for r in active if summary_type in r.get("适用类型", "")]

    def get_rule_history(self, rule_name: str) -> list[dict[str, Any]]:
        """获取某规则的版本变更历史。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("规则名称") == rule_name]

    def rule_coverage_report(self) -> dict[str, Any]:
        """规则覆盖报告：统计各摘要类型的适用规则数量。"""
        rows = self.get_active_rules()
        type_coverage: dict[str, set] = {}
        for r in rows:
            rule_types = r.get("适用类型", "")
            for t in rule_types.split(","):
                t = t.strip()
                if t:
                    type_coverage.setdefault(t, set()).add(r.get("规则名称", ""))
        return {t: len(rules) for t, rules in type_coverage.items()}

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_rules_count"] = len(self.get_active_rules())
        base["rule_coverage"] = self.rule_coverage_report()
        return base