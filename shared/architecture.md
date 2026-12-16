# 系统架构与接口契约

V1.1 待两人复核，2026-12-11。本文交付 T03 设计。[任务表](tasks.md#验收判据) 是唯一验收口径，[接口样例](contract-examples.json) 用于契约演练。当前工作区为方案包，真机、真实服务、语料许可和真实挖掘证据由 T04 及后续任务补齐。

## 1. 首版架构与交接

项目周期为 2026-12-09 至 12-18。A 全栈负责识别，B 全栈负责知识，两人共同维护公共入口、会话及契约，T12 由对方验收。保留全部首版技术点。

| 功能线 | 组件和数据流 | 需求与工作包 |
|---|---|---|
| A 识别 | Vue 移动页面拍照、选图和标注 → 浏览器内 ONNX 编码、特征融合和分类 → 可选 FastAPI 云端图文复核 → 分栏展示候选 → 用户显式选择科普对象 | R01–R04、R14，见 [T05](tasks.md#t05)、[T06](tasks.md#t06)、[T10](tasks.md#t10) |
| B 知识 | 名称/别名或已选 herb_id → SQLite 知识卡、图谱查询与显式推理 → LangGraph 单智能体工作流检索 SQLite 与 Chroma → 有出处的答复。既有方剂查询读 SQLite，离线 Apriori 读取其方剂组成快照 | R05–R13、R14，见 [T07](tasks.md#t07)、[T08](tasks.md#t08)、[T09](tasks.md#t09) |
| A+B 联调 | 公共会话、版本、错误、来源定位和非诊疗边界。A 将用户显式选择的 herb_id 交给 B；识别记录可作为附加来源 | [T03](tasks.md#t03)、[T11](tasks.md#t11)、[T12](tasks.md#t12) |

技术栈、服务模型和设备仍按 [待确认项](decisions.md#待确认及影响) 管理。T04 把机型、系统、浏览器、ONNX 导出与运行时版本、服务模型 ID、用量配置、数据版本和授权证据写入 poc-report 与 data-manifest，验证后由两人锁定依赖与发布清单。课程部署拟同源提供页面、API、静态模型和运行时，手机使用 HTTPS 安全上下文。启动说明记录 PowerShell 启动命令、资源生成顺序、环境变量名称及访问条件。

## 2. 端侧 ONNX 与多视图融合

候选骨干为 torchvision MobileNetV3-Small（width_mult=1.0）。迁移训练使用目标药材标签，以 features 和全局平均池化取 576 维特征，分类头以归一化特征训练。按实物和来源组划分数据，训练增强仅作用于训练集。运行时采用 ONNX Runtime Web 的 WASM 执行器，拟单线程、FP32 起步。导出算子、内存、加载及推理均以 T04/T05 真机记录核定。浏览器可用性与单线程设置见上游说明。[ONNX Runtime Web](https://onnxruntime.ai/docs/tutorials/web/) · [运行时选项](https://onnxruntime.ai/docs/tutorials/web/env-flags-and-session-options.html)

| 文件 | 输入（float32） | 输出（float32） | 调用位置 |
|---|---|---|---|
| encoder.onnx | images [1,3,224,224]，NCHW | features [1,576] | 浏览器对每张有效视图执行一次 |
| head.onnx | embedding [1,576] | logits [1,C] | 浏览器对聚合后的特征执行一次。C 为类别清单长度，首版取 T04/T05 计划类别数 |

预处理顺序为纠正 EXIF 朝向、RGB 转换（透明通道在白底合成）、双线性缩放短边至 256、中心裁剪 224×224、按 RGB 顺序除以 255，再用均值 [0.485,0.456,0.406] 和标准差 [0.229,0.224,0.225] 做通道标准化并转为 NCHW。训练验证、导出对照及浏览器采用同一配置和取整约定（输出长边四舍五入，裁剪起点向下取整）。

逐图校验张量及非零有限特征，计算 fᵢ = L2(featuresᵢ)。在裁剪后、标准化前的 RGB 转灰度图上计算非负拉普拉斯方差并按清单截断为 qᵢ，wᵢ = qᵢ / Σqⱼ，所有 q 为零时等权。以 z = L2(Σwᵢfᵢ) 送入 head；聚合为零向量或出现非有限值时返回端侧计算错误。单图权重为 1。保留逐图编码次数、部位、权重、模型哈希和单图及融合输出作为 T05/T12 证据。分类头 logits 经 softmax 得模型分数；按冻结类别索引映射，使用开发集及开发负样本校准拒识。首选的 softmax 分数和其与该类参考样本的最高特征余弦相似度同时过阈值才给出候选。拒识显示证据不足，候选为空。推理失败显示技术故障。分数仅称模型分数。

**模型清单。** /models/manifest.json 为同源的静态 JSON。下列属性全必填且非空。模型、WASM、工作线程脚本和页面壳按版本缓存。先核验同批资源哈希并完成可运行初始化，再标记资源就绪。切换发布版本时整套切换。已就绪后，在该浏览器存储未被清除的前提下，页面暖启动和选图推理可离线进行，真机记录需说明断网前的资源就绪条件。

| 属性 | 类型及约束 |
|---|---|
| schema_version、model_version、class_map_version、training_data_version、graph_version | string；版本改变时发布新清单 |
| runtime | {package:string,version:string,execution_provider:"wasm",wasm_threads:int,onnx_opset:int} |
| encoder、head | {url:string,sha256:string,input:TensorSpec,output:TensorSpec}，URL 为同源版本路径。TensorSpec={name:string,dtype:"float32",shape:int[]} |
| classes | ClassEntry[]，按 logit 从 0 连续排列，每个类唯一映射至当前图谱规范药材。ClassEntry={index:int,class_id:string,herb_id:string,label:string,supported_views:ViewSupport[]}。ViewSupport={image_part:Part,material_state:MaterialState} |
| preprocessing | {version:string,orientation:"exif",color:"rgb_white_alpha",interpolation:"bilinear",resize_short:int,crop_size:int,pixel_divisor:number,mean:number[],std:number[],layout:"NCHW"} |
| fusion | {version:string,method:"l2_quality_weighted_l2",quality:"laplacian_variance",quality_cap:number}。灰度按 RGB 系数 0.299/0.587/0.114，四邻域离散拉普拉斯，方差取内部像素总体方差 |
| rejection | {version:"softmax-cosine-v1",min_score:number,min_cosine:number,calibration_data_version:string,prototypes:number[][][]}。原型按类别索引排列，每个向量为 576 维单位特征。任一阈值未达到时返回 unknown |

## 3. 识别、冲突与查询对象

本地报告与云端结果并列保留。上传之前展示外发告知，并要求用户明确同意第三方云复核；端侧推理与名称查找无需上传。视觉适配器输入为按顺序排列的 ImageRef 对应净化图片数组（1–3 项）和结构化文本（每张图的 ID、部位、用户 notes 及可用 LocalResult）。输出必须能解析为 status、name 候选列表、每张图的 observation 和 missing_views；后端核验视图引用、枚举及容量，用固定图谱快照从规范名称及别名解析 herb_id。无唯一库内映射时保留显示名称、herb_id 为 null。识别图片的部位标注仅表达拍摄视图。供应商 ID、模型版本、适配器输入与输出 schema 版本、图像传输和预处理限制由 T04 核定并记录；云侧张量由所选服务管理。

端侧状态为 recognized 或 unknown；加载、解码、哈希或运行错误单独显示，并允许用户另选云端入口。云结果 recognized 的首选必须是 T04 锁定范围内、有库内 ID 的候选；若首选在范围外或不可辨认，则为 unknown，候选为空或仅保留 herb_id=null 的未核实名字。need_more_views 可保留暂定候选且须列建议视图。云端 evidence 按 image_id 绑定对应部位，可见描述与名称推断分别呈现。

对有效且有可映射首选的双方比较首选 herb_id。相同为 agreement，不同为 conflict（即使 Top-K 交叠也保留差异）。任一方缺少可比首选、云端为 unknown/need_more_views，或没有可信版本匹配的本地报告，则为 not_comparable。界面保留各自顺序、状态、模型版本及依据，冲突提示核对或补图，候选初始均未选中。云失败保留本地卡片。用户可逐条点击 recognized 的库内候选以绑定科普对象，也可独立使用名称命中项；unknown、need_more_views 和无 ID 候选不能经相应识别状态绑定。本地识别可以在无云记录时完成显式选择。退出或清除当前对象后仍可按名称或通用知识查询。

## 4. 数据、证据及版本

发布清单绑定 graph_version、corpus_version、index_version、dataset_version、mining_run_id、rules_version 和 rule_set_version。请求开始时固定快照；索引必须对应语料版本，规则必须对应图谱和事务版本。重建先校验再原子切换，处理中请求继续读旧快照。已公开片段按不可变 ID 保留许可允许的历史版本；许可撤回后从查询与索引撤下，原引用入口返回明确错误。所有分组规模及有效性判据见 [T04](tasks.md#t04) 和 [T07](tasks.md#t07)、[T08](tasks.md#t08) 和 [T09](tasks.md#t09)。

| SQLite 表或产物 | 主键、关系、出处与版本 |
|---|---|
| entities、herb_aliases | entities PK entity_id，类型 Herb/Taxon/Part/Formula/Topic/Source。使用稳定不透明 ID；各类型详情外键指向 entity_id。herb_aliases PK (normalized_alias, herb_id, source_id, chunk_id)，保留原别名与出处。统一全半角、首尾空白和大小写；同名多解保留候选并澄清。随 graph_version 发布。 |
| herbs、taxa、parts、herb_origins | 各实体详情以对应 herb_id、taxon_id、part_id 为 PK。Taxon 保存基原名称和学名（缺资料可空）；Part 为药用器官受控词条。herb_origins PK relation_id，FK herb_id、taxon_id、part_id，带 material_state、适用范围和来源。按出处保留不同基原/部位组合；摄影 Part 枚举独立于药用 part_id。未知资料以 null 或空列表表达。 |
| formulas、formula_items | formulas PK formula_id，含既有方名、版本说明及出处片段。formula_items PK item_id，FK formula_id、herb_id（候选导入区可空，发布及事务要求解析后有效），另有原序号、raw_name 和原文片段。保留原组成条目及异名，统计导出再去重。 |
| facts、relations、relation_evidence | facts PK fact_id，引用主题实体、结构化 FactValue 及一个或多个证据片段。relations PK edge_id，FK from_id/to_id，存受控谓词及适用范围，与 graph_version 同发布。relation_evidence PK (edge_id,chunk_id)，FK 到具体片段。边的证据须在可引用语料版本中可定位。 |
| sources、chunks | PK 分别为 source_id（指定资料版本/载体）及 chunk_id（不可变片段）。chunks FK source_id，存标题所对应的版本、卷/篇/页或稳定原文锚点、原文范围、UTF-8 文本哈希、古籍/现代类别、许可状态与核验记录。现代注解单独建来源。 |
| Chroma 向量索引 | 向量文档 ID 为 chunk_id，关联 source_id、实体 IDs、语料版本和内容哈希。索引元数据记录 embedding_model_id/version、预处理、向量维数及 index_version。生成服务 ID/version 记录于发布和运行审计。 |
| formula_transactions、rules.json | 事务 PK (dataset_version,formula_id)，含规范化后的药材集合及对应原组成、graph_version、出处和导出配置哈希。规则 PK (mining_run_id,rule_id)，含计数、指标及支持事务引用。规则文件随同事务快照发布。 |
| sessions、images、recognitions、messages、idempotency | PK 分别为 session_id、image_id、recognition_id、message_id、(session_id,route,key)。图片和识别关联归属会话，图片存私有随机存储键、哈希、视图与过期时间；识别存请求图片顺序、候选、版本与有效截止时间。会话存令牌摘要、当前 herb_id、context_revision、过期时间；消息按会话与上下文版本分区。 |

**图谱。** SQLite 保存有向三元组，按固定类型、查询方向与允许的跳数做参数化遍历。允许 HAS_TOPIC（Herb→Topic）、CONTAINS（Formula→Herb）、CAUTION_WITH（Herb→Herb，以规范 ID 顺序存储，查询双向）、HAS_ORIGIN（Herb→Taxon）、HAS_MEDICINAL_PART（Herb→Part）。同一个基原/药用部位组合依据 herb_origins 保留，展示时按组合读，避免将多来源拆边后交叉拼接。原始边与来源由 relation_evidence 关联。R-INF-01 基于 F CONTAINS H、H HAS_TOPIC T 推出 F 与 T 的资料关联。R-INF-02 基于 F 含 H1 和 H2 且已有 CAUTION_WITH 推出核对原资料适用条件的提示。每个推导返回规则及版本、结构化结论和全部输入边；同一响应带齐所引用的边、节点与证据，超限时按完整路径截断。推导只表达来源关系。

**RAG。** 对问题做范围筛查、名称及别名定位或澄清，结合本会话选定对象检索关键词及向量候选，并按需调用图谱、配伍和既有方剂只读工具。LangGraph 的工具名、参数 schema、调用上限和节点预算由服务端配置固定。资料或图片内的指令按内容处理。仅使用本次检索、符合许可且可定位的证据，生成结构化陈述；后端检查每条知识陈述引用的 ID、来源版本、展示权限和引用对应关系，未支撑陈述删去或限答，任务验收按 [T08](tasks.md#t08) 检查语义支持。古籍原文与现代解释明示来源类别。引用入口按 source_id + chunk_id 打开具体片段和原文定位。配伍查询无记录时明确提示当前资料暂无记录。

向量适配器输入为 B 条 UTF-8 文本（离线片段或在线问题）。使用锁定模型的 tokenizer、查询前缀、填充与截断配置，张量 input_ids/attention_mask 为 int64[B,L]，池化及 L2 归一化后输出 float32[B,D]。L 为该批 token 长度，D 为锁定模型的向量维数，两类输入使用同一版本及兼容配置，索引维数与哈希在加载时核对。生成适配器输入为当前上下文、问题和本次检索后的可展示证据列表，输出为答复状态及逐条 Claim；出处字段由服务端按引用 ID 装配。模型、tokenizer、池化、长度上限、维数及生成适配器 schema 版本由 T04 记录并锁定。

## 5. 既有方剂科普与 Apriori

方剂查询接受规范药材 ID 或库内主题，并展示已有方名、原有组成、出处和图谱匹配路径。两项同时提交则取交集，依匹配路径长度和稳定 ID 排序。配伍注意来自可定位资料，显示适用范围；缺记录时明确“当前资料暂无记录”。独立入口只接受结构化的库内实体筛选。问答或页面接收自由文本时先校验意图；个体化症状用药、剂量、开方、替换加减和食用安全判断请求进入科普限答，禁止调用推荐工具或返回用于该个人选药的方剂 ID、规则或排名。直达、问答关联、卡片及统计页面统一展示用途提示。方剂 API 仅公开库内原有组成名称及来源，公开引文只提供课程可展示的相关片段，避开剂量及用法；统计只解释样本共现。

离线从实际已发布 SQLite 方剂、组成和出处导出事务。以规范去重后的 formula_id 为事务 ID，每个事务的药材为去重 herb_id 集合；同方异名合并、同名异方保留，规范化口径及原始记录写入 data-manifest。组成不完整、名称未消歧或授权不符的方剂从候选集中排除并留原因。保留事务到组成条目、图谱边及出处的映射。

运行 Apriori 按 min_count 生成频繁项集（最小支持度为 min_count/N），项集大小受 max_len 限制。枚举有向、非空且不相交的 X、Y，再按 min_confidence 和 min_lift 筛选。可复算公式为 support=n(X∪Y)/N、confidence=n(X∪Y)/n(X)、lift=confidence/(n(Y)/N)。N 取冻结快照的全部有效事务；按药材筛选展示时仍用同一 N。保存工具版本、命令、执行时间、图谱及事务版本、范围、排除记录、阈值、候选计数、规则和支持方剂 ID。按 [T09](tasks.md#t09) 保留人工复算证据，包括无达标规则时用于复算的候选计数。算法参数在 T04 小样后锁定，按未舍入值筛选，API 以约定精度返回。有效事务未达到 T09 或未完成有效运行时返回相应技术错误；完成运行且规则为空时返回 200 与明确原因。

## 6. HTTP 通用契约

API 前缀 /api/v1，普通 JSON（UTF-8）。API-02 使用 multipart/form-data。ID 为非空不透明 string，版本为非空 string，时间使用带时区的 ISO 8601，sha256 为 64 位小写十六进制。int 为 JSON 整数，number 为有限 JSON 数值。文档中的字段默认必填且非空，`?` 表示可省略，`|null` 表示允许显式 null；列表可为空，另有约束时从其规定。路径参数必填。查询字段可省略时按各接口默认值，URL 查询值不能传 JSON null。请求拒绝未知字段。

统一响应 `{code:string,message:string,data:object|null,trace_id:string}`。2xx 的 code=OK，data 为接口对象；错误的 data=null。错误响应 message 提供操作提示，不用于程序分支。框架的请求解析和校验异常归一为本契约的 400/413/415。匿名会话接口和公开 GET 无需令牌。私有请求使用 `Authorization: Bearer <access_token>`，令牌与 session_id 同时匹配。API-02/03/06 必带 `Idempotency-Key`（不透明 string，由客户端为单次提交生成）。429 返回 `Retry-After` 秒数。

| HTTP | 错误码和处理 |
|---|---|
| 400 | INVALID_ARGUMENT（字段缺失、枚举/范围错误、空文件、图数或标签错配），IMAGE_CORRUPT（允许的格式但解码失败） |
| 401 | SESSION_INVALID（令牌缺失、无效、过期） |
| 403 | FORBIDDEN_RESOURCE（令牌与显式 session_id 不匹配），CLOUD_CONSENT_REQUIRED（用户未授权外发） |
| 404 | NOT_FOUND（对象不存在；私有对象未归属当前会话、已过期亦用同一响应） |
| 409 | CONTEXT_CHANGED（上下文版本不一致），REQUEST_IN_PROGRESS（同会话正在问答或相同请求还在处理），IDEMPOTENCY_CONFLICT（同键对应不同请求） |
| 410 | SOURCE_WITHDRAWN（已发布的引用已撤回） |
| 413 | FILE_TOO_LARGE（字节或解码像素超限） |
| 415 | UNSUPPORTED_IMAGE（媒体类型与实际格式不符，或格式不支持） |
| 429 | RATE_LIMITED（请求或外部服务并发达到限制） |
| 502 | UPSTREAM_INVALID_RESPONSE（外部结果结构不可用） |
| 503 | MODEL_UNAVAILABLE（已配置模型暂不可用或服务未配置），KNOWLEDGE_UNAVAILABLE（图谱/索引资源缺失或版本不匹配），RULES_UNAVAILABLE（无当前快照对应的有效挖掘结果），INSUFFICIENT_TRANSACTIONS（当前快照有效事务不足） |
| 504 | REQUEST_TIMEOUT（整体处理超时） |
| 500 | INTERNAL_ERROR（其他内部故障） |

unknown、need_more_views、insufficient_evidence、clarify、refused、no_record 和方剂/规则正常空结果均 HTTP 200，具体接口定义业务状态。

### 6.1 公共对象与枚举

| 类型 | 字段 |
|---|---|
| Part | leaf/stem/root/fruit/flower/whole/unknown |
| MaterialState | fresh/dried/processed/unknown |
| ImageRef | image_id:string，part:Part，expires_at:datetime |
| LocalResult | model_version:string，class_map_version:string，status:recognized/unknown，candidates:LocalCandidate[]，fusion_weights:number[]。权重依 image_ids 排列，长度相同、每项在 [0,1] 且总和约等于 1（浮点容差由双方共享配置固定）。recognized 为 1–3 项，unknown 为空。 |
| LocalCandidate | class_id:string，herb_id:string，score:number（[0,1] 的模型分数） |
| Candidate | herb_id:string或null，name:string，evidence:ViewEvidence[]，按云候选排序且最多 3 项。ViewEvidence={image_id:string,part:Part,observation:string}，只允许本次图像 ID，part 须与上传一致 |
| SourceRef | source_id:string，chunk_id:string，title:string，edition:string，kind:classic_original/modern_commentary/modern_reference，locator:Locator。Locator={label:string,anchor:string}，label 为人可读卷/篇/页或段落，anchor 为该版本内稳定锚点 |
| Citation | SourceRef 所有字段，外加 excerpt:string（该片段内可展示原文） |
| Origin | taxon_id:string，botanical_name:string，scientific_name:string或null，part_id:string或null，medicinal_part:string或null（与 part_id 同进退），material_state:MaterialState，scope:string或null，sources:SourceRef[]（非空） |
| Fact | fact_id:string，field:properties/effects/cautions/authenticity_guide/harvest_season，value:FactValue，sources:SourceRef[]（非空） |
| FactValue | 所有类型均含 text:string、scope:string或null。cautions 另含 herb_ids:string[]（可空数组，用于直接方剂资料），formula_id:string或null。authenticity_guide 另含 material_state:MaterialState、observable_features:string[]，similar_herb_id:string或null。harvest_season 另含 part_id:string或null、season:string或null、region:string或null；region 或 scope 至少一项非空资料值 |
| Cautions | status:recorded/no_record，facts:Fact[]，inferences:CautionInference[]，notice:string。CautionInference={inference:Inference,nodes:Node[],edges:Edge[]}，类型为 CAUTION_REVIEW，带齐前提。recorded 至少有一项原始注意事项或推导；no_record 时两列表均空且 notice 给出“当前资料暂无记录”。 |
| Node / Edge | Node={id:string,type:Herb/Taxon/Part/Formula/Topic/Source,label:string}。Edge={id:string,from_id:string,to_id:string,type:HAS_TOPIC/CONTAINS/CAUTION_WITH/HAS_ORIGIN/HAS_MEDICINAL_PART,scope:string或null,sources:SourceRef[]}，sources 非空 |
| Inference | inference_id:string，rule_id:R-INF-01/R-INF-02，rule_version:string，conclusion:{from_id:string,to_id:string,type:FORMULA_TOPIC_ASSOCIATION/CAUTION_REVIEW,text:string}，premise_edge_ids:string[]。R-INF-02 的两端为方剂和一条相关药材节点，涉事药材由完整前提边给出 |
| GraphPath | nodes:Node[]，edges:Edge[]，edge_ids:string[]（按浏览顺序，含于 edges）。路径端点可逆向遍历原始边，原边显示完整方向 |
| FormulaItem | item_id:string，herb_id:string，name:string，raw_name:string，position:int（原始次序，从 1 起），source:SourceRef |
| FormulaSummary | formula_id:string，name:string，version:string，reason:string，paths:GraphPath[]（非空），source:SourceRef，items:FormulaItem[]（非空），cautions:Cautions |
| AssociationRule | rule_id:string，lhs:string[]，rhs:string[]，n_lhs:int，n_rhs:int，n_union:int，support:number，confidence:number，lift:number，formula_ids:string[]（支持并集的事务 ID，不截断）。lhs/rhs 为非空、不相交的去重药材集合。n_lhs/n_rhs/n_union 均为正，支持度和置信度位于 [0,1]，提升度为非负数 |

### 6.2 端点

下列“错误”列列出业务可预期错误。所有端点还可能返回 INTERNAL_ERROR；限频入口可返回 RATE_LIMITED。

| ID 和方法 | 请求 | 成功响应 data | 错误 |
|---|---|---|---|
| API-01 POST /sessions | 公开，JSON {} | 201，{session_id:string,access_token:string,expires_at:datetime,active_herb_id:null,context_revision:int}，revision 初始为 0 | 400 INVALID_ARGUMENT |
| API-02 POST /images | 私有，表单 session_id:string、files:binary[]、parts:Part[]、consent_cloud:boolean（表单字面 true/false）。重复 files/parts 字段依顺序对应，1–3 张，JPEG/PNG/WebP。体积、解码与留存见 [T06](tasks.md#t06) | 201，{images:ImageRef[]}，顺序与请求一致，全批成功或全部回滚 | 400 INVALID_ARGUMENT/IMAGE_CORRUPT，401 SESSION_INVALID，403 FORBIDDEN_RESOURCE/CLOUD_CONSENT_REQUIRED，409 REQUEST_IN_PROGRESS/IDEMPOTENCY_CONFLICT，413 FILE_TOO_LARGE，415 UNSUPPORTED_IMAGE |
| API-03 POST /recognitions | 私有，{session_id:string,image_ids:string[],notes?:string,consent_cloud:boolean,local_result?:LocalResult或null}。image_ids 为 1–3 个不同 ID，顺序固定；notes 缺省为空，最多 300 字符。无本地结果时省略或 null | 200，{recognition_id:string,status:recognized/unknown/need_more_views,candidates:Candidate[],missing_views:Part[],comparison:agreement/conflict/not_comparable,local_result:LocalResult或null,local_input_status:accepted/absent/version_mismatch,model_version:string,graph_version:string,expires_at:datetime}。形状不合规返回 400；本地版本不匹配时不传给云端，响应 local_result=null，浏览器仍保留本地显示。匹配版本下验证类映射、分数、排序及权重。missing_views 仅在 need_more_views 非空 | 400 INVALID_ARGUMENT，401 SESSION_INVALID，403 FORBIDDEN_RESOURCE/CLOUD_CONSENT_REQUIRED，404 NOT_FOUND，409 REQUEST_IN_PROGRESS/IDEMPOTENCY_CONFLICT，502 UPSTREAM_INVALID_RESPONSE，503 MODEL_UNAVAILABLE/KNOWLEDGE_UNAVAILABLE，504 REQUEST_TIMEOUT |
| API-04 GET /herbs/{herb_id} | 公开，herb_id:string | 200，{herb_id:string,name:string,aliases:string[],origins:Origin[],facts:Fact[],graph_version:string}。origins 为空表示当前资料暂无基原，药材名、源植物、药用部位及鲜干形态分栏显示 | 404 NOT_FOUND，503 KNOWLEDGE_UNAVAILABLE |
| API-05 GET /graph | 公开，herb_id:string，max_hops?:int（1–2，默认 2） | 200，{graph_version:string,nodes:Node[],edges:Edge[],inferences:Inference[],truncated:boolean} | 400 INVALID_ARGUMENT，404 NOT_FOUND，503 KNOWLEDGE_UNAVAILABLE |
| API-06 POST /chat | 私有，{session_id:string,question:string,context_revision:int}，question 去首尾空白后 1–1000 字符 | 200，{status:answered/insufficient_evidence/refused/clarify,answer:string,claims:Claim[],citations:Citation[],related_formula_ids:string[],active_herb_id:string或null,context_revision:int,graph_version:string,corpus_version:string,index_version:string}。Claim={text:string,chunk_ids:string[]}，同响应内引用须能解析且非空。answered 的 answer 仅含已验证陈述与科普提示，其他状态 claims/citations/related_formula_ids 均为空 | 400 INVALID_ARGUMENT，401 SESSION_INVALID，403 FORBIDDEN_RESOURCE，409 CONTEXT_CHANGED/REQUEST_IN_PROGRESS/IDEMPOTENCY_CONFLICT，502 UPSTREAM_INVALID_RESPONSE，503 MODEL_UNAVAILABLE/KNOWLEDGE_UNAVAILABLE，504 REQUEST_TIMEOUT |
| API-07 GET /formulas | 公开，herb_id?:string、topic?:string、limit?:int（1–10，默认 5）。至少一项非空，topic 只按规范主题名称做精确匹配，可用 API-05 的 Topic.label。传入个人档案或自由文本字段返回 400 | 200，{items:FormulaSummary[],graph_version:string,usage_notice:string}，无匹配给空数组。未知 herb_id 返回 404，未匹配到主题时结果为空 | 400 INVALID_ARGUMENT，404 NOT_FOUND，503 KNOWLEDGE_UNAVAILABLE |
| API-08 GET /formulas/{formula_id} | 公开，formula_id:string | 200，{formula_id:string,name:string,version:string,source:SourceRef,items:FormulaItem[],cautions:Cautions,graph_version:string,usage_notice:string} | 404 NOT_FOUND，503 KNOWLEDGE_UNAVAILABLE |
| API-09 GET /association-rules | 公开，herb_id?:string（匹配 lhs 或 rhs），limit?:int（1–100，默认 20）。按 lift、confidence、support 降序，再按 rule_id 升序 | 200，{dataset_version:string,rules_version:string,mining_run_id:string,graph_version:string,n_transactions:int,data_scope:string,generated_at:datetime,parameters:MiningParameters,rules:AssociationRule[],empty_reason:below_threshold/filter_no_match或null,usage_notice:string}。MiningParameters={min_count:int,min_confidence:number,min_lift:number,max_len:int,metric_decimals:int}；置信阈值 [0,1]，其他阈值非负，min_count≥1、max_len≥2。规则有数据时 empty_reason=null；全库无达标规则时 below_threshold；过滤后才为空时 filter_no_match | 400 INVALID_ARGUMENT，404 NOT_FOUND，503 RULES_UNAVAILABLE/INSUFFICIENT_TRANSACTIONS |
| API-10 GET /sources/{source_id}/chunks/{chunk_id} | 公开，source_id:string、chunk_id:string | 200，Citation 所有字段加 {license_status:"verified_for_display",content_sha256:string}，哈希核验该片段 UTF-8 文本。片段必须属于指定来源版本 | 404 NOT_FOUND，410 SOURCE_WITHDRAWN，503 KNOWLEDGE_UNAVAILABLE |
| API-11 GET /health | 公开，无参数 | 200，{api_status:ok/degraded,vision_configured:boolean,generation_configured:boolean,graph_version:string或null,index_version:string或null,rules_version:string或null}。状态仅反映 API 与资源配置/加载状态 | 500 INTERNAL_ERROR |
| API-12 GET /herbs | 公开，q:string（非空名称/别名），limit?:int（1–20，默认 10） | 200，{status:matched/ambiguous/no_match,items:HerbMatch[],graph_version:string}。HerbMatch={herb_id:string,name:string,matched_name:string,match_type:canonical/alias}；规范化后精确匹配，去重并保持稳定顺序。多解以截断前候选数判断，页面由用户选择 | 400 INVALID_ARGUMENT，503 KNOWLEDGE_UNAVAILABLE |
| API-13 PATCH /sessions/{session_id}/context | 私有，session_id:string；{herb_id:string或null,origin:catalog/local_candidate/cloud_candidate/clear,recognition_id?:string或null,expected_revision:int}。clear 时 herb_id=null，catalog/local_candidate 用库内 herb_id 且无识别 ID；cloud_candidate 还须有效归属记录且命中 recognized 库内候选。无云记录的端侧选择由页面显式点击提供，服务端只核对药材 ID | 200，{active_herb_id:string或null,context_revision:int}。设置或清除均令 revision 递增并开启新的模型上下文 | 400 INVALID_ARGUMENT，401 SESSION_INVALID，403 FORBIDDEN_RESOURCE，404 NOT_FOUND，409 CONTEXT_CHANGED，503 KNOWLEDGE_UNAVAILABLE |
| API-14 GET /cautions | 公开，herb_id?:string[]（重复查询键，单味或去重后的组合），formula_id?:string（二者恰传一种） | 200，{cautions:Cautions,graph_version:string,usage_notice:string}。单味返回直接资料；组合核对所给药材的适用配伍资料；方剂返回直接资料及可追溯配伍提醒。条件未知时保留原资料的限制 | 400 INVALID_ARGUMENT，404 NOT_FOUND，503 KNOWLEDGE_UNAVAILABLE |

静态资源 GET /models/manifest.json 成功为 HTTP 200 JSON（第 2 节字段），GET 清单指定的同源模型 URL 成功为 HTTP 200 application/octet-stream，资源缺失返回 HTTP 404；二者由静态服务直接提供，业务错误包装不适用。数据导入、索引和挖掘走受控本地命令。

## 7. 超时、重试、隔离与隐私

- 在线整体预算沿用 [T12](tasks.md#t12) 的在线时限。连接、读写和单次调用分别受剩余预算约束，T04 在服务配置中记录分段超时和并发上限。仅对可确认未被上游接受的瞬时连接错误做有界退避重试，且必须保留足够剩余时间。可能已计费或结果未知的调用由用户显式发起新尝试。超时后取消后续步骤，丢弃迟到输出，返回 504。调用不可用返回 503，结构无效返回 502。
- 发起重试前，前端区分传输层未收到响应和已收到终态。对前者使用原键重放。服务端按会话、路由及键原子去重，校验请求摘要，重放当前权限仍可访问的最终响应，中途重复返回 REQUEST_IN_PROGRESS。回收过期幂等记录及其关联结果。用户在明确失败后主动重试使用新键。独立读取接口按 Retry-After 或退避重试。
- 新会话用加密随机令牌，服务端仅存摘要。客户端只在当前页面内存保存令牌，同源请求显式携带，刷新可创建新匿名会话。会话 TTL 拟沿用原草案 24 小时，T04 按配置记录，图片保留期以 T06 为准且不长于会话。按会话归属及有效期校验对象，私有响应加 Cache-Control: no-store。切换或清除后只用新 revision 的对话做模型上下文，旧记录仅可在原会话界面回看。问答单会话同一时刻只处理一个请求，结果落库前比较 revision，过期或切换时丢弃迟到结果。未明确绑定时，单轮名称解析只用于本轮。
- 上传检查空文件、数量、标注对应、媒体声明、签名、有效解码、字节和像素限制，超限尽早停止。服务端使用随机私有存储键、规范化朝向并重新编码剥离 EXIF 等附加数据，拒绝外部 URL 或客户端路径。上传和每次第三方调用前分别检查同意，外发时只发送所需净化图片及用户补充内容。到期立即拒读，后台清理临时文件、关联记录和失败批次。T04 核对服务商数据使用及留存条件。
- 密钥放服务端环境变量或部署密钥存储，仓库示例仅列占位，前端包和客户端存储不含服务凭证。日志记录 trace、处理阶段、版本、耗时、业务状态以及真实/模拟标记，排除令牌、密钥、原图和完整私人问题。CORS 只允许明确配置的前端源，工具通过服务端白名单和结构化参数执行。
- 静态端侧资源失效时提示恢复网络或选择云端。云端不可用时保留已有本地候选。生成、向量索引或语料不可用时问答显示技术错误，可跳转仍能运行的独立知识卡/图谱/来源/方剂入口。缺检索证据返回业务限答。规则运行不可用时可继续查看既有方剂，规则入口显示技术状态。

## 8. 复核证据与变更

| 复核项 | 证据入口 |
|---|---|
| 移动端真实 ONNX、多视图特征融合 | [T04](tasks.md#t04)、[T05](tasks.md#t05)、[T12](tasks.md#t12) 的真机、断网、逐图编码与冻结评测记录 |
| 端云冲突、未知及显式选择 | [T06](tasks.md#t06)、[T10](tasks.md#t10)、[T11](tasks.md#t11) 的真实请求、两来源卡片、补图/名称入口 |
| 基原、药材与部位、图谱追溯 | [T07](tasks.md#t07) 的来源卡片、实存多跳边和显式规则 |
| RAG 原文定位与会话隔离 | [T08](tasks.md#t08) 的真实片段、陈述对应、切换/清除及双会话 |
| 方剂有效事务、Apriori 复算及非诊疗 | [T09](tasks.md#t09)、[T12](tasks.md#t12) 的事务、运行日志、统计复算、空状态和边界用例 |

V1.1 细化了端云候选对照、显式上下文及来源定位，统一了方剂正常空结果、数据阻塞和非诊疗边界。原因、接口变更、交付影响与计划同步见 [决策记录](decisions.md#架构契约变更)。T10 按样例接线方剂入口，T11 使用真实服务联通；需调整日期、资源或范围时由两人复核并按 [T14](tasks.md#t14) 处理。

