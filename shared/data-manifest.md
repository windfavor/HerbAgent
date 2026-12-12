# T04 数据来源清单

核验日期为 2026-12-12。首批快照为 `graph_t07_poc_v1`，只有一味药材、一种列名基原、一项性味与归经事实和两条短证据片段。种子文件为 `data/graph/mint.sql`。

| 来源 ID | 发布者与版本 | 位置 | 授权及本轮用途 |
|---|---|---|---|
| `tw_thp4_2021` | 衛生福利部中醫藥司，《臺灣中藥典》第四版，2021 年电子书（0929） | 纸本第 411 页「薄荷」基原段（PDF 第 571 页），第 412 页「性味與歸經」（PDF 第 572 页） | 官方公告链接的附件。按官网「政府網站資料開放宣告」所列政府資料開放授權條款-第 1 版，使用时注明出处。本轮仅保存两条短文字片段和提炼后的结构化事实，用于本地检索和知识卡展示。 |

- [官方公告及附件](https://dep.mohw.gov.tw/DOCMAP/fp-759-63293-108.html)
- [官方 PDF 的薄荷个论](https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=571)
- [同版 PDF 镜像，薄荷个论第 411–412 页](https://chinese-medicine.com.tw/wp-content/uploads/2022/01/%E8%87%BA%E7%81%A3%E4%B8%AD%E8%97%A5%E5%85%B8%E7%AC%AC%E5%9B%9B%E7%89%88-%E9%9B%BB%E5%AD%90%E6%9B%B80929.pdf#page=571)
- [卫生福利部政府网站资料开放声明](https://www.mohw.gov.tw/www/cp-81-155-1.html)

核对了官方公告、官方索引和镜像对应正文。当前测试机直连官方公告和 PDF 下载地址超时，页面保留官方 PDF 页码链接。上面的同版镜像用于备用核对。来源为该版臺灣中藥典，卡片按该版范围展示，只列出条目明确列名的基原，保留原条目也涵盖同属近缘植物的备注。

`chunks` 保留版次出处、页码定位、原文短片段、UTF-8 SHA-256 和展示状态。本轮未采集药典全文、图片或第三方注解，未将片段送出本机，训练和模型外发权限后续另行核对。两个联调 ID 继续可用，返回的 ID 为 `demo_mint`，正式跨线 ID 仍待双方确认。

## 《傷寒論》方剂与语料小样

本轮扩展后的知识快照为 `graph_t04_poc_v2`。古籍来源 ID 为 `shanghanlun_wikisource_2607901`，依据中文维基文库《傷寒論》固定修订 2607901（2025-10-18，卷二、三）。网页有校订不足标记，因此仅入库逐条核实的短片段和方药组成，不将转录认作已校勘定本，也不声明特定古刻底本。

| 方剂 ID | 古籍原方位置 | 按该固定修订顺序记录的药味 |
|---|---|---|
| `formula_guizhi_tang` | 卷二，辨太陽病脈證並治（上）第五，「桂枝湯方」 | 桂枝、芍药、炙甘草、生姜、大枣 |
| `formula_gegen_tang` | 卷三，辨太陽病脈證並治（中）第六，「葛根湯方」 | 葛根、麻黄、桂枝、生姜、炙甘草、芍药、大枣 |
| `formula_mahuang_tang` | 卷三，辨太陽病脈證並治（中）第六，「麻黃湯方」 | 麻黄、桂枝、炙甘草、杏仁 |

方剂药味另对照香港浸会大学的桂枝汤、麻黄汤条目与卫生福利部中医药司的葛根汤条目。现代葛根汤条目使用「白芍」，本批沿用固定古籍修订中的「芍藥」，没有把二者自动归并。归一化采用 `shared/herb-ids.json` 中的药材 ID，保留组成次序、原写法和来源片段，炙甘草与未经标注为炙的甘草分别建模。事务按方剂 ID 汇总，同一方内相同 ID 只计一次。录入范围为药味名称及古籍短片段。

五条古籍片段取自上述三处方条及卷二同节「太陽之為病」「傷寒二三日」两处。每条记录都带固定修订、卷次、条目位置、文本定位和 UTF-8 哈希。维基文库固定修订把古籍原作为公有领域标注。对站点的文字转录保留来源和修订归属，遵照其署名—相同方式共享条款。校对用的现代数据库只提供链接，本库没有收录其页面内容或图片。

- [《傷寒論》固定修订与许可标注](https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96)
- [维基媒体使用条款](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use)
- [桂枝汤校对资料](https://sys01.lib.hkbu.edu.hk/cmed/cmfid/detail.php?id=F00002)
- [麻黄汤校对资料](https://sys01.lib.hkbu.edu.hk/cmed/cmfid/detail.php?id=F00001)
- [葛根汤校对资料](https://dep.mohw.gov.tw/DOCMAP/cp-866-5548-108.html)

[共享药材 ID 清单](herb-ids.json) 待 A/B 共审。首批含 1 条既有薄荷卡 ID、8 条本批方剂药味 ID 和 1 条未入库的陈皮候选。金银花已补为 A 线识别小样，使用 `herb_jinyinhua`，待知识库收录。没有预设模型类别编号，也没有将候选清单写成训练标签或已验收的识别范围。后续共同确认基原、药用部位、可拍部位、鲜干形态、图片许可和模型映射。

## T04 扩充快照

`graph_t04_poc_v3` 汇总 30 首去重既有方剂、29 个药材实体、146 条原方组成。新增 27 首方剂、20 个药材实体以及 150 条可独立定位的古籍正文。数据库另保留 27 个方题证据锚点和此前的 7 条片段。可展示索引合计 184 条，其中古籍 182 条、现代参考 2 条。150 条新增正文单独达到数量门槛。

| 产物 | 版本与逐条定位 | 许可与使用范围 |
|---|---|---|
| [新增方剂和古籍正文](../data/graph/shanghanlun-expanded.json) | 《傷寒論》宋本校本的中文维基文库固定修订 2607901。取自 `adichoUNI/classic-reading` 快照 `b905cffa8d1e42acd14a91678d119f95acd2c0eb`。每条记录附章名和固定提交原始转录行，方剂附方题及组成行。 | 古籍原文标示为公有领域。按中文维基文库转录 CC BY-SA 4.0 保留出处、修订和署名，本批选录/整理文本沿用相同许可。允许依许可用于检索及带署名展示。本轮实际用于本机检索和展示，未用来训练，未向外部模型发送文本。A 线图片许可另核。 |
| [BGE/Chroma 查询证据](../data/graph/t04-vector-results.json) | BAAI 中文 BGE 模型的 Xenova ONNX Int8 导出，固定修订 `75c43b069aac4d136ba6bc1122f995fedcfd2781`。产物内有权重、分词器和语料哈希及每条命中的来源。 | BAAI 模型卡标为 MIT。仅本机执行 ONNX 编码和 Chroma 查询，模型权重和索引是本地运行产物。 |

Wikisource 固定修订网页在本机直连超时。通过可访问的 GitHub 固定提交取得未混入注本的宋本原始转录及对应 TSV。核对了原始转录 SHA-256 `a40c9ca6669e7eb4729ad17fa35455fcaefe0e49d7281be2d3efeac827f479c3` 和条文 TSV SHA-256 `ccf5001129a38ae65ff25909d1a106842f28d3f5bc3c175a53f716913ec937d8`。逐条验证选录正文与所指原文行一致，并将 27 首新增方剂的组成行去除数量和附注后，与药味顺序逐项核对。源转录注明方条未完成专家校订，本批证据定位于这一版，读者可以复查原文及版本异文。只保存药味及炮制身份映射，计数和统计解释限制在本样本范围。

旧有 8 个方剂药材 ID 延用。新增 20 个药材实体仅表示原方组成所需名称，其现代基原及知识字段有待后续核验。共享识别候选清单保持待 A/B 确认，未从方剂组成自动填充模型类别。

- [中文维基文库固定修订](https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96) · [镜像来源及许可说明](https://github.com/adichoUNI/classic-reading/blob/b905cffa8d1e42acd14a91678d119f95acd2c0eb/README.md) · [固定原始转录](https://github.com/adichoUNI/classic-reading/blob/b905cffa8d1e42acd14a91678d119f95acd2c0eb/raw/wikisource/shanghan_songben.wiki)
- [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [BAAI 模型卡](https://huggingface.co/BAAI/bge-small-zh-v1.5) · [ONNX 固定导出](https://huggingface.co/Xenova/bge-small-zh-v1.5/commit/75c43b069aac4d136ba6bc1122f995fedcfd2781)

## T07 来源增补

`graph_t07_v1` 沿用 `tw_thp4_2021` 的发布版本和卫生福利部政府网站资料开放声明。新增 6 个短片段，共 190 个可展示片段。下列页码为纸本印刷页，括号内为 PDF 浏览器页号。公开展示限条目名、短引文和结构化科普字段。

| 增补资料 | 出处 | 导入内容及范围 |
|---|---|---|
| 桂枝 | 《臺灣中藥典》第四版，第 241–242 页（PDF 401–402） | 拉丁药材名、肉桂基原、干燥嫩枝、一般性状、性味归经及传统功能。性状仅适用于干燥原药材。 |
| 薄荷 | 同版第 411–412 页（PDF 571–572） | 拉丁药材名及传统功能，保留已有薄荷基原和适用范围。 |
| 细辛 | 同版第 304 页（PDF 464） | 单味注意资料，条件为单独使用。该事实只用于单味资料。 |

另外从 T04 已许可的原方组成中显式挑选了有出处的繁体药名和「甘草（炙）」写法作名称匹配。正式识别类别清单和跨线命名未变更。采集季节及组合配伍关系待有适用范围清楚的可引用资料后再入库。

- [官方药典公告及附件](https://dep.mohw.gov.tw/DOCMAP/fp-759-63293-108.html) · [政府网站资料开放声明](https://www.mohw.gov.tw/www/cp-81-155-1.html)
- [同版镜像·桂枝个论](https://chinese-medicine.com.tw/wp-content/uploads/2022/01/%E8%87%BA%E7%81%A3%E4%B8%AD%E8%97%A5%E5%85%B8%E7%AC%AC%E5%9B%9B%E7%89%88-%E9%9B%BB%E5%AD%90%E6%9B%B80929.pdf#page=401) · [同版镜像·细辛注意事项](https://chinese-medicine.com.tw/wp-content/uploads/2022/01/%E8%87%BA%E7%81%A3%E4%B8%AD%E8%97%A5%E5%85%B8%E7%AC%AC%E5%9B%9B%E7%89%88-%E9%9B%BB%E5%AD%90%E6%9B%B80929.pdf#page=464)

## T04 A 线识别小样

本地样本在仓库旁的 `test_pics/`，共 5 张植物照片和 1 张用于范围外测试的流程图。下表按本地文件名匹配来源页，许可栏记录已核对的信息。云端测试前需核对所选照片的署名、许可条件及模型服务的数据使用方式。

| 本地文件 | 样本标签 | 拍摄部位或用途 | 作者及来源页许可 |
|---|---|---|---|
| `Mentha_canadensis_15-p.bot-mentha.cana-02.jpg` | 薄荷 · `demo_mint` | 部位待核 | [Wikimedia Commons 来源页](https://commons.wikimedia.org/wiki/File:Mentha_canadensis_15-p.bot-mentha.cana-02.jpg)，作者及许可待逐页核对 |
| `Mentha_canadensis_15-p.bot-mentha.cana-03.jpg` | 薄荷 · `demo_mint` | 叶 | Gilles Ayotte，[CC BY-SA 4.0 来源页](https://commons.wikimedia.org/wiki/File:Mentha_canadensis_15-p.bot-mentha.cana-03.jpg) |
| `1280px-Japanese_honeysuckle_(3151892929).jpg` | 金银花 · `herb_jinyinhua` | 金银花照片，部位待按原图标注 | John Tann，[CC BY 2.0 来源页](https://commons.wikimedia.org/wiki/File:Japanese_honeysuckle_(3151892929).jpg) |
| `3840px-Japanese_honeysuckle_(25537257552).jpg` | 金银花 · `herb_jinyinhua` | 金银花照片，部位待按原图标注 | Melissa McMasters，[CC BY 2.0 来源页](https://commons.wikimedia.org/wiki/File:Japanese_honeysuckle_(25537257552).jpg) |
| `1280px-2019-05-23_13_53_08_Japanese_Honeysuckle_flowers_…Virginia.jpg` | 金银花 · `herb_jinyinhua` | 花 | [Wikimedia Commons 来源页](https://commons.wikimedia.org/wiki/File:2019-05-23_13_53_08_Japanese_Honeysuckle_flowers_along_Old_Dairy_Road_in_the_Franklin_Farm_section_of_Oak_Hill%2C_Fairfax_County%2C_Virginia.jpg)，作者及许可待逐页核对 |
| `mermaid-diagram.png` | 范围外 | 本地回归用流程图 | 本地文件，来源及外发许可待核 |

两张薄荷照片的编号属于同一素材系列，暂按同一组管理。三张金银花照片分别保留来源记录，尚无同一实物的多视角证据。此批样本用于上传和协议小样，后续需补有分组证据的训练与独立测试照片。
