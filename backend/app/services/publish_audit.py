"""发布审核领域服务：发布审批流、审核意见管理、发布状态追踪。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PublishAuditService(BaseModuleService):
    MODULE = "publish_audit"
    ENTITY = "发布审核"
    OPERATION_TERM = "提交审核"
    ACTION_HOLD = None
    LIST_FIELDS = ["待发布项", "审核意见", "审核人员", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["待发布项", "审核意见", "审核人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交审核": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_pending_publishes(self) -> list[dict[str, Any]]:
        """获取所有待发布的审核项。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "待确认"]

    def get_audit_opinions(self, publish_item: str) -> list[str]:
        """获取某发布项的所有审核意见。"""
        rows = store.rows(self.MODULE)
        return [r.get("审核意见", "") for r in rows if r.get("待发布项") == publish_item]

    def get_publish_items_by_auditor(self, auditor: str) -> list[dict[str, Any]]:
        """获取指定审核人负责的发布项。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("审核人员") == auditor]

    def get_publish_status_summary(self) -> dict[str, Any]:
        """发布审核状态汇总。"""
        rows = store.rows(self.MODULE)
        items = set(r.get("待发布项", "") for r in rows)
        return {
            "total_items": len(items),
            "approved": sum(1 for r in rows if r.get("status") == "已确认"),
            "pending": sum(1 for r in rows if r.get("status") == "待确认"),
            "rejected": sum(1 for r in rows if r.get("status") == "已撤回"),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["publish_status"] = self.get_publish_status_summary()
        return base