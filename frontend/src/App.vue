<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">AI 文档摘要生成台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">AI 自动生成文档摘要并支持人工质量核验，覆盖多语种文档与摘要批次管理。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "文档登记", path: "/document" }, { label: "摘要生成", path: "/summary_gen" }, { label: "质量核验", path: "/quality_check" }, { label: "审核记录", path: "/audit_rec" }, { label: "摘要字典", path: "/summary_dict" }, { label: "原文对照", path: "/source_compare" }, { label: "生效率统计", path: "/efficiency" }, { label: "摘要批次", path: "/summary_batch" }, { label: "关键词提取", path: "/keyword_ext" }, { label: "推文生成", path: "/tweet_gen" }, { label: "段落拆分", path: "/paragraph" }, { label: "生效率对照", path: "/eff_compare" }, { label: "版本发布", path: "/release_ver" }, { label: "通知模板", path: "/notify_temp" }, { label: "访问控制", path: "/perm_config" }, { label: "操作日志", path: "/op_log" }, { label: "生成规则", path: "/gen_rule" }, { label: "发布审核", path: "/publish_audit" }]
</script>
