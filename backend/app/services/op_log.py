"""操作日志领域服务：日志记录、操作审计、用户行为追踪和统计。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class OpLogService(BaseModuleService):
    MODULE = "op_log"
    ENTITY = "操作日志"
    OPERATION_TERM = "写入日志"
    ACTION_HOLD = None
    LIST_FIELDS = ["操作用户", "操作模块", "操作时间", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["操作用户", "操作模块", "操作时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"写入日志": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_user_activity(self, user: str) -> list[dict[str, Any]]:
        """获取指定用户的所有操作记录。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("操作用户") == user]

    def get_module_operations(self, module_name: str) -> list[dict[str, Any]]:
        """获取指定模块的所有操作记录。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("操作模块") == module_name]

    def get_operation_timeline(self, date_from: str = "", date_to: str = "") -> list[dict[str, Any]]:
        """获取指定时间范围内的操作时间线。"""
        rows = store.rows(self.MODULE)
        filtered = rows
        if date_from:
            filtered = [r for r in filtered if r.get("操作时间", "") >= date_from]
        if date_to:
            filtered = [r for r in filtered if r.get("操作时间", "") <= date_to]
        return sorted(filtered, key=lambda r: r.get("操作时间", ""))

    def get_user_stats(self) -> dict[str, int]:
        """统计各用户的操作次数。"""
        rows = store.rows(self.MODULE)
        user_stats: dict[str, int] = {}
        for r in rows:
            user = r.get("操作用户", "")
            user_stats[user] = user_stats.get(user, 0) + 1
        return dict(sorted(user_stats.items(), key=lambda x: x[1], reverse=True))

    def get_module_stats(self) -> dict[str, int]:
        """统计各模块被操作的次数。"""
        rows = store.rows(self.MODULE)
        module_stats: dict[str, int] = {}
        for r in rows:
            module = r.get("操作模块", "")
            module_stats[module] = module_stats.get(module, 0) + 1
        return dict(sorted(module_stats.items(), key=lambda x: x[1], reverse=True))

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["user_stats"] = self.get_user_stats()
        base["module_stats"] = self.get_module_stats()
        return base