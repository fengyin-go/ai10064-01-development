"""版本发布领域服务：发布版本管理、回退机制、发布历史追踪。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ReleaseVerService(BaseModuleService):
    MODULE = "release_ver"
    ENTITY = "版本发布"
    OPERATION_TERM = "确认发布"
    ACTION_HOLD = None
    LIST_FIELDS = ["发布说明", "审核人员", "回退版本", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["发布说明", "审核人员", "回退版本"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认发布": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_latest_release(self) -> dict[str, Any] | None:
        """获取最新确认的发布版本。"""
        rows = store.rows(self.MODULE)
        confirmed = [r for r in rows if r.get("status") == "已确认"]
        if not confirmed:
            return None
        return max(confirmed, key=lambda r: r.get("id", 0))

    def get_rollback_target(self, current_version: str) -> str | None:
        """获取指定版本的回退目标。"""
        rows = store.rows(self.MODULE)
        current = next((r for r in rows if r.get("生效版本") == current_version), None)
        if not current:
            return None
        return current.get("回退版本")

    def get_release_history(self) -> list[dict[str, Any]]:
        """获取所有版本发布历史（按时间倒序）。"""
        rows = store.rows(self.MODULE)
        return sorted(rows, key=lambda r: r.get("id", 0), reverse=True)

    def get_release_stats(self) -> dict[str, Any]:
        """版本发布统计。"""
        rows = store.rows(self.MODULE)
        total = len(rows)
        confirmed = sum(1 for r in rows if r.get("status") == "已确认")
        rolled_back = sum(1 for r in rows if r.get("status") == "已撤回")
        return {
            "total_releases": total,
            "confirmed_releases": confirmed,
            "rolled_back": rolled_back,
            "active_release": self.get_latest_release(),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["release_stats"] = self.get_release_stats()
        return base