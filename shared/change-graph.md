# T07 知识卡第一阶段交接

将薄荷卡片从内存样例改为读取 `graph_t07_poc_v1` SQLite 快照，保留 API-04 响应结构、路由和联调 ID。数据库缺失或故障走契约已有的 503，未知 ID 走 404。页面按基原、部位、形态和事实分栏，通过 `SourceRef.locator` 进入出处页，缺字段显示「暂无资料」。

- `src/knowledge/schema.sql` 定义表与约束，`data/graph/mint.sql` 提供带稳定 ID 的首批数据。
- `src/knowledge/import_data.py` 在一个 SQLite 事务中建表并导入种子。冲突时保留同 ID 的记录，同版可重复导入；修订原文时需发布新片段 ID 和快照。
- `src/knowledge/database.py` 在同一个只读事务中读取卡片和证据。药材经 `herb_origins` 关联 `taxa`、`parts` 及基原片段。药材的 `facts` 经 `fact_evidence` 关联一个或多个 `chunks`。多个片段可归到同一个版本化 `sources` 记录。
- `src/knowledge/herbs.py` 将查询结果映射到 API-04 响应。Vue 的 `HerbCard.vue` 通过 Vite 的代理请求现有药材接口，`SourceLinks.vue` 负责显示出处链接。

数据许可和定位见 [数据来源清单](data-manifest.md)。启动、实测和待处理的 A/B 集成问题见 [开发自测](poc-report.md)。

## T04 扩充数据与向量小样交接

`graph_t04_poc_v3` 包含 30 首方剂、146 条组成和 150 条独立定位的新增古籍正文。新数据文件 `data/graph/shanghanlun-expanded.json` 存结构化方条、药材及来源位置。`expanded_data.py` 由原导入器在同一事务内调用，保留已有 ID、数据和药材详情契约。旧卡返回值除图谱版本外保持一致。

`vector_probe.py` 以 SQLite 中可展示的片段为输入，使用固定的 BGE ONNX Int8 模型和本地持久化 Chroma，命中结果按片段 ID 回到 SQLite 所读的出处及内容哈希。`apriori.py` 仍从 SQLite 关系和实际组成导出，新增输出记录最终 30 方规则和事务快照，保留此前三方小样文件作为历史证据。网页、A 线代码及公共 API 本轮没有变更。

本轮通过数据量、小样、导入和回归自测。共享识别 ID 清单仍待 A/B 确认。后续 T07 需要补足各药材的已核验基原、药用部位及知识字段，T08 需要确定外部生成服务及复核证据引用，T09 需要按正式 API 验证方剂和规则结果。共有发布配置和 A 线真机任务见 [技术小样报告](poc-report.md)。
