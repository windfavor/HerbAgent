-- Ten shared card IDs. Canonical spellings use the existing name evidence table.
INSERT INTO herbs VALUES
('herb_jinyinhua', '金银花')
ON CONFLICT DO NOTHING;
INSERT INTO sources VALUES
('sh_mizhigancao_reference', '蜜炙甘草（甘草）配方颗粒', '上海药监局公开 PDF，条目第 1 页', 'modern_reference', '上海市药品监督管理局', 'https://yjj.sh.gov.cn/cmsres/96/96348435f6e946a69cc849c7c2795437/e0086ffe5a737ae8ecdacd0fdbdd2f7c.pdf#page=173', '仅收录事实摘要与出处链接', 'https://yjj.sh.gov.cn/cmsres/96/96348435f6e946a69cc849c7c2795437/e0086ffe5a737ae8ecdacd0fdbdd2f7c.pdf#page=173', '2026-12-16'),
('nmg_harvest_2024', '采收时间是如何影响中药材质量的？', '2024-02-22 公开网页', 'modern_reference', '内蒙古自治区农牧厅', 'https://nmt.nmg.gov.cn/yw/syjs/zzy/202402/t20240222_2470361.html', '仅收录事实摘要与出处链接', 'https://nmt.nmg.gov.cn/yw/syjs/zzy/202402/t20240222_2470361.html', '2026-12-16'),
('hn_mahuang_harvest', '麻黄草人工栽培管理技术', '湖南省林业局公开网页', 'modern_reference', '湖南省林业局', 'https://lyj.hunan.gov.cn/tslm_71206/lykp/syjs/201512/t20151227_2609389.html', '仅收录事实摘要与出处链接', 'https://lyj.hunan.gov.cn/tslm_71206/lykp/syjs/201512/t20151227_2609389.html', '2026-12-16')
ON CONFLICT DO NOTHING;
WITH reviewed(chunk_id, source_id, label, anchor, excerpt) AS (VALUES
('thp4_mint_411_shape', 'tw_thp4_2021', '第 411 页「薄荷 · 一般性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=571', '葉對生，捲曲皺縮'),
('thp4_jinyinhua_185_origin', 'tw_thp4_2021', '第 185 页「金銀花 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=345', '乾燥花蕾或帶初開的花'),
('thp4_jinyinhua_185_186_properties', 'tw_thp4_2021', '第 185–186 页「金銀花 · 性味與歸經」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=345', '甘，寒。歸肺、胃經。'),
('thp4_shengjiang_413_origin', 'tw_thp4_2021', '第 413 页「生薑 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=573', '新鮮根莖'),
('thp4_shengjiang_414_properties', 'tw_thp4_2021', '第 414 页「生薑 · 性味與歸經」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=574', '辛，溫。歸肺、脾、胃經。'),
('thp4_dazao_12_origin', 'tw_thp4_2021', '第 12 页「大棗 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=172', '乾燥成熟果實'),
('thp4_dazao_12_13_properties', 'tw_thp4_2021', '第 12–13 页「大棗 · 性味與歸經」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=172', '甘，溫。歸脾、胃經。'),
('thp4_gegen_358_origin', 'tw_thp4_2021', '第 358 页「葛根 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=518', '橫切片可見同心性環層'),
('thp4_gegen_359_properties', 'tw_thp4_2021', '第 359 页「葛根 · 性味與歸經」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=519', '甘、辛，涼。歸脾、胃經。'),
('thp4_mahuang_320_origin', 'tw_thp4_2021', '第 320 页「麻黃 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=480', '乾燥草質莖'),
('thp4_mahuang_321_properties', 'tw_thp4_2021', '第 321 页「麻黃 · 性味與歸經」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=481', '辛、微苦，溫。歸肺、膀胱經。'),
('thp4_baishao_95_reference', 'tw_thp4_2021', '第 95 页「白芍 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=255', '去皮乾燥根'),
('thp4_chishao_158_reference', 'tw_thp4_2021', '第 158 页「赤芍 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=318', '之乾燥根'),
('thp4_kuxingren_224_reference', 'tw_thp4_2021', '第 224 页「苦杏仁 · 基原及性状」', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=384', '乾燥成熟種子'),
('sh_mizhigancao_source_173', 'sh_mizhigancao_reference', 'PDF 第 173 页 · 来源与制法（摘要）', 'https://yjj.sh.gov.cn/cmsres/96/96348435f6e946a69cc849c7c2795437/e0086ffe5a737ae8ecdacd0fdbdd2f7c.pdf#page=173', '该配方颗粒以甘草的干燥根及根茎制成的蜜炙饮片为原料。'),
('nmg_jinyinhua_stage', 'nmg_harvest_2024', '生长发育阶段段落 · 金银花（摘要）', 'https://nmt.nmg.gov.cn/yw/syjs/zzy/202402/t20240222_2470361.html', '资料以金银花说明花类药材的花蕾阶段值得关注。'),
('hn_mahuang_oct_nov', 'hn_mahuang_harvest', '第 3.1 节 · 采收期（摘要）', 'https://lyj.hunan.gov.cn/tslm_71206/lykp/syjs/201512/t20151227_2609389.html', '文中的人工栽培样例以 10 至 11 月为通常采收期。')
)
INSERT INTO chunks SELECT chunk_id, source_id, label, anchor, excerpt, sha256(excerpt), 'verified_for_display'
FROM reviewed WHERE true ON CONFLICT (chunk_id) DO NOTHING;
INSERT INTO taxa VALUES
('lonicera_japonica', '忍冬', 'Lonicera japonica Thunb.'),
('zingiber_officinale', '姜', 'Zingiber officinale Roscoe'),
('ziziphus_jujuba', '枣', 'Ziziphus jujuba Mill.'),
('pueraria_lobata', '野葛', 'Pueraria montana (Lour.) Merr. var. lobata (Willd.) Maesen & S.M.Almeida ex Sanjappa & Predeep'),
('ephedra_sinica', '草麻黄', 'Ephedra sinica Stapf'),
('ephedra_intermedia', '中麻黄', 'Ephedra intermedia Schrenk & C.A.Mey.'),
('ephedra_equisetina', '木贼麻黄', 'Ephedra equisetina Bunge'),
('paeonia_lactiflora', '芍药', 'Paeonia lactiflora Pall.'),
('paeonia_veitchii', '川赤芍', 'Paeonia veitchii Lynch'),
('prunus_ansu', '山杏', 'Prunus armeniaca L. var. ansu Maxim.'),
('prunus_sibirica', '西伯利亚杏', 'Prunus sibirica L.'),
('prunus_mandshurica', '东北杏', 'Prunus mandshurica (Maxim.) Koehne'),
('prunus_armeniaca', '杏', 'Prunus armeniaca L.'),
('glycyrrhiza_uralensis', '甘草', 'Glycyrrhiza uralensis Fisch.')
ON CONFLICT DO NOTHING;
INSERT INTO parts VALUES
('flower_bud_initial', '花蕾或带初开的花'),
('rhizome', '根茎'),
('mature_fruit', '成熟果实'),
('root', '根'),
('herbaceous_stem', '草质茎'),
('mature_seed', '成熟种子'),
('root_rhizome', '根及根茎')
ON CONFLICT DO NOTHING;
INSERT INTO herb_origins VALUES
('card_herb_jinyinhua_thp4_jinyinhua_185_origin_lonicera_japonica', 'herb_jinyinhua', 'lonicera_japonica', 'flower_bud_initial', 'dried', '《臺灣中藥典》第四版（2021）个论', 'thp4_jinyinhua_185_origin'),
('card_herb_shengjiang_thp4_shengjiang_413_origin_zingiber_officinale', 'herb_shengjiang', 'zingiber_officinale', 'rhizome', 'fresh', '《臺灣中藥典》第四版（2021）个论', 'thp4_shengjiang_413_origin'),
('card_herb_dazao_thp4_dazao_12_origin_ziziphus_jujuba', 'herb_dazao', 'ziziphus_jujuba', 'mature_fruit', 'dried', '《臺灣中藥典》第四版（2021）个论', 'thp4_dazao_12_origin'),
('card_herb_gegen_thp4_gegen_358_origin_pueraria_lobata', 'herb_gegen', 'pueraria_lobata', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论的葛根，粉葛在该版另立个论。', 'thp4_gegen_358_origin'),
('card_herb_mahuang_thp4_mahuang_320_origin_ephedra_sinica', 'herb_mahuang', 'ephedra_sinica', 'herbaceous_stem', 'dried', '《臺灣中藥典》第四版（2021）个论', 'thp4_mahuang_320_origin'),
('card_herb_mahuang_thp4_mahuang_320_origin_ephedra_intermedia', 'herb_mahuang', 'ephedra_intermedia', 'herbaceous_stem', 'dried', '《臺灣中藥典》第四版（2021）个论', 'thp4_mahuang_320_origin'),
('card_herb_mahuang_thp4_mahuang_320_origin_ephedra_equisetina', 'herb_mahuang', 'ephedra_equisetina', 'herbaceous_stem', 'dried', '《臺灣中藥典》第四版（2021）个论', 'thp4_mahuang_320_origin'),
('card_herb_shaoyao_thp4_baishao_95_reference_paeonia_lactiflora', 'herb_shaoyao', 'paeonia_lactiflora', 'root', 'dried', '现代白芍个论对照：药用根去皮。古籍药味「芍药」的白芍或赤芍归属暂无资料。', 'thp4_baishao_95_reference'),
('card_herb_shaoyao_thp4_chishao_158_reference_paeonia_lactiflora', 'herb_shaoyao', 'paeonia_lactiflora', 'root', 'dried', '现代赤芍个论对照。古籍药味「芍药」的白芍或赤芍归属暂无资料。', 'thp4_chishao_158_reference'),
('card_herb_shaoyao_thp4_chishao_158_reference_paeonia_veitchii', 'herb_shaoyao', 'paeonia_veitchii', 'root', 'dried', '现代赤芍个论对照。古籍药味「芍药」的白芍或赤芍归属暂无资料。', 'thp4_chishao_158_reference'),
('card_herb_xingren_thp4_kuxingren_224_reference_prunus_ansu', 'herb_xingren', 'prunus_ansu', 'mature_seed', 'dried', '现代苦杏仁个论对照。古籍药味「杏仁」对应的现代品种暂无资料。', 'thp4_kuxingren_224_reference'),
('card_herb_xingren_thp4_kuxingren_224_reference_prunus_sibirica', 'herb_xingren', 'prunus_sibirica', 'mature_seed', 'dried', '现代苦杏仁个论对照。古籍药味「杏仁」对应的现代品种暂无资料。', 'thp4_kuxingren_224_reference'),
('card_herb_xingren_thp4_kuxingren_224_reference_prunus_mandshurica', 'herb_xingren', 'prunus_mandshurica', 'mature_seed', 'dried', '现代苦杏仁个论对照。古籍药味「杏仁」对应的现代品种暂无资料。', 'thp4_kuxingren_224_reference'),
('card_herb_xingren_thp4_kuxingren_224_reference_prunus_armeniaca', 'herb_xingren', 'prunus_armeniaca', 'mature_seed', 'dried', '现代苦杏仁个论对照。古籍药味「杏仁」对应的现代品种暂无资料。', 'thp4_kuxingren_224_reference'),
('card_herb_zhigancao_sh_mizhigancao_source_173_glycyrrhiza_uralensis', 'herb_zhigancao', 'glycyrrhiza_uralensis', 'root_rhizome', 'processed', '上海公开条目仅覆盖以甘草这一基原制得的蜜炙饮片原料。古籍「甘草（炙）」的具体基原和炮制条件暂无资料。', 'sh_mizhigancao_source_173')
ON CONFLICT DO NOTHING;
INSERT INTO facts VALUES
('card_demo_mint_shape', 'demo_mint', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["叶对生，干燥后可皱缩","叶面可见茸毛和凹点状腺点"],"material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，仅供对应形态对照"}'),
('card_herb_jinyinhua_shape', 'herb_jinyinhua', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["花蕾细长略弯，上部较粗","表面淡黄到黄棕，可见毛"],"material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，仅供对应形态对照"}'),
('card_herb_jinyinhua_properties', 'herb_jinyinhua', 'properties', '{"text":"味甘、性寒，归肺、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味和归经记载"}'),
('card_herb_shengjiang_shape', 'herb_shengjiang', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["鲜根茎呈略扁的不规则块，带指状分枝","表面黄褐或灰棕，有环节"],"material_state":"fresh","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，仅供对应形态对照"}'),
('card_herb_shengjiang_properties', 'herb_shengjiang', 'properties', '{"text":"味辛、性温，归肺、脾、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味和归经记载"}'),
('card_herb_dazao_shape', 'herb_dazao', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["果实椭圆或近球形，果皮暗红或紫红，多皱纹","果核坚硬，两端尖"],"material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，仅供对应形态对照"}'),
('card_herb_dazao_properties', 'herb_dazao', 'properties', '{"text":"味甘、性温，归脾、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味和归经记载"}'),
('card_herb_gegen_shape', 'herb_gegen', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["常见斜切或纵切块片","切面黄白，粗糙且纤维明显，横切可有同心环"],"material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，仅供对应形态对照"}'),
('card_herb_gegen_properties', 'herb_gegen', 'properties', '{"text":"味甘、辛，性凉，归脾、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味和归经记载"}'),
('card_herb_mahuang_shape', 'herb_mahuang', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["草麻黄的茎细长，有纵棱，节明显","草麻黄节上可见膜质鳞叶"],"material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状，此处仅列草麻黄的干燥草质茎"}'),
('card_herb_mahuang_properties', 'herb_mahuang', 'properties', '{"text":"味辛、微苦，性温，归肺、膀胱经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味和归经记载"}'),
('card_herb_xingren_reference_shape', 'herb_xingren', 'authenticity_guide', '{"text":"条目记录的外观特征。","observable_features":["种子扁而呈心形，两侧不对称","棕色至暗棕色种皮有不规则皱纹"],"material_state":"dried","scope":"现代苦杏仁个论对照，仅用于该药典所列干燥成熟种子。"}'),
('card_herb_jinyinhua_harvest', 'herb_jinyinhua', 'harvest_season', '{"text":"资料说明花蕾阶段是采收评估重点。","season":"花蕾期","part_id":"flower_bud_initial","scope":"农牧厅网页的物候说明；未给采收月份和产区窗口"}'),
('card_herb_mahuang_harvest', 'herb_mahuang', 'harvest_season', '{"text":"人工栽培资料记载通常在 10 至 11 月采收。","season":"10–11 月","part_id":"herbaceous_stem","scope":"限该网页所述人工栽培样例，其他产区与三种基原的适用性暂无资料"}')
ON CONFLICT DO NOTHING;
INSERT INTO fact_evidence VALUES
('card_demo_mint_shape', 'thp4_mint_411_shape'),
('card_herb_jinyinhua_shape', 'thp4_jinyinhua_185_origin'),
('card_herb_jinyinhua_properties', 'thp4_jinyinhua_185_186_properties'),
('card_herb_shengjiang_shape', 'thp4_shengjiang_413_origin'),
('card_herb_shengjiang_properties', 'thp4_shengjiang_414_properties'),
('card_herb_dazao_shape', 'thp4_dazao_12_origin'),
('card_herb_dazao_properties', 'thp4_dazao_12_13_properties'),
('card_herb_gegen_shape', 'thp4_gegen_358_origin'),
('card_herb_gegen_properties', 'thp4_gegen_359_properties'),
('card_herb_mahuang_shape', 'thp4_mahuang_320_origin'),
('card_herb_mahuang_properties', 'thp4_mahuang_321_properties'),
('card_herb_xingren_reference_shape', 'thp4_kuxingren_224_reference'),
('card_herb_jinyinhua_harvest', 'nmg_jinyinhua_stage'),
('card_herb_mahuang_harvest', 'hn_mahuang_oct_nov')
ON CONFLICT DO NOTHING;
INSERT INTO herb_aliases (normalized_alias, herb_id, alias, chunk_id) VALUES
('薄荷', 'demo_mint', '薄荷', 'thp4_mint_411_origin'),
('桂枝', 'herb_guizhi', '桂枝', 'thp4_guizhi_241_origin'),
('芍药', 'herb_shaoyao', '芍药', 'shl_2607901_guizhi'),
('炙甘草', 'herb_zhigancao', '炙甘草', 'shl_2607901_guizhi'),
('杏仁', 'herb_xingren', '杏仁', 'shl_2607901_mahuang'),
('金银花', 'herb_jinyinhua', '金银花', 'thp4_jinyinhua_185_origin'),
('生姜', 'herb_shengjiang', '生姜', 'thp4_shengjiang_413_origin'),
('大枣', 'herb_dazao', '大枣', 'thp4_dazao_12_origin'),
('葛根', 'herb_gegen', '葛根', 'thp4_gegen_358_origin'),
('麻黄', 'herb_mahuang', '麻黄', 'thp4_mahuang_320_origin')
ON CONFLICT DO NOTHING;
UPDATE knowledge_snapshot SET graph_version = 'graph_t07_v2'
WHERE singleton = 1 AND graph_version = 'graph_t07_v1';
