"""审核记录领域服务：审核日志管理、审核统计、审核状态追踪。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class AuditRecService(BaseModuleService):
    MODULE = "audit_rec"
    ENTITY = "审核记录"
    OPERATION_TERM = "登记审核"
    ACTION_HOLD = None
    LIST_FIELDS = ["审核编号", "审核人员", "审核日期", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["审核编号", "审核人员", "审核日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记审核": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_audit_trail(self, entry_ref: str) -> list[dict[str, Any]]:
        """获取某条记录的审核跟踪链。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("登记编号") == entry_ref]

    def get_auditor_workload(self) -> dict[str, int]:
        """统计各审核人员的工作量。"""
        rows = store.rows(self.MODULE)
        workload: dict[str, int] = {}
        for r in rows:
            auditor = r.get("审核人员", "")
            workload[auditor] = workload.get(auditor, 0) + 1
        return workload

    def get_pending_audits(self) -> list[dict[str, Any]]:
        """获取所有待审核的记录。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "待确认"]

    def get_audit_stats_by_date(self) -> dict[str, int]:
        """按日期统计审核数量。"""
        rows = store.rows(self.MODULE)
        date_stats: dict[str, int] = {}
        for r in rows:
            date = r.get("审核日期", "")
            date_stats[date] = date_stats.get(date, 0) + 1
        return dict(sorted(date_stats.items()))

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["pending_audits"] = len(self.get_pending_audits())
        base["auditor_workload"] = self.get_auditor_workload()
        return base