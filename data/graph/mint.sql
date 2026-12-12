INSERT INTO knowledge_snapshot VALUES (1, 'graph_t07_poc_v1')
ON CONFLICT (singleton) DO NOTHING;

INSERT INTO herbs VALUES ('demo_mint', '薄荷')
ON CONFLICT (herb_id) DO NOTHING;

INSERT INTO herb_route_ids VALUES ('demo-mint', 'demo_mint')
ON CONFLICT (route_id) DO NOTHING;

INSERT INTO sources VALUES (
    'tw_thp4_2021', '臺灣中藥典', '第四版（2021）', 'modern_reference', '衛生福利部',
    'https://dep.mohw.gov.tw/DOCMAP/fp-759-63293-108.html',
    '政府資料開放授權條款-第1版',
    'https://www.mohw.gov.tw/www/cp-81-155-1.html', '2026-12-12'
) ON CONFLICT (source_id) DO NOTHING;

INSERT INTO chunks
SELECT chunk_id, 'tw_thp4_2021', label, anchor, excerpt, sha256(excerpt), 'verified_for_display'
FROM (
    SELECT 'thp4_mint_411_origin' AS chunk_id, '第 411 页「薄荷」基原段' AS label,
           'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=571' AS anchor,
           '及同屬近緣植物之乾燥地上部分。' AS excerpt
    UNION ALL
    SELECT 'thp4_mint_412_properties', '第 412 页「薄荷」性味與歸經',
           'https://www.mohw.gov.tw/dl-71936-0a89f40d-7558-4ab2-8f4b-55e58de6552b.html#page=572',
           '辛，涼。歸肺、肝經。'
)
WHERE true
ON CONFLICT (chunk_id) DO NOTHING;

INSERT INTO taxa VALUES ('mentha_canadensis', '薄荷', 'Mentha canadensis L.')
ON CONFLICT (taxon_id) DO NOTHING;

INSERT INTO parts VALUES ('aerial', '地上部分')
ON CONFLICT (part_id) DO NOTHING;

INSERT INTO herb_origins VALUES (
    'mint_origin_thp4', 'demo_mint', 'mentha_canadensis', 'aerial', 'dried',
    '该版也收载同属近缘植物，本卡仅列条目中明确列名的基原。', 'thp4_mint_411_origin'
) ON CONFLICT (relation_id) DO NOTHING;

INSERT INTO facts VALUES (
    'mint_properties_thp4', 'demo_mint', 'properties',
    '{"text":"性凉，味辛，归肺经和肝经。","scope":"臺灣中藥典第四版的传统性味与归经记载"}'
) ON CONFLICT (fact_id) DO NOTHING;

INSERT INTO fact_evidence VALUES ('mint_properties_thp4', 'thp4_mint_412_properties')
ON CONFLICT (fact_id, chunk_id) DO NOTHING;
