"""推文生成领域服务：从摘要生成推文、多平台适配、推文质量检查。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class TweetGenService(BaseModuleService):
    MODULE = "tweet_gen"
    ENTITY = "推文生成"
    OPERATION_TERM = "生成推文"
    ACTION_HOLD = None
    LIST_FIELDS = ["来源摘要", "推文内容", "发布平台", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["来源摘要", "推文内容", "发布平台"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成推文": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    _PLATFORM_LIMITS = {
        "微博": 140,
        "知乎": 5000,
        "飞书": 3000,
        "微信": 2000,
        "Twitter": 280,
    }

    def generate_tweet(self, summary: str, platform: str, style: str = "default") -> str:
        """从摘要生成推文内容。"""
        limit = self._PLATFORM_LIMITS.get(platform, 500)
        if len(summary) <= limit:
            return summary
        truncated = summary[:limit - 3]
        last_period = max(truncated.rfind("。"), truncated.rfind("."))
        if last_period > limit // 2:
            truncated = truncated[:last_period + 1]
        return truncated + "...全文见原文"

    def check_platform_compliance(self, tweet_text: str, platform: str) -> dict[str, Any]:
        """检查推文是否符合平台要求。"""
        limit = self._PLATFORM_LIMITS.get(platform, 500)
        return {
            "platform": platform,
            "char_limit": limit,
            "actual_length": len(tweet_text),
            "compliant": len(tweet_text) <= limit,
        }

    def get_tweets_by_platform(self, platform: str) -> list[dict[str, Any]]:
        """获取指定平台的所有推文。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("发布平台") == platform]

    def platform_distribution(self) -> dict[str, int]:
        """各平台的推文数量分布。"""
        rows = store.rows(self.MODULE)
        dist: dict[str, int] = {}
        for r in rows:
            plat = r.get("发布平台", "")
            dist[plat] = dist.get(plat, 0) + 1
        return dist

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["platform_distribution"] = self.platform_distribution()
        return base