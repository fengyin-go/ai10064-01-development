"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.document import DocumentService
from app.services.summary_gen import SummaryGenService
from app.services.quality_check import QualityCheckService
from app.services.audit_rec import AuditRecService
from app.services.summary_dict import SummaryDictService
from app.services.source_compare import SourceCompareService
from app.services.efficiency import EfficiencyService
from app.services.summary_batch import SummaryBatchService
from app.services.keyword_ext import KeywordExtService
from app.services.tweet_gen import TweetGenService
from app.services.paragraph import ParagraphService
from app.services.eff_compare import EffCompareService
from app.services.release_ver import ReleaseVerService
from app.services.notify_temp import NotifyTempService
from app.services.perm_config import PermConfigService
from app.services.op_log import OpLogService
from app.services.gen_rule import GenRuleService
from app.services.publish_audit import PublishAuditService

SERVICES: dict[str, BaseModuleService] = {
    "document": DocumentService(),
    "summary_gen": SummaryGenService(),
    "quality_check": QualityCheckService(),
    "audit_rec": AuditRecService(),
    "summary_dict": SummaryDictService(),
    "source_compare": SourceCompareService(),
    "efficiency": EfficiencyService(),
    "summary_batch": SummaryBatchService(),
    "keyword_ext": KeywordExtService(),
    "tweet_gen": TweetGenService(),
    "paragraph": ParagraphService(),
    "eff_compare": EffCompareService(),
    "release_ver": ReleaseVerService(),
    "notify_temp": NotifyTempService(),
    "perm_config": PermConfigService(),
    "op_log": OpLogService(),
    "gen_rule": GenRuleService(),
    "publish_audit": PublishAuditService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
