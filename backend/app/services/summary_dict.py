"""摘要字典领域服务：摘要类型定义、长度规则管理、字典配置与适用场景匹配。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SummaryDictService(BaseModuleService):
    MODULE = "summary_dict"
    ENTITY = "摘要字典"
    OPERATION_TERM = "发布字典"
    ACTION_HOLD = None
    LIST_FIELDS = ["摘要类型", "长度上限", "适用场景", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["摘要类型", "长度上限", "适用场景"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布字典": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    _SUMMARY_TYPES = {
        "短摘要": {"max_len": 80, "scenes": ["社交媒体", "新闻快讯"]},
        "中摘要": {"max_len": 200, "scenes": ["报告摘要", "文档概览"]},
        "长摘要": {"max_len": 500, "scenes": ["论文摘要", "深度分析"]},
        "推文摘要": {"max_len": 140, "scenes": ["推文发布", "即时通知"]},
        "技术摘要": {"max_len": 300, "scenes": ["技术文档", "API 文档"]},
    }

    def get_type_config(self, summary_type: str) -> dict[str, Any] | None:
        """获取指定摘要类型的配置信息。"""
        return self._SUMMARY_TYPES.get(summary_type)

    def suggest_type_for_text(self, text: str) -> str:
        """根据文本长度推荐摘要类型。"""
        length = len(text)
        if length <= 200:
            return "短摘要"
        elif length <= 1000:
            return "中摘要"
        elif length <= 5000:
            return "长摘要"
        return "技术摘要"

    def check_length_compliance(self, summary_text: str, summary_type: str) -> dict[str, Any]:
        """检查摘要文本是否符合该类型的长度限制。"""
        cfg = self._SUMMARY_TYPES.get(summary_type)
        if not cfg:
            return {"compliant": False, "reason": f"未知类型: {summary_type}"}
        max_len = cfg["max_len"]
        actual = len(summary_text)
        return {
            "type": summary_type,
            "max_allowed": max_len,
            "actual_length": actual,
            "compliant": actual <= max_len,
            "overflow": max(0, actual - max_len),
        }

    def get_active_dict_rules(self) -> list[dict[str, Any]]:
        """获取所有已确认的字典规则。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "已确认"]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_rules"] = len(self.get_active_dict_rules())
        base["supported_types"] = list(self._SUMMARY_TYPES.keys())
        return base