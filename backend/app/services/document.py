"""文档登记领域服务：文档注册、语种检测、登记编号生成与文档生命周期管理。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DocumentService(BaseModuleService):
    MODULE = "document"
    ENTITY = "文档登记"
    OPERATION_TERM = "登记文档"
    ACTION_HOLD = None
    LIST_FIELDS = ["文档标题", "语种标识", "提交日期", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["文档标题", "语种标识", "提交日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记文档": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def detect_language(self, title: str) -> str:
        """根据文档标题检测语种。"""
        if not title:
            return "未知"
        cjk = sum(1 for c in title if "\u4e00" <= c <= "\u9fff")
        if cjk / max(len(title), 1) > 0.5:
            return "zh"
        if all(c.isascii() for c in title if c.isalpha()):
            return "en"
        return "zh"

    def generate_doc_id(self) -> str:
        """生成下一个文档登记编号。"""
        rows = store.rows(self.MODULE)
        max_id = max((int(r.get("id", 0)) for r in rows), default=0)
        return f"DOCU-{max_id + 1:04d}"

    def get_docs_by_language(self, lang: str) -> list[dict[str, Any]]:
        """按语种筛选文档。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("语种标识", "") == lang]

    def get_doc_status_summary(self) -> dict[str, int]:
        """文档状态汇总。"""
        rows = store.rows(self.MODULE)
        summary: dict[str, int] = {}
        for s in self.STATUS_ORDER:
            summary[s] = sum(1 for r in rows if r.get("status") == s)
        return summary

    def get_documents_for_summary(self) -> list[dict[str, Any]]:
        """获取可用于生成摘要的已确认文档列表。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") == "已确认"]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["status_summary"] = self.get_doc_status_summary()
        base["docs_ready_for_summary"] = len(self.get_documents_for_summary())
        return base