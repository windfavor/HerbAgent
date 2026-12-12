# T04 与 T07 开发自测

执行日期为 2026-12-12。基于 `feat/knowledge-card` 的 `358ecd7` 创建 `feat/knowledge-data`。验证环境为 Windows PowerShell、Python 3.10.11、Node 24.21.0 和本机 Edge。

## 启动与重复导入

从仓库根目录运行。若尚未安装依赖，先按知识卡分支使用 Python 虚拟环境安装 `src/requirements.txt`，通过 `npm.cmd --prefix src/frontend ci` 安装前端依赖。

```powershell
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

另一个窗口运行 `npm.cmd --prefix src/frontend run dev`，打开 `http://127.0.0.1:5173/herbs/demo_mint`。默认数据库为 `.herbagent/knowledge.sqlite3`，可以用环境变量 `HERBAGENT_KNOWLEDGE_DB_PATH` 为导入和读取指定同一路径。导入器也接受 `--db`。

## 实测结果

| 检查 | 实际结果 |
|---|---|
| 同一空白临时数据库连续导入两次 | 两次均成功。1 条药材、1 条联调路由映射、1 条来源、2 条语料片段、1 条分类、1 条部位、1 条基原关联、1 条事实、1 条事实证据、1 条快照版本。外键检查为空，两个片段的原文哈希复算一致。 |
| API-04 样例和联调旧 ID | `demo_mint` 与 `demo-mint` 均返回 200，返回同一薄荷卡片、两个 PDF 定位和版本 `graph_t07_poc_v1`。 |
| 实际读取 SQLite | 修改临时库中薄荷名称后，下一次 HTTP 请求立即返回改过的名称，验证后恢复该临时记录。 |
| 未知 ID、知识库故障 | 未知 ID 返回 404 `NOT_FOUND`。在测试副本中移除快照表后返回 503 `KNOWLEDGE_UNAVAILABLE`。Edge 分别显示「未找到该药材」和「请求失败」。 |
| 知识卡和出处 | Edge 显示薄荷、学名、地上部分、干燥品及未录入字段的「暂无资料」。页面输出含实际出处标题和第 571、572 个 PDF 页的链接。出处核验和直连限制见 data-manifest。 |
| A 线回归 | Edge 打开 `/demo/preview` 并显示文件选择控件。模拟 recognized、unknown 请求分别返回原薄荷候选和空候选，`/demo/uploads` 的合成 PNG multipart 返回 200，文件名和部位匹配。 |
| 前端生产构建 | `npm.cmd --prefix src/frontend run build` 成功。 |

## 进度与后续集成

- T04 完成现代资料小样和出处记录。3 首方剂导入及 Apriori 小样、5 条古籍检索、完整数据规模及许可复核仍待执行。
- T07 完成第一张数据驱动知识卡。图谱查询、规则推理、别名查找、配伍 API、独立出处 API 和正式覆盖范围仍待推进。
- 此次回归针对知识卡分支基线上的 A 线入口。待知识卡 PR 合入后，由双方共同处理远程 A 线的启动模块导入方式、Python 版本、依赖清单和 `.gitignore` 冲突，再回归 API-01/02。正式类别映射与 `herb_id` 仍待确认。
- 本记录是开发自测。队友审核和正式交叉验收待执行。

## T04 B 线方剂、检索和挖掘小样

知识快照 `graph_t04_poc_v2`。Windows PowerShell 从仓库根目录运行：

```powershell
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m src.knowledge.retrieve '桂枝湯方'
.\.venv\Scripts\python.exe -m src.knowledge.apriori --output data/graph/t04-apriori.json
```

`formula_schema.sql` 增加方剂和有序药味组成表，以及从组成派生的 `CONTAINS` 关系和证据视图。Apriori 直接读取 SQLite，与基原和事实出处共用来源表。输出包含原始方剂组成、证据 ID、图谱和事务版本、事务 SHA-256、算法版本、参数、候选计数和支持方剂。该文件是 T04 样本证据。正式 API-09 仍需按 T09 的数据规模、阈值和空结果契约实现。

| 检查 | 实测结果 |
|---|---|
| 原型库升级和重复导入 | 先建立 V1 薄荷库，再导入两次。两次 SQL 快照一致，外键检查为空，`integrity_check` 为 `ok`。最终为 3 方、16 条组成、16 条关系及各自证据、2 个来源、7 个片段（5 古籍、2 现代）。 |
| 实际 Apriori | 3 条事务，`min_count=2`、`min_confidence=0.6`、`min_lift=1.0`、`max_len=2`，共 24 条候选，24 条达到小样阈值。输出精度为 6 位小数。 |
| 人工复算 | 生姜和大枣均只出现在桂枝汤与葛根汤。对生姜 → 大枣，`N=3, n(X)=2, n(Y)=2, n(X∪Y)=2`。支持度为 2/3（0.666667），置信度为 2/2（1.0），提升度为 1 ÷ (2/3)（1.5）。再运行所得 JSON 与归档结果一致。 |
| 古籍检索 | 五个独立查询各命中预期片段，逐条核对原文、固定修订、定位文本和哈希。没有命中的查询及空查询返回空。临时库里撤回一个片段后，检索排除该片段，事务导出拒绝使用受影响方剂。 |
| 知识卡回归 | V1 与 V2 卡片数据除版本号外相同。两个薄荷 ID HTTP 200，未知 ID HTTP 404，识别预览 HTTP 200。Edge 中薄荷、学名、暂无资料和原有出处链接仍正常显示。 |
| 共享 ID | 清单包含 10 个无重复的候选 ID，覆盖全部已入库方剂药味，待 A/B 共审。 |

实际检索片段 ID 为 `shl_2607901_guizhi`、`shl_2607901_gegen`、`shl_2607901_mahuang`、`shl_2607901_taiyang`、`shl_2607901_buchuan`。检索采用 SQLite 原文或定位标签的字面匹配，基于这次固定的古籍修订核验命中；未执行各浏览器的高亮行为检查。见 [数据来源清单](data-manifest.md) 和 [Apriori 原始输出](../data/graph/t04-apriori.json)。

本轮完成小样目标。正式 T04 的至少 30 首去重有来源方剂、至少 150 条可定位语料（含至少 30 条古籍）、向量模型与发布配置的实际锁定仍缺。此次未连接外部生成服务或运行向量检索。首批药材的类别和图像授权由双方另行复核。A 线业务代码与公共接口未改动，待原知识卡 PR 合入后再处理共用运行环境和联调。

## T04 扩充快照实测与逐项验收

| T04 B 线条目 | 状态与证据 |
|---|---|
| 30 首有来源去重方剂 | 通过。30 个不同规范方名、30 个不同规范组成集合，原方及对应原文位置见数据源。SQLite 实际包含 146 条组成和 146 条对应关系/证据。 |
| 150 条语料，其中至少 30 条古籍 | 通过。150 条新增古籍正文各有唯一内容哈希及原始行定位。另有 27 条方题锚点和 7 条既有片段，总索引 184 条，古籍 182 条、现代 2 条。 |
| 至少 3 首实际导入与 Apriori | 通过。用最终 SQLite 快照导出全部 30 条有效事务。最小出现次数 2，置信度 0.6，提升度 1.0，最大项集 2，输出 6 位小数。122 条候选、53 条达阈值。全部候选均从原始事务独立重算，结果一致。 |
| 至少 5 条可检索古籍并可定位 | 通过。前一轮的五个字面查询及固定修订证据仍可复核。增强版另实际运行 5 组向量查询，覆盖 4 个古籍目标和 1 个现代资料目标。 |
| 本地向量配置与成套版本 | 已实测。Windows、Python 3.10.11、ONNX Runtime 1.23.2 CPUExecutionProvider、tokenizers 0.23.3、NumPy 2.2.6、Chroma 1.5.9。适配器入口 `src.knowledge.vector_probe`，固定 BGE Int8 导出，int64 输入、右侧批内补齐、256 token 截断、CLS 池化、L2 归一化、512 维 float32、余弦距离。 |
| 数据使用与发布配置 | SQLite 和 Chroma 在本机，图谱、语料、索引和事务哈希均有记录。本机使用 Vite 开发代理，尚待共同确认发布时的同源 HTTPS、目标手机、A 线模型和图片权限。外部生成服务及其模型 ID、适配器、额度、超时和数据留存条件尚未核定，影响 T08 的真实调用验收。 |

Apriori 复算样例为生姜 → 大枣，`N=30, n(X)=14, n(Y)=14, n(X∪Y)=11`。支持度 11/30 = 0.366667，置信度 11/14 = 0.785714，提升度 (11/14)/(14/30) = 1.683673。事务 SHA-256 为 `428084f622a1af864ba0c5d01d34f3454efe5816c60959e7ec794cf8b2bec4a6`。

| 向量查询目标 | 预定片段名次 |
|---|---:|
| 白虎加人参汤方条 | 1 |
| 栀子豉汤方条 | 2（首位为栀子生姜豉汤） |
| 薄荷性味与归经 | 1 |
| 太阳病头项强痛、恶寒片段 | 1 |
| 阳明少阳证不见、不传片段 | 1 |

本轮五题 Top-5 目标命中 5/5，Top-1 4/5。重放时保留了同一证据目标和可回查的出处。小样用来验证真实召回及来源装配，未用于整库召回率或生成准确率判断。索引版本为 `aeba4cb28a5d1c6843f6c367de05644887c579d28ec6592d1bc3c36c4ba0a441`，语料版本为 `graph_t04_poc_v3-9936d88c6cac`。五题完整结果含分数和各条来源链接。

回归通过旧库升级、两次导入 SQL 快照相同、SQLite 完整性和外键检查、所有新增行与固定原文一致、薄荷卡内容除快照版本外一致、旧 ID 兼容、未知 ID HTTP 404、识别两种模拟状态与预览、原有 PNG 上传和前端生产构建。

在项目根目录运行以下命令。向量模型文件 `model_int8.onnx` 和 `tokenizer.json` 默认位于 `.herbagent/t04-input/bge`。从固定 ONNX 修订取得后由程序核对哈希，也可用 `--model-dir` 指定。官方模型下载入口不可达时，本轮通过镜像取得并核验上游权重哈希。

```powershell
.\.venv\Scripts\python.exe -m src.knowledge.import_data
.\.venv\Scripts\python.exe -m pip install -r src/knowledge/requirements-vector.txt
.\.venv\Scripts\python.exe -m src.knowledge.vector_probe "查找薄荷的性味和归经" --top 5
.\.venv\Scripts\python.exe -m src.knowledge.apriori --output data/graph/t04-apriori-expanded.json
```

- [扩充方剂事务与 Apriori 结果](../data/graph/t04-apriori-expanded.json)
- [五组真实向量查询及来源定位](../data/graph/t04-vector-results.json)
- [来源、固定版次与许可](data-manifest.md)

## T04 A 线双类小样测试准备

使用现有 A/B 合并分支、临时 SQLite 数据库和本机 FastAPI 测试客户端。使用 [A 线样本清单](data-manifest.md#t04-a-线识别小样) 的 6 个本地文件。测试使用受控模型输出。

| 用例 | 实际结果 |
|---|---|
| 逐个上传两张薄荷、三张金银花和一张 PNG 流程图 | 6/6 返回 201，图片引用和部位字段可读取 |
| 云端未配置及在复核时拒绝外发 | 6/6 返回 503 `MODEL_UNAVAILABLE`，6/6 返回 403 `CLOUD_CONSENT_REQUIRED`，后者未进入模型适配器 |
| 用固定模型输出验证类别和范围外场景 | 5 张植物照片的预定候选映射到 `demo_mint` 或 `herb_jinyinhua`，流程图的预定输出为 `unknown` |
| 直接查询当前 B 线知识库 | 薄荷返回 200，金银花返回 404 |

真实图文复核可用本机测试快照 `.herbagent/t04-input/vision-pilot-graph.json`，其 `graph_version` 为 `t04-a-vision-pilot-test-v1`。快照仅用于这两个 ID 的测试映射。要复跑，请在启动后端的 PowerShell 会话按 [API-03 配置](change-vision.md#api-03-云端复核接线) 设置服务地址、模型 ID、密钥和快照路径。先用一张来源和外发条件已核对的照片，记录请求追踪号、时延、候选及观察依据。

端侧还需补足可分组的标注素材，安装训练与 ONNX 导出环境，再用 Android Chrome 记录真机推理。这轮结果可用于接口回归，模型识别效果和 Android 推理尚待实际测试。

### T04 薄荷的真实云端复核

同一张薄荷照片的净化内容一致。两次请求均返回 HTTP 200，模型 ID 为 `qwen3.8-flash`，映射快照为 `t04-a-vision-pilot-test-v1`。设备对应关系来自 A 线成员实测反馈。

| 设备 | 业务状态 | 首选候选 | 结果 |
|---|---|---|---|
| 电脑 | `recognized` | 薄荷 | 映射到 `demo_mint`，其他候选为库外名称 |
| 手机 | `need_more_views` | 薄荷（唇形科薄荷属） | 暂定名称未精确匹配，建议补拍花、茎和整株 |

这两次请求验证了电脑和手机通过同一后端进行真实图文复核。本轮未采集请求时延及 Android 机型与浏览器版本。金银花的真实复核、跨线知识卡衔接和端侧 ONNX 推理待实测。

### T04 金银花名称映射复查

电脑端真实复核使用模型 `qwen3.8-flash` 和小样快照 `t04-a-vision-pilot-test-v1`。两张提交图来自不同来源页。本次首选输出「忍冬」，证据分别指向提交时标注为花、叶的两张图；返回 `unknown`、`herb_id: null`、`missing_views: []`。这是小样快照只有「金银花」名称时的映射结果，未返回补拍建议。这一组用来排查名称与 ID 映射。

新版小样快照 `t04-a-vision-pilot-test-v2` 为 `herb_jinyinhua` 增加精确识别映射词「忍冬」「Lonicera japonica」「Lonicera japonica Thunb.」。这里映射植物识别候选到科普条目，保留模型给出的原始候选名称。来源说明忍冬与金银花的植物基原关系。[香港植物标本室](https://herbarium.gov.hk/en/hk-plant-database/plant-detail/index.html?oID=5198&pType=species) · [神农 Alpha 的药材出处](https://shennongalpha.westlake.edu.cn/zh/knowledge/nmm-01ae)

本地根据已记录候选与视图复现模型输出时，「忍冬」可映射到 `herb_jinyinhua`。山银花、忍冬属和忍冬藤不会命中该映射。B 线金银花知识卡仍待收录。

### T04 金银花双端真实复测

A 线成员确认电脑和手机均完成复测。服务端记录的两次请求均返回 HTTP 200、`recognized`。模型为 `qwen3.8-flash`，映射快照为 `t04-a-vision-pilot-test-v2`。

| 服务端候选名称 | 药材 ID | 状态 |
|---|---|---|
| 金银花 | `herb_jinyinhua` | `recognized` |
| 忍冬 | `herb_jinyinhua` | `recognized` |

两次请求都提交了一张图片，选择的拍摄部位均为 `whole`。当前服务端记录没有区分设备来源，也没有采集请求时延。ADB 核对手机型号为 RMX3800、Android 16，Chrome 安装包版本为 108.0.5359.128，USB 转发端口为 8000。薄荷和金银花已有真实云端复核记录，手机端 ONNX 推理与离线测试待执行。

### T04 两类模型训练和桌面 ONNX 验证

使用 CPU 版 PyTorch 2.11.0 与 torchvision 0.26.0，加载 MobileNetV3-Small 的 ImageNet 初始权重。冻结编码器，使用归一化的 576 维特征训练薄荷、金银花两类的分类头。训练选择两类的 `group_02`（共 3 张），整组留出薄荷 `group_01`、金银花 `group_03`（共 2 张）。训练与测试之间未发现像素级重复文件。

导出固定单图输入的 `encoder.onnx` 和 `head.onnx`，opset 18。在 Windows ONNX Runtime 1.32.0 CPU 上，逐图检查编码特征和分类结果的数值一致性，绝对、相对容差均为 0.0001。两份模型均通过 ONNX 检查，并复核了文件哈希和输入输出形状。

| 留出样本 | 预期 | ONNX 预测 |
|---|---|---|
| 薄荷 `group_01/wikimedia_flower.jpg` | 薄荷 | 金银花 |
| 金银花 `group_03/wikimedia_stem.jpg` | 金银花 | 金银花 |

两张图仅记录逐图预测。Android 浏览器加载、断网推理、同株多视图融合和效果评估仍待执行。模型文件和逐图结果保存在仓库旁的本机小样目录中。

### T04 Android 真机单图离线复测

2026-12-12，A 线成员确认金银花小样在 RMX3800（Android 16，Chrome 108.0.5359.128）上经 USB 连接运行和断开后重新选图运行均成功，ID 为 `herb_jinyinhua`，且两次模型版本一致。本机发布模型为 `4a22631f8b2719b2`。详见 [端侧实测记录](change-mobile.md#当前实测)。
