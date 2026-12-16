# T08 古籍问答与会话交接

基于 `4b278ba` 的 T07 知识库。Vue 入口为 `/chat`。药材卡带入来源药材提示，由用户显式选择。A 线继续使用原有 `/api/v1/sessions` 和图片上传。API-06 和 API-13 使用 V1.1 已定义的字段和响应结构。

## 本地启动

沿用项目的 Python 3.10 或更高版本虚拟环境。模型权重、分词器与路径见 [T04 小样报告](poc-report.md#t04-扩充快照实测与逐项验收)。旧开发进程需要重启才能注册问答路由。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r src/knowledge/requirements-vector.txt
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

另一个窗口执行 `npm.cmd --prefix src/frontend run dev`，打开 [古籍问答](http://127.0.0.1:5173/chat)。默认 `local` 模式组合核验后的陈述，SQLite、BGE ONNX 和 Chroma 都在本机运行，无需服务密钥。可通过 `HERBAGENT_MODEL_DIR` 和 `HERBAGENT_INDEX_DIR` 指定 T04 模型文件和持久索引路径。

## 生成服务接入

拟接入阿里云百炼 Qwen 的 OpenAI-compatible Chat Completions。团队需在工作空间选定支持 `response_format=json_object` 的实际模型。生成适配器按 JSON 只接收候选陈述编号，后端使用源自本地库的陈述和引用组成答复。

| 环境变量 | 配置 |
|---|---|
| `HERBAGENT_GENERATION_MODE` | 默认为 `local`。通过正式外发验收后可配置 `compatible`。 |
| `HERBAGENT_GENERATION_BASE_URL` | 工作空间的 HTTPS 兼容基址，适配器追加 `/chat/completions`。 |
| `HERBAGENT_GENERATION_MODEL` | 实际获准、支持 JSON 输出的模型 ID。 |
| `HERBAGENT_GENERATION_API_KEY` | 服务端密钥。 |
| `HERBAGENT_ALLOW_GENERATION_EGRESS` | 确认服务数据使用、留存和证据外发范围后设为 `1`。 |

工作流上限为 25 秒，涵盖等待并发槽、检索和生成；上游连接上限为 3 秒，其余 HTTP 阶段上限为 12 秒。服务限流、结构不符、不可用、超时分别返回 429、502、503、504。外部适配器不自动重发。前端在传输中断时沿用原幂等键，明确失败后由用户主动发起新请求。追踪日志只记录 trace、阶段、分支和计数。工作流外部追踪关闭。上游请求只包含本轮问题和核验后的候选陈述。

[百炼 Chat Completions](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions) · [百炼结构化输出](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-structured-output)

## 证据与会话

- `rag_retrieval.py` 组合名称/别名、T04 向量检索、关键词与 T07 图谱。相似度用于排序，候选陈述取自有来源的卡片事实、原方组成及词面匹配的古籍片段。提交和幂等重放均重新检查引用展示状态。
- `rag_workflow.py` 使用 LangGraph 串接意图、检索、证据审查、生成与澄清/限答。绑定后可沿用当前 revision 的上轮主题；未绑定时只在当前轮解析药材。正式语义支持和医疗限答评估留待 T12。
- `chat_store.py` 复用 A 线匿名会话、令牌鉴权和幂等表，在同一 SQLite 运行库增加问答记录及租约。切换或清除推进 revision，迟到结果无法写回。Vue 只在当前页面内存中持有令牌。
- API-13 支持 `catalog`、`local_candidate`、`clear`。A/B 仍需确认 API-03 识别记录的入库位置、同会话归属、候选判定和版本映射。在记录可核验前，`cloud_candidate` 返回 404。

## 按 T08 自测

执行 `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_t08.py -v`。六组集成测试使用独立 SQLite 运行库、知识库和 Chroma 索引，模型为现有 T04 BGE 权重。

| 验收项 | 实测结果 |
|---|---|
| 语料和证据 | T07 快照 190 条。名称/别名和图谱联查通过，古籍方条与现代资料的真实 chunk_id、版次和原文均经 API-10 复核。 |
| 多轮与限答 | 桂枝的性味、基原、传统功能连续三轮有来源。「出处呢」「原文呢」继承当前 revision 的主题。古籍方条、实体歧义、缺证据和配伍暂无记录通过。个体医疗请求未调用生成器。 |
| 会话、并发和幂等 | 实测选择、切换、清除、双会话隔离、跨会话拒绝、未绑定单轮解析、同键重放、冲突及并发限制。延迟请求期间切换药材，旧请求返回 409，数据库无迟到答复。 |
| 服务异常 | 注入 HTTP 成功、429、502、503、上游 504 和整轮 504。外发未启用时返回 503。真实 Qwen 请求、模型效果、额度、来源外发许可与服务留存条件均待正式验收。 |
| 移动端和回归 | Edge 390 像素视口实操选药材、两轮提问、打开出处和清除，无横向溢出，浏览器持久存储无令牌。A 线匿名会话、PNG 上传、知识卡、Vue 生产构建和依赖检查通过。 |

本记录为开发自测，API-03 云候选绑定和 T12 交叉评估待双方后续完成。

## 2026-12-16 问答界面、领域判断与集成复测

- 从 B 线基线 `569bd57` 获取并合入 `origin/main` 的 `593843b`。GitHub PR #6 已合并，其分支 `origin/feat/a-cloud-review` 的 `61b66c0` 已全部进入主线。此次合并暂存于本地且无冲突。
- 桌面问答使用左侧导航和药材选择，手机通过顶部菜单操作。消息区占据可用高度并独立滚动，输入框随文字增长，回看时保持原位置。引用默认显示通过 API-10 校验的摘录、书名、版本与定位，原文入口注明整本 PDF 可能触发下载。
- 明确无关问题沿用 API-06 的 `clarify` 状态和领域提示，在检索和调用生成器之前返回。个体化请求仍为 `refused`，库内缺证据为 `insufficient_evidence`。无关与限答不写入最近作答上下文。
- 19 项自动测试及 Vite 构建通过。Edge 在 1280 和 390 像素视口实测桂枝两轮追问、桂枝汤组成、葛根汤与桂枝汤组成比较、无关问题、配伍暂无资料、个人用药限答、引用默认可见、输入框增高和回看位置保留。识别预览、ONNX 入口、薄荷知识卡和方剂查询通过回归。
- 本机进程、用户和系统环境未发现生成密钥或完整配置。已测 `local`、模拟上游返回、超时和未配置。真实 Qwen 请求待验收。配置表中的五项均在后端启动环境设置。兼容基址取对应百炼工作空间提供的地址并保留 `/compatible-mode/v1`，模型选用支持 Chat Completions JSON Object 输出的工作空间模型。联调可用“桂枝的植物基原是什么？”测试真实生成，再用“今天北京天气怎么样？”检查领域拦截。
