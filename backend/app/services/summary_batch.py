"""摘要批次领域服务：批次管理、批量文档摘要处理、批次状态追踪。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SummaryBatchService(BaseModuleService):
    MODULE = "summary_batch"
    ENTITY = "摘要批次"
    OPERATION_TERM = "启动批次"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "进入日期", "文档范围", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["批次编号", "进入日期", "文档范围"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"启动批次": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_batch_progress(self, batch_id: str) -> dict[str, Any]:
        """获取某批次的处理进度。"""
        rows = store.rows(self.MODULE)
        batch = next((r for r in rows if r.get("批次编号") == batch_id), None)
        if not batch:
            return {"error": "批次不存在"}
        doc_range = batch.get("文档范围", "")
        doc_refs = [d.strip() for d in doc_range.split(",") if d.strip()]
        summaries = store.rows("summary_gen")
        matched = [s for s in summaries if s.get("原文编号") in doc_refs]
        return {
            "batch_id": batch_id,
            "total_docs": len(doc_refs),
            "summarized": len(matched),
            "progress": round(len(matched) / max(len(doc_refs), 1), 4),
            "status": batch.get("status", ""),
        }

    def list_active_batches(self) -> list[dict[str, Any]]:
        """列出所有活跃的批次（草稿或待确认状态）。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("草稿", "待确认")]

    def get_batch_summary_stats(self, batch_id: str) -> dict[str, Any]:
        """统计某批次下的摘要质量分布。"""
        progress = self.get_batch_progress(batch_id)
        qual_rows = store.rows("quality_check")
        batch_quals = [q for q in qual_rows if q.get("登记编号", "").startswith(batch_id[:4])]
        return {
            "batch_id": batch_id,
            "total_quality_checks": len(batch_quals),
            "confirmed": sum(1 for q in batch_quals if q.get("status") == "已确认"),
            **progress,
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_batches"] = len(self.list_active_batches())
        return base