# T09 方剂关联与规则挖掘交接

基线为 `feat/knowledge-data` 的 `ad401c6`。复用 T04/T07 的 SQLite 图谱、方剂与许可数据，沿用 [数据来源清单](data-manifest.md)。本轮没有新增药材或方剂来源。

| 接口 | 页面与示例 |
| --- | --- |
| API-07 `GET /api/v1/formulas` | `/formulas?herb_id=herb_guizhi` 或 `/formulas?topic=温通经脉`。两项同时提交取交集。结果附原方组成、图谱路径、配伍注意状态及出处。 |
| API-08 `GET /api/v1/formulas/{formula_id}` | `/formulas/formula_shl_028_1`。知识卡可进入药材筛选，问答中的关联方剂可直达详情。 |
| API-09 `GET /api/v1/association-rules` | `/association-rules`。可按药材筛选并查看指标、计数及支持方剂。筛选沿用全库分母。 |

## 离线挖掘与复算

在项目根目录运行，之后沿用 `uvicorn src.main:app` 和 Vite 启动方式。

```powershell
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m src.knowledge.rules
```

[规则快照](../data/rules.json) 保存输入、证据映射、版本、参数、运行时间、排除记录、候选计数及支持方剂。按 `formula_id` 计一次事务，同方内按规范 `herb_id` 去重。实测图谱版本 `graph_t07_v1`，有效事务 30 首，排除 0 首。有向候选 122 条，达到阈值 53 条。阈值为计数 ≥ 2、置信度 ≥ 0.6、提升度 ≥ 1，项集长度上限为 2，输出保留 6 位小数。发布时替换完整快照；更换知识库后需重新发布，服务校验当前事务与图谱版本。

白术 → 茯苓的支持方剂为 `formula_shl_028_1`、`formula_shl_067_1`。原始事务计数分别为白术 2、茯苓 4、并集 2，故支持度为 2/30 ≈ 0.066667，置信度为 2/2 = 1，提升度为 1 ÷ (4/30) = 7.5。自动测试另从原始事务逐条复算全部候选。

## 开发自测

- Python 3.10.11 下 9 项测试通过。覆盖按药材及主题查询、交集、原文定位、无匹配、404、无效参数、重复导入、外键、撤回来源及失效快照。用真实数据验证筛选无规则，以测试快照覆盖全库无达标规则；另验证有效事务不足及规则文件缺失。
- Vite 生产构建通过。Edge 390 px 视口验证方剂查询、详情、空结果、404、规则、筛选无规则及薄荷知识卡，无横向溢出；识别预览入口可访问。
- 原有识别匿名会话、上传、知识卡、图谱、BGE/Chroma 和本地多轮问答通过回归。T11 真实跨线联调及 T12 交叉验收待执行。

