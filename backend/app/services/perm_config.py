"""访问控制领域服务：权限角色管理、模块访问范围配置、数据边界控制。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PermConfigService(BaseModuleService):
    MODULE = "perm_config"
    ENTITY = "访问控制"
    OPERATION_TERM = "保存配置"
    ACTION_HOLD = None
    LIST_FIELDS = ["角色名称", "模块范围", "数据边界", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["角色名称", "模块范围", "数据边界"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"保存配置": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def check_access(self, role: str, module: str) -> bool:
        """检查指定角色是否有某模块的访问权限。"""
        rows = store.rows(self.MODULE)
        config = next((r for r in rows if r.get("角色名称") == role and r.get("status") == "已确认"), None)
        if not config:
            return False
        modules = config.get("模块范围", "")
        return module in modules or "全部" in modules

    def get_role_permissions(self, role: str) -> dict[str, Any]:
        """获取指定角色的完整权限配置。"""
        rows = store.rows(self.MODULE)
        config = next((r for r in rows if r.get("角色名称") == role), None)
        if not config:
            return {"role": role, "has_config": False}
        return {
            "role": role,
            "has_config": True,
            "modules": config.get("模块范围", ""),
            "data_boundary": config.get("数据边界", ""),
            "status": config.get("status", ""),
        }

    def get_active_roles(self) -> list[str]:
        """获取所有已确认的角色列表。"""
        rows = store.rows(self.MODULE)
        return [r.get("角色名称", "") for r in rows if r.get("status") == "已确认"]

    def get_modules_coverage(self) -> dict[str, list[str]]:
        """获取各模块被哪些角色覆盖。"""
        rows = store.rows(self.MODULE)
        coverage: dict[str, list[str]] = {}
        for r in rows:
            if r.get("status") != "已确认":
                continue
            for m in r.get("模块范围", "").split(","):
                m = m.strip()
                if m:
                    coverage.setdefault(m, []).append(r.get("角色名称", ""))
        return coverage

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_roles"] = self.get_active_roles()
        base["modules_coverage"] = self.get_modules_coverage()
        return base