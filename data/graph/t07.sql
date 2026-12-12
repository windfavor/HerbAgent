WITH verified (id, label, anchor, text) AS (VALUES
    ('thp4_guizhi_241_origin', '第 241 页·桂枝·基原', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=401', '乾燥嫩枝'),
    ('thp4_guizhi_241_character', '第 241 页·桂枝·一般性狀', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=401', '表面棕色或紅棕色'),
    ('thp4_guizhi_242_properties', '第 242 页·桂枝·性味與歸經', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=402', '辛、甘，溫。歸心、肺、膀胱經。'),
    ('thp4_guizhi_242_effects', '第 242 页·桂枝·功能', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=402', '發汗解肌，溫通經脈'),
    ('thp4_mint_412_effects', '第 412 页·薄荷·功能', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=572', '宣散風熱，清利頭目'),
    ('thp4_xixin_304_caution', '第 304 页·細辛·注意事項', 'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=464', '單用本品慎勿過量。')
)
INSERT INTO chunks
SELECT id, 'tw_thp4_2021', label, anchor, text, sha256(text), 'verified_for_display'
FROM verified WHERE true ON CONFLICT (chunk_id) DO NOTHING;

INSERT INTO taxa VALUES ('taxon_cinnamomum_cassia', '肉桂', 'Cinnamomum cassia (L.) J.Presl')
ON CONFLICT (taxon_id) DO NOTHING;
INSERT INTO parts VALUES ('young_twig', '嫩枝') ON CONFLICT (part_id) DO NOTHING;
INSERT INTO herb_origins VALUES (
    'guizhi_origin_thp4', 'herb_guizhi', 'taxon_cinnamomum_cassia', 'young_twig', 'dried',
    '《臺灣中藥典》第四版所载桂枝原药材', 'thp4_guizhi_241_origin'
) ON CONFLICT (relation_id) DO NOTHING;

INSERT INTO facts VALUES
    ('guizhi_properties_thp4', 'herb_guizhi', 'properties',
     '{"text":"味辛、甘，性温，归心、肺、膀胱经。","scope":"该版药典性味与归经记载"}'),
    ('guizhi_effects_thp4', 'herb_guizhi', 'effects',
     '{"text":"药典传统功能条目记有发汗解肌、温通经脉。","scope":"传统文献记载，不作为个体疗效判断"}'),
    ('guizhi_appearance_thp4', 'herb_guizhi', 'authenticity_guide',
     '{"text":"一般性状条目描述了干燥原药材的外观，可用于对照阅读。","scope":"仅限干燥原药材，外观不足以判定真伪","material_state":"dried","observable_features":["长圆柱形，多分枝","表面棕色或红棕色，可见叶痕、枝痕和芽痕"],"similar_herb_id":null}'),
    ('mint_effects_thp4', 'demo_mint', 'effects',
     '{"text":"药典传统功能条目记有宣散风热、清利头目。","scope":"传统文献记载，不作为个体疗效判断"}'),
    ('xixin_caution_thp4', 'herb_xixin', 'cautions',
     '{"text":"该版药典对细辛单独使用列有慎勿过量的注意事项。","scope":"该条针对单用，不能外推到具体方剂或组合","herb_ids":[],"formula_id":null}')
ON CONFLICT (fact_id) DO NOTHING;

INSERT INTO fact_evidence VALUES
    ('guizhi_properties_thp4', 'thp4_guizhi_242_properties'),
    ('guizhi_effects_thp4', 'thp4_guizhi_242_effects'),
    ('guizhi_appearance_thp4', 'thp4_guizhi_241_character'),
    ('mint_effects_thp4', 'thp4_mint_412_effects'),
    ('xixin_caution_thp4', 'thp4_xixin_304_caution')
ON CONFLICT (fact_id, chunk_id) DO NOTHING;

INSERT INTO topics VALUES ('topic_wentong_jingmai', '温通经脉'), ('topic_xuansan_fengre', '宣散风热')
ON CONFLICT (topic_id) DO NOTHING;
INSERT INTO herb_topics VALUES
    ('guizhi_topic_thp4', 'herb_guizhi', 'topic_wentong_jingmai', '第四版药典所载传统功能', 'thp4_guizhi_242_effects'),
    ('mint_topic_thp4', 'demo_mint', 'topic_xuansan_fengre', '第四版药典所载传统功能', 'thp4_mint_412_effects')
ON CONFLICT (relation_id) DO NOTHING;

-- Preserve sourced traditional spellings as search variants. The whitelist
-- excludes ambiguous ingredient mappings and preparation descriptions.
INSERT INTO herb_aliases
SELECT CASE raw_name WHEN '甘草（炙）' THEN '甘草(炙)' ELSE raw_name END,
       herb_id, raw_name, MIN(chunk_id) FROM formula_items
WHERE (herb_id, raw_name) IN (
    ('herb_mahuang', '麻黃'), ('herb_shengjiang', '生薑'), ('herb_dazao', '大棗'),
    ('herb_renshen', '人參'), ('herb_zhigancao', '甘草（炙）'), ('herb_shaoyao', '芍藥'),
    ('herb_huangqin', '黃芩'), ('herb_huanglian', '黃連'), ('herb_xixin', '細辛'),
    ('herb_zhizi', '梔子')
)
GROUP BY herb_id, raw_name
ON CONFLICT (normalized_alias, herb_id, chunk_id) DO NOTHING;

-- The monograph headings supply these Latin medicinal-material names.
INSERT INTO herb_aliases VALUES
    ('cinnamomi ramulus', 'herb_guizhi', 'Cinnamomi Ramulus', 'thp4_guizhi_241_origin'),
    ('menthae herba', 'demo_mint', 'Menthae Herba', 'thp4_mint_411_origin')
ON CONFLICT (normalized_alias, herb_id, chunk_id) DO NOTHING;

UPDATE knowledge_snapshot SET graph_version = 'graph_t07_v1'
WHERE singleton = 1 AND graph_version = 'graph_t04_poc_v3';
