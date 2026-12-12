# A/B 分支合并与回归

将 `origin/main` 的 `fe50f80` 合入 `feat/knowledge-data`，B 线合并前提交为 `739464f`。把 `.gitignore` 冲突收敛为前端构建目录和整个 `.herbagent/`，覆盖图片运行库、知识库、模型和本地索引。

## 启动与依赖

- 公共入口为 `src.main:app`。识别模块使用包内相对导入，保留原有 FastAPI lifespan、预览、会话和上传路由，知识卡注册到同一个 FastAPI 应用。原来使用 `recognition_demo:app --app-dir src` 的本地脚本应切换到 README 的新命令。
- Python 3.10 使用 `timezone.utc`，UTC 时间仍输出带 `+00:00` 的 ISO 8601。根目录 `requirements.txt` 保留 A 线在 Python 3.11 及以上的锁定版本，对 Python 3.10 安装兼容版本。已在 Python 3.10.11 实跑，3.11 及以上组合本轮未实跑。`src/requirements.txt` 继续转引根目录依赖，向量依赖单独安装。
- Vue 锁文件和 Vite 的 `/api`、`/demo` 代理维持原配置。默认私有图片运行库和知识数据使用不同 SQLite 文件，分别由 `HERBAGENT_DB_PATH`、`HERBAGENT_KNOWLEDGE_DB_PATH` 配置。

## 实测

| 范围 | 结果 |
|---|---|
| A 线 API-01 | 经 Vite 创建两个匿名会话，HTTP 201、令牌各异、初始 revision 为 0，响应禁用缓存。 |
| A 线 API-02 | 同批上传合成 PNG、JPEG、WebP 返回 201，部位顺序保留。相同键重放返回相同结果，改部位后复用键返回 409。无令牌、跨会话、未同意和无效媒体分别返回 401、403、403、415。临时运行库恰好保留成功批次的三张图，哈希可复算，JPEG 的 EXIF 已移除。 |
| B 线知识卡 | 同一 FastAPI 的 OpenAPI 同时列出会话、上传和药材详情。两个联调 ID 返回同一薄荷卡，未知 ID 返回 404。Edge 实测薄荷卡、未找到页和识别预览。 |
| B 线 SQLite 与 Apriori | 临时库连续两次导入的 SQL 快照一致，完整性和外键检查通过。30 首、184 条片段、29 个药材实体、146 条组成。Apriori 的 30 条事务、122 条候选、53 条规则与现有结果一致。 |
| B 线检索 | 古籍字面检索命中。用同一 BGE 权重重新建临时 Chroma 索引，184 条，五个目标的排名为 1、2、1、1、1，并核对原文定位。 |
| 依赖与构建 | Python `pip check` 通过，Vue 生产构建通过。 |

## 双方待确认

本次合并保留 API-01/02/04 的方法、路径、响应形状和既有错误语义。本轮没有需要审批才能继续的契约改动。

正式联调前仍需确认三项。其一是识别类别与规范 `herb_id`、`graph_version` 的映射，当前 `demo-mint` 只用于联调。其二是 API-03 的正式识别记录如何交给 API-13 校验同会话候选、显式选择和 `context_revision`，以及 API-06 如何防止迟到结果写回。其三是云端实际发图前的授权复查和发布同源 HTTPS 配置；当前上传只在本地保存图片。
