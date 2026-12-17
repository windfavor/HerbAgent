-- Collections use source excerpts or attributed summaries, separate from historical identity.
INSERT INTO sources VALUES
('bencao_gubu_reading', '本草綱目', '李時珍撰，維基文庫穀部轉錄（2026-12-17 核對）', 'classic_original', '維基文庫', 'https://zh.wikisource.org/wiki/本草綱目', '古籍原文公有领域；转录归属与修订依站点条款', 'https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use', '2026-12-17'),
('grain_classification_2007', '大米是怎样分类和定等的？', '国家粮食和物资储备局网站公开版', 'modern_reference', '国家粮食和物资储备局', 'https://www.lswz.gov.cn/html/c100250/2018-06/14/content_235011.shtml', '仅事实摘要与链接', 'https://www.lswz.gov.cn/html/c100250/2018-06/14/content_235011.shtml', '2026-12-17'),
('zhejiang_baizhu_grade', '医疗机构中药饮片等级标准 白术', '公开标准 PDF（2024）', 'modern_reference', '全国团体标准信息平台公开文本', 'https://www.ttbz.org.cn/upload/file/20240904/6386104626497855921647225.pdf', '仅事实摘要与链接', 'https://www.ttbz.org.cn/upload/file/20240904/6386104626497855921647225.pdf', '2026-12-17')
ON CONFLICT DO NOTHING;
WITH reviewed(chunk_id, source_id, label, anchor, excerpt) AS (VALUES
('directory_baizhu', 'tw_thp4_2021', '第 93–94 页「白朮」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=253', '干燥根茎呈不规则团块，常见瘤状短分枝。 味苦、甘，性温，归脾、胃经。'),
('directory_banxia', 'tw_thp4_2021', '第 84–85 页「半夏」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=244', '干燥块茎近球形，顶部常有凹陷芽痕，周围可见须根痕。 味辛、性温，归脾、胃、肺经；该版载有毒。'),
('directory_chaihu', 'tw_thp4_2021', '第 237–238 页「柴胡」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=397', '两种基原分别习称北柴胡与南柴胡，药用材料均为干燥根。 味辛、苦，性微寒，归肝、胆、肺经。'),
('directory_dahuang', 'tw_thp4_2021', '第 13–14 页「大黃」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=173', '基原所列药用材料为去外皮后干燥的根及根茎，常见圆筒形切块或块片。 味苦、性寒，归脾、胃、大肠、肝、心包经。'),
('directory_fuling', 'tw_thp4_2021', '第 269–272 页「茯苓」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=429', '药用材料为真菌茯苓的干燥菌核。 味甘、淡，性平，归肺、脾、肾经。'),
('directory_ganjiang', 'tw_thp4_2021', '第 414–415 页「乾薑」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=574', '为姜的干燥根茎，呈扁平不规则块，常见分枝及明显环纹。'),
('directory_houpo', 'tw_thp4_2021', '第 200–202 页「厚朴」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=360', '干皮可见卷筒、双卷筒或板片形态，所述形态限干皮。 味苦、辛，性温，归脾、胃、肺、大肠经。'),
('directory_huanglian', 'tw_thp4_2021', '第 348–349 页「黃連」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=508', '三种基原分别习称味连、雅连和云连，均取干燥根茎。 味苦、性寒，归心、脾、胃、肝、胆、大肠经。'),
('directory_huangqin', 'tw_thp4_2021', '第 345–346 页「黃芩」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=505', '药用部位是黄芩的干燥根。 味苦、性寒，归肺、胆、脾、心、大肠、小肠经。'),
('directory_renshen', 'tw_thp4_2021', '第 2–3 页「人參」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=162', '药用材料为人参的干燥根及根茎，该版区分栽培园参与野山参。 味甘、微苦，性微温，归脾、肺、心经。'),
('directory_wuweizi', 'tw_thp4_2021', '第 42–43 页「五味子」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=202', '干燥果实略呈球形，红至紫黑色，果皮皱缩。 味酸、甘，性温，归肺、心、肾经。'),
('directory_xixin', 'tw_thp4_2021', '第 303–304 页「細辛」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=463', '四版个论列三种基原，药用材料限定为干燥根。 味辛、性温，归心、肺、肾经。'),
('directory_zhimu', 'tw_thp4_2021', '第 178–179 页「知母」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=338', '药用材料为知母的干燥根茎。 味苦、甘，性寒，归肺、胃、肾经。'),
('directory_zhishi', 'tw_thp4_2021', '第 206–207 页「枳實」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=366', '该版还列酸橙栽培变种。干燥幼果常呈半球形，外果皮有皱纹及颗粒状突起。 味苦、辛、酸，性微寒，归脾、胃经。'),
('directory_zhizi', 'tw_thp4_2021', '第 297–298 页「梔子」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=457', '药用材料为栀子的干燥成熟果实。'),
('directory_xiangchi', 'tw_thp4_2021', '第 299 页「淡豆豉」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=459', '现代淡豆豉的原料为大豆成熟种子，形态为发酵加工品。'),
('directory_mangxiao', 'tw_thp4_2021', '第 156 页「芒硝」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=316', '精制的芒硝结晶，主要为含水硫酸钠。可呈无色透明或半透明颗粒，断面有玻璃样光泽。'),
('directory_shigao', 'tw_thp4_2021', '第 118 页「石膏」· 摘记', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=278', '矿物药材，个论所列为含水硫酸钙矿石。 味甘、辛，性大寒，归肺、胃经。'),
('directory_jiaoyi_bencao', 'bencao_gubu_reading', '穀之四 · 飴糖 · 釋名、集解', 'https://zh.wikisource.org/zh-hant/本草綱目/穀之四#飴糖', '嘉謨曰︰因色紫類琥珀，方中謂之膠飴'),
('directory_jingmi_class', 'grain_classification_2007', '分类段 · 粳米（摘要）', 'https://www.lswz.gov.cn/html/c100250/2018-06/14/content_235011.shtml', '资料把粳米列为由粳型非糯性稻谷制成的大米。'),
('directory_jingmi_bencao', 'bencao_gubu_reading', '穀之一 · 粳 · 釋名、集解', 'https://zh.wikisource.org/zh-hant/本草綱目/穀之一#粳', '粘者為糯，不粘者為粳。'),
('directory_baizhu_harvest', 'zhejiang_baizhu_grade', 'PDF 第 5 页 · 白术术语及定义（摘要）', 'https://www.ttbz.org.cn/upload/file/20240904/6386104626497855921647225.pdf#page=5', '该等级标准以植株地上部进入衰老阶段作为采挖判断依据。')
)
INSERT INTO chunks SELECT chunk_id, source_id, label, anchor, excerpt, sha256(excerpt), 'verified_for_display'
FROM reviewed WHERE true ON CONFLICT (chunk_id) DO NOTHING;
INSERT INTO taxa VALUES
('directory_baizhu_1', '白术', 'Atractylodes macrocephala Koidz.'),
('directory_banxia_1', '半夏', 'Pinellia ternata (Thunb.) Makino'),
('directory_chaihu_1', '柴胡', 'Bupleurum chinense DC.'),
('directory_chaihu_2', '狭叶柴胡', 'Bupleurum scorzonerifolium Willd.'),
('directory_dahuang_1', '掌叶大黄', 'Rheum palmatum L.'),
('directory_dahuang_2', '唐古特大黄', 'Rheum tanguticum Maxim. ex Balf.'),
('directory_dahuang_3', '药用大黄', 'Rheum officinale Baill.'),
('directory_fuling_1', '茯苓真菌', 'Wolfiporia extensa (Peck) Ginns'),
('directory_houpo_1', '厚朴', 'Magnolia officinalis Rehder & E.H.Wilson'),
('directory_houpo_2', '凹叶厚朴', 'Magnolia officinalis Rehder & E.H.Wilson var. biloba Rehder & E.H.Wilson'),
('directory_huanglian_1', '黄连', 'Coptis chinensis Franch.'),
('directory_huanglian_2', '三角叶黄连', 'Coptis deltoidea C.Y.Cheng & P.K.Hsiao'),
('directory_huanglian_3', '云连', 'Coptis teeta Wall.'),
('directory_huangqin_1', '黄芩', 'Scutellaria baicalensis Georgi'),
('directory_renshen_1', '人参', 'Panax ginseng C.A.Mey.'),
('directory_wuweizi_1', '五味子', 'Schisandra chinensis (Turcz.) Baill.'),
('directory_xixin_1', '北细辛', 'Asarum heterotropoides F.Schmidt f. mandshuricum (Maxim.) Kitag.'),
('directory_xixin_2', '华细辛', 'Asarum sieboldii Miq.'),
('directory_xixin_3', '汉城细辛', 'Asarum sieboldii Miq. var. seoulense Nakai'),
('directory_zhimu_1', '知母', 'Anemarrhena asphodeloides Bunge'),
('directory_zhishi_1', '酸橙', 'Citrus aurantium L.'),
('directory_zhishi_2', '甜橙', 'Citrus sinensis (L.) Osbeck'),
('directory_zhizi_1', '栀子', 'Gardenia jasminoides J.Ellis'),
('directory_xiangchi_1', '大豆', 'Glycine max (L.) Merr.')
ON CONFLICT DO NOTHING;
INSERT INTO parts VALUES
('rhizome', '根茎'),
('tuber', '块茎'),
('root', '根'),
('root_rhizome', '根及根茎'),
('sclerotium', '菌核'),
('magnolia_barks', '干皮、根皮及枝皮'),
('mature_fruit', '成熟果实'),
('immature_fruit', '幼果'),
('mature_seed', '成熟种子')
ON CONFLICT DO NOTHING;
INSERT INTO herb_origins VALUES
('directory_baizhu_1', 'herb_baizhu', 'directory_baizhu_1', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_baizhu'),
('directory_banxia_1', 'herb_banxia', 'directory_banxia_1', 'tuber', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_banxia'),
('directory_chaihu_1', 'herb_chaihu', 'directory_chaihu_1', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_chaihu'),
('directory_chaihu_2', 'herb_chaihu', 'directory_chaihu_2', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_chaihu'),
('directory_dahuang_1', 'herb_dahuang', 'directory_dahuang_1', 'root_rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_dahuang'),
('directory_dahuang_2', 'herb_dahuang', 'directory_dahuang_2', 'root_rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_dahuang'),
('directory_dahuang_3', 'herb_dahuang', 'directory_dahuang_3', 'root_rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_dahuang'),
('directory_fuling_1', 'herb_fuling', 'directory_fuling_1', 'sclerotium', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_fuling'),
('directory_ganjiang_1', 'herb_ganjiang', 'zingiber_officinale', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_ganjiang'),
('directory_houpo_1', 'herb_houpo', 'directory_houpo_1', 'magnolia_barks', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_houpo'),
('directory_houpo_2', 'herb_houpo', 'directory_houpo_2', 'magnolia_barks', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_houpo'),
('directory_huanglian_1', 'herb_huanglian', 'directory_huanglian_1', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_huanglian'),
('directory_huanglian_2', 'herb_huanglian', 'directory_huanglian_2', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_huanglian'),
('directory_huanglian_3', 'herb_huanglian', 'directory_huanglian_3', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_huanglian'),
('directory_huangqin_1', 'herb_huangqin', 'directory_huangqin_1', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_huangqin'),
('directory_renshen_1', 'herb_renshen', 'directory_renshen_1', 'root_rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_renshen'),
('directory_wuweizi_1', 'herb_wuweizi', 'directory_wuweizi_1', 'mature_fruit', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_wuweizi'),
('directory_xixin_1', 'herb_xixin', 'directory_xixin_1', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_xixin'),
('directory_xixin_2', 'herb_xixin', 'directory_xixin_2', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_xixin'),
('directory_xixin_3', 'herb_xixin', 'directory_xixin_3', 'root', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_xixin'),
('directory_zhimu_1', 'herb_zhimu', 'directory_zhimu_1', 'rhizome', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_zhimu'),
('directory_zhishi_1', 'herb_zhishi', 'directory_zhishi_1', 'immature_fruit', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_zhishi'),
('directory_zhishi_2', 'herb_zhishi', 'directory_zhishi_2', 'immature_fruit', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_zhishi'),
('directory_zhizi_1', 'herb_zhizi', 'directory_zhizi_1', 'mature_fruit', 'dried', '《臺灣中藥典》第四版（2021）个论', 'directory_zhizi'),
('directory_xiangchi_1', 'herb_xiangchi', 'directory_xiangchi_1', 'mature_seed', 'processed', '现代淡豆豉药典个论对照，古籍香豉仍沿用原方药味名称。', 'directory_xiangchi')
ON CONFLICT DO NOTHING;
INSERT INTO facts VALUES
('directory_baizhu_shape', 'herb_baizhu', 'authenticity_guide', '{"text":"干燥根茎呈不规则团块，常见瘤状短分枝。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_baizhu_properties', 'herb_baizhu', 'properties', '{"text":"味苦、甘，性温，归脾、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_banxia_shape', 'herb_banxia', 'authenticity_guide', '{"text":"干燥块茎近球形，顶部常有凹陷芽痕，周围可见须根痕。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_banxia_properties', 'herb_banxia', 'properties', '{"text":"味辛、性温，归脾、胃、肺经；该版载有毒。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_chaihu_properties', 'herb_chaihu', 'properties', '{"text":"味辛、苦，性微寒，归肝、胆、肺经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_dahuang_shape', 'herb_dahuang', 'authenticity_guide', '{"text":"基原所列药用材料为去外皮后干燥的根及根茎，常见圆筒形切块或块片。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_dahuang_properties', 'herb_dahuang', 'properties', '{"text":"味苦、性寒，归脾、胃、大肠、肝、心包经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_fuling_properties', 'herb_fuling', 'properties', '{"text":"味甘、淡，性平，归肺、脾、肾经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_ganjiang_shape', 'herb_ganjiang', 'authenticity_guide', '{"text":"为姜的干燥根茎，呈扁平不规则块，常见分枝及明显环纹。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_houpo_shape', 'herb_houpo', 'authenticity_guide', '{"text":"干皮可见卷筒、双卷筒或板片形态，所述形态限干皮。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_houpo_properties', 'herb_houpo', 'properties', '{"text":"味苦、辛，性温，归脾、胃、肺、大肠经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_huanglian_properties', 'herb_huanglian', 'properties', '{"text":"味苦、性寒，归心、脾、胃、肝、胆、大肠经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_huangqin_properties', 'herb_huangqin', 'properties', '{"text":"味苦、性寒，归肺、胆、脾、心、大肠、小肠经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_renshen_properties', 'herb_renshen', 'properties', '{"text":"味甘、微苦，性微温，归脾、肺、心经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_wuweizi_shape', 'herb_wuweizi', 'authenticity_guide', '{"text":"干燥果实略呈球形，红至紫黑色，果皮皱缩。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_wuweizi_properties', 'herb_wuweizi', 'properties', '{"text":"味酸、甘，性温，归肺、心、肾经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_xixin_properties', 'herb_xixin', 'properties', '{"text":"味辛、性温，归心、肺、肾经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_zhimu_properties', 'herb_zhimu', 'properties', '{"text":"味苦、甘，性寒，归肺、胃、肾经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_zhishi_shape', 'herb_zhishi', 'authenticity_guide', '{"text":"该版还列酸橙栽培变种。干燥幼果常呈半球形，外果皮有皱纹及颗粒状突起。","material_state":"dried","scope":"《臺灣中藥典》第四版（2021）个论的一般性状"}'),
('directory_zhishi_properties', 'herb_zhishi', 'properties', '{"text":"味苦、辛、酸，性微寒，归脾、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_mangxiao_material', 'herb_mangxiao', 'authenticity_guide', '{"text":"精制的芒硝结晶，主要为含水硫酸钠。可呈无色透明或半透明颗粒，断面有玻璃样光泽。","scope":"《臺灣中藥典》第四版（2021）个论"}'),
('directory_shigao_material', 'herb_shigao', 'authenticity_guide', '{"text":"矿物药材，个论所列为含水硫酸钙矿石。","scope":"《臺灣中藥典》第四版（2021）个论"}'),
('directory_shigao_properties', 'herb_shigao', 'properties', '{"text":"味甘、辛，性大寒，归肺、胃经。","scope":"《臺灣中藥典》第四版（2021）个论的传统性味与归经记载"}'),
('directory_jiaoyi_material', 'herb_jiaoyi', 'authenticity_guide', '{"text":"《本草纲目》把方中胶饴归在饴糖条目，描述为稠厚的糖制品。","scope":"古籍名物说明，条内记录多种谷物原料。"}'),
('directory_jingmi_material', 'herb_jingmi', 'authenticity_guide', '{"text":"粳米为粳型非糯性稻谷加工所得的米粒。","scope":"现代粮食分类对照，古籍品种范围另见古籍条目。"}'),
('directory_jingmi_bencao_note', 'herb_jingmi', 'authenticity_guide', '{"text":"《本草纲目》按黏性分述粳与糯，粳条另载早、中、晚三收。","scope":"古籍分类及物候记载。"}'),
('directory_baizhu_harvest_fact', 'herb_baizhu', 'harvest_season', '{"text":"白术等级标准把上部叶片变脆列为采挖判断点。","scope":"该白术等级标准的物候说明。","season":"上部叶片变脆时","part_id":"rhizome"}')
ON CONFLICT DO NOTHING;
INSERT INTO fact_evidence VALUES
('directory_baizhu_shape', 'directory_baizhu'),
('directory_baizhu_properties', 'directory_baizhu'),
('directory_banxia_shape', 'directory_banxia'),
('directory_banxia_properties', 'directory_banxia'),
('directory_chaihu_properties', 'directory_chaihu'),
('directory_dahuang_shape', 'directory_dahuang'),
('directory_dahuang_properties', 'directory_dahuang'),
('directory_fuling_properties', 'directory_fuling'),
('directory_ganjiang_shape', 'directory_ganjiang'),
('directory_houpo_shape', 'directory_houpo'),
('directory_houpo_properties', 'directory_houpo'),
('directory_huanglian_properties', 'directory_huanglian'),
('directory_huangqin_properties', 'directory_huangqin'),
('directory_renshen_properties', 'directory_renshen'),
('directory_wuweizi_shape', 'directory_wuweizi'),
('directory_wuweizi_properties', 'directory_wuweizi'),
('directory_xixin_properties', 'directory_xixin'),
('directory_zhimu_properties', 'directory_zhimu'),
('directory_zhishi_shape', 'directory_zhishi'),
('directory_zhishi_properties', 'directory_zhishi'),
('directory_mangxiao_material', 'directory_mangxiao'),
('directory_shigao_material', 'directory_shigao'),
('directory_shigao_properties', 'directory_shigao'),
('directory_jiaoyi_material', 'directory_jiaoyi_bencao'),
('directory_jingmi_material', 'directory_jingmi_class'),
('directory_jingmi_bencao_note', 'directory_jingmi_bencao'),
('directory_baizhu_harvest_fact', 'directory_baizhu_harvest')
ON CONFLICT DO NOTHING;
INSERT INTO herb_aliases VALUES
('白术', 'herb_baizhu', '白术', 'directory_baizhu'),
('半夏', 'herb_banxia', '半夏', 'directory_banxia'),
('柴胡', 'herb_chaihu', '柴胡', 'directory_chaihu'),
('大黄', 'herb_dahuang', '大黄', 'directory_dahuang'),
('茯苓', 'herb_fuling', '茯苓', 'directory_fuling'),
('干姜', 'herb_ganjiang', '干姜', 'directory_ganjiang'),
('厚朴', 'herb_houpo', '厚朴', 'directory_houpo'),
('黄连', 'herb_huanglian', '黄连', 'directory_huanglian'),
('黄芩', 'herb_huangqin', '黄芩', 'directory_huangqin'),
('人参', 'herb_renshen', '人参', 'directory_renshen'),
('五味子', 'herb_wuweizi', '五味子', 'directory_wuweizi'),
('细辛', 'herb_xixin', '细辛', 'directory_xixin'),
('知母', 'herb_zhimu', '知母', 'directory_zhimu'),
('枳实', 'herb_zhishi', '枳实', 'directory_zhishi'),
('栀子', 'herb_zhizi', '栀子', 'directory_zhizi'),
('芒硝', 'herb_mangxiao', '芒硝', 'directory_mangxiao'),
('石膏', 'herb_shigao', '石膏', 'directory_shigao')
ON CONFLICT DO NOTHING;
-- Reuse an original formula citation for canonical historical names.
INSERT INTO herb_aliases (normalized_alias, herb_id, alias, chunk_id)
SELECT h.name, h.herb_id, h.name, MIN(i.chunk_id)
FROM herbs h JOIN formula_items i USING (herb_id)
JOIN chunks c USING (chunk_id)
WHERE c.license_status = 'verified_for_display'
  AND NOT EXISTS (SELECT 1 FROM herb_aliases a WHERE a.herb_id = h.herb_id AND a.alias = h.name)
GROUP BY h.herb_id, h.name
ON CONFLICT (normalized_alias, herb_id, chunk_id) DO NOTHING;
UPDATE herb_origins SET scope = replace(scope, '暂无资料', '尚未考定')
WHERE relation_id LIKE 'card_herb_shaoyao_%' OR relation_id LIKE 'card_herb_xingren_%'
   OR relation_id LIKE 'card_herb_zhigancao_%';
UPDATE facts SET value_json = replace(value_json, '其他产区与三种基原的适用性暂无资料', '适用范围仅限文中样例')
WHERE fact_id = 'card_herb_mahuang_harvest';
UPDATE knowledge_snapshot SET graph_version = 'graph_t07_v3'
WHERE singleton = 1 AND graph_version = 'graph_t07_v2';

INSERT INTO sources VALUES
('shandong_mint_2021', '2021年度山东省农业主推技术汇编', '2021年度公开 PDF', 'modern_reference', '烟台市人民政府网站', 'https://www.yantai.gov.cn/module/download/downfile.jsp?classid=0&filename=20bd38f791244849b4c26612fdc88345.pdf&showname=2021%E5%B9%B4%E5%BA%A6%E5%B1%B1%E4%B8%9C%E7%9C%81%E5%86%9C%E4%B8%9A%E4%B8%BB%E6%8E%A8%E6%8A%80%E6%9C%AF%E6%B1%87%E7%BC%96.pdf#page=112', '仅事实摘要与链接', 'https://www.yantai.gov.cn/module/download/downfile.jsp?classid=0&filename=20bd38f791244849b4c26612fdc88345.pdf&showname=2021%E5%B9%B4%E5%BA%A6%E5%B1%B1%E4%B8%9C%E7%9C%81%E5%86%9C%E4%B8%9A%E4%B8%BB%E6%8E%A8%E6%8A%80%E6%9C%AF%E6%B1%87%E7%BC%96.pdf#page=112', '2026-12-17'),
('chongqing_guizhi_db50', '重庆市中药饮片炮制规范及标准', 'DB50/YP001-2023 公开附件', 'modern_reference', '重庆市药品监督管理局', 'https://yaojianju.cq.gov.cn/zwgk_n2104/zfxxgkml/zcwjn2104/qtwjn2104/202303/P020230331403452641329.pdf#page=75', '仅事实摘要与链接', 'https://yaojianju.cq.gov.cn/zwgk_n2104/zfxxgkml/zcwjn2104/qtwjn2104/202303/P020230331403452641329.pdf#page=75', '2026-12-17'),
('yuxi_fresh_ginger', '生姜地方标准', '玉溪市政府公开 PDF', 'modern_reference', '玉溪市人民政府网站', 'https://www.yuxi.gov.cn/u/cms/yxszfxxgk/202506/041645596l9g.pdf#page=6', '仅事实摘要与链接', 'https://www.yuxi.gov.cn/u/cms/yxszfxxgk/202506/041645596l9g.pdf#page=6', '2026-12-17'),
('changzhi_jinyinhua', '金银花栽培技术规程', '长治市农业农村局公开 PDF', 'modern_reference', '长治市农业农村局', 'https://nyncj.changzhi.gov.cn/lssj/czny/spyb/201901/W020190104336962420223.pdf#page=7', '仅事实摘要与链接', 'https://nyncj.changzhi.gov.cn/lssj/czny/spyb/201901/W020190104336962420223.pdf#page=7', '2026-12-17')
ON CONFLICT DO NOTHING;
WITH reviewed(chunk_id, source_id, label, anchor, excerpt) AS (VALUES
('shandong_mint_2021_summary', 'shandong_mint_2021', 'PDF 第 112 页 · 皂角与薄荷间作技术第 6 节（摘要）', 'https://www.yantai.gov.cn/module/download/downfile.jsp?classid=0&filename=20bd38f791244849b4c26612fdc88345.pdf&showname=2021%E5%B9%B4%E5%BA%A6%E5%B1%B1%E4%B8%9C%E7%9C%81%E5%86%9C%E4%B8%9A%E4%B8%BB%E6%8E%A8%E6%8A%80%E6%9C%AF%E6%B1%87%E7%BC%96.pdf#page=112', '主茎进入初花期开始收割。'),
('chongqing_guizhi_db50_summary', 'chongqing_guizhi_db50', 'PDF 第 75 页 · 桂枝药材来源（摘要）', 'https://yaojianju.cq.gov.cn/zwgk_n2104/zfxxgkml/zcwjn2104/qtwjn2104/202303/P020230331403452641329.pdf#page=75', '桂枝条目记载春、夏两季采收肉桂嫩枝。'),
('yuxi_fresh_ginger_summary', 'yuxi_fresh_ginger', 'PDF 第 6 页 · 鲜姜采收（摘要）', 'https://www.yuxi.gov.cn/u/cms/yxszfxxgk/202506/041645596l9g.pdf#page=6', '该标准以植株顶部叶片枯黄作为鲜姜采收判断点。'),
('changzhi_jinyinhua_summary', 'changzhi_jinyinhua', 'PDF 第 7 页 · 8.1.1 采收时间（摘要）', 'https://nyncj.changzhi.gov.cn/lssj/czny/spyb/201901/W020190104336962420223.pdf#page=7', '规程给出的窗口为 5 至 8 月，采收时花蕾上部开始变白并膨大，花尚未开放。')
)
INSERT INTO chunks SELECT chunk_id, source_id, label, anchor, excerpt, sha256(excerpt), 'verified_for_display'
FROM reviewed WHERE true ON CONFLICT (chunk_id) DO NOTHING;
INSERT INTO facts VALUES
('shandong_mint_2021_harvest', 'demo_mint', 'harvest_season', '{"text":"主茎进入初花期开始收割。","season":"主茎初花期","part_id":"aerial","region":"山东黄河三角洲","scope":"适用该资料所述皂角与薄荷间作栽培场景。"}'),
('chongqing_guizhi_db50_harvest', 'herb_guizhi', 'harvest_season', '{"text":"桂枝条目记载春、夏两季采收肉桂嫩枝。","season":"春、夏两季","part_id":"tender_branch","region":null,"scope":"按重庆公开的饮片炮制规范条目记录，适用于条目所列肉桂嫩枝。"}'),
('yuxi_fresh_ginger_harvest', 'herb_shengjiang', 'harvest_season', '{"text":"该标准以植株顶部叶片枯黄作为鲜姜采收判断点。","season":"顶部叶片枯黄时","part_id":"rhizome","region":null,"scope":"仅限所引标准的鲜姜采收段。"}'),
('changzhi_jinyinhua_harvest', 'herb_jinyinhua', 'harvest_season', '{"text":"规程给出的窗口为 5 至 8 月，采收时花蕾上部开始变白并膨大，花尚未开放。","season":"5–8 月","part_id":"flower_bud_initial","region":null,"scope":"限所引栽培标准的窗口和花蕾阶段。"}')
ON CONFLICT DO NOTHING;
INSERT INTO fact_evidence VALUES
('shandong_mint_2021_harvest', 'shandong_mint_2021_summary'),
('chongqing_guizhi_db50_harvest', 'chongqing_guizhi_db50_summary'),
('yuxi_fresh_ginger_harvest', 'yuxi_fresh_ginger_summary'),
('changzhi_jinyinhua_harvest', 'changzhi_jinyinhua_summary')
ON CONFLICT DO NOTHING;
