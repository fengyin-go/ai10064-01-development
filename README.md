# AI 文档摘要生成台

AI 自动生成文档摘要并支持人工质量核验，覆盖多语种文档与摘要批次管理。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          SQLite 数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 文档登记 | `document` | 文档登记 | 文档标题、语种标识、提交日期 |
| 摘要生成 | `summary_gen` | 摘要生成 | 原文编号、摘要文本、生成方式 |
| 质量核验 | `quality_check` | 质量核验 | 摘要编号、核验结果、核验人员 |
| 审核记录 | `audit_rec` | 审核记录 | 审核编号、审核人员、审核日期 |
| 摘要字典 | `summary_dict` | 摘要字典 | 摘要类型、长度上限、适用场景 |
| 原文对照 | `source_compare` | 原文对照 | 原文段落、摘要对应、遗漏标记 |
| 生效率统计 | `efficiency` | 生效率统计 | 统计周期、总文档数、通过率 |
| 摘要批次 | `summary_batch` | 摘要批次 | 批次编号、进入日期、文档范围 |
| 关键词提取 | `keyword_ext` | 关键词提取 | 关键词组、权重排序、所属文档 |
| 推文生成 | `tweet_gen` | 推文生成 | 来源摘要、推文内容、发布平台 |
| 段落拆分 | `paragraph` | 段落拆分 | 原文编号、段落序号、段落文本 |
| 生效率对照 | `eff_compare` | 生效率对照 | 模型版本、生效率值、对比基线 |
| 版本发布 | `release_ver` | 版本发布 | 发布说明、审核人员、回退版本 |
| 通知模板 | `notify_temp` | 通知模板 | 模板名称、通知类型、触发条件 |
| 访问控制 | `perm_config` | 访问控制 | 角色名称、模块范围、数据边界 |
| 操作日志 | `op_log` | 操作日志 | 操作用户、操作模块、操作时间 |
| 生成规则 | `gen_rule` | 生成规则 | 规则名称、适用类型、生效日期 |
| 发布审核 | `publish_audit` | 发布审核 | 待发布项、审核意见、审核人员 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 工作台使用

首页输入编号、标题和正文，保存后生成送核稿，页面显示稿号和机检评分。业务模块链接可打开各模块的记录工作台。后端使用 WORKBENCH_DB 和 DOCSTORE_DB 指定两个 SQLite 文件，默认保存在 runtime 目录。摘要在本机处理，无需密钥。

### 编辑接口

在 /docs 可以试用以下接口。先通过 /api/doc-summary/store 登记 doc_id、title、content，再在 /api/editor/drafts 提交 doc_id。sections 为可选的一组从 1 开始的句段序号。原稿提纲见 /api/editor/sources/{doc_id}。

以下路径均以 /api/editor 为前缀。对稿号调用 POST /drafts/{number}/inspect，凭检查号在 POST /inspections/{check}/sign 提交 reviewer 和 decision（通过、退修、撤回）。通过后可向 /drafts/{number}/layout 提交 platform 和可选的 template 生成渠道稿。模板使用已发布通知模板的触发条件，可引用 {标题}、{摘要}、{平台} 和 {审核人}。

提交期号 issue、排版号列表 layouts 和 publisher 到 POST /editions 即可组版。通过 GET /editions/{number}/download 取内容，POST /editions/{number}/pickup 按 channel 和 recipient 领取，POST /pickups/{number}/ack 确认签收。查账使用 GET /editions/{number}/balance。所有分发记录保存在本地，不连接外部平台。
