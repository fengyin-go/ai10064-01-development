"""通知模板领域服务：模板管理、通知触发、消息渲染引擎。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class NotifyTempService(BaseModuleService):
    MODULE = "notify_temp"
    ENTITY = "通知模板"
    OPERATION_TERM = "发布模板"
    ACTION_HOLD = None
    LIST_FIELDS = ["模板名称", "通知类型", "触发条件", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["模板名称", "通知类型", "触发条件"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布模板": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def render_template(self, template_name: str, variables: dict[str, str]) -> str:
        """渲染通知模板并填充变量。"""
        rows = store.rows(self.MODULE)
        tmpl = next((r for r in rows if r.get("模板名称") == template_name and r.get("status") == "已确认"), None)
        if not tmpl:
            return f"[未找到模板: {template_name}]"
        trigger = tmpl.get("触发条件", "")
        result = trigger
        for key, val in variables.items():
            result = result.replace("{" + key + "}", val)
        return result

    def get_templates_by_type(self, notify_type: str) -> list[dict[str, Any]]:
        """获取指定通知类型的所有模板。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("通知类型") == notify_type]

    def list_available_triggers(self) -> list[str]:
        """列出所有可用的触发条件。"""
        rows = store.rows(self.MODULE)
        triggers = set()
        for r in rows:
            if r.get("status") == "已确认":
                triggers.add(r.get("触发条件", ""))
        return sorted(triggers)

    def get_active_templates(self) -> list[dict[str, Any]]:
        """获取所有已确认的活跃模板。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "已确认"]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_templates"] = len(self.get_active_templates())
        base["available_triggers"] = self.list_available_triggers()
        return base