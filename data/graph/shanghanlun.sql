INSERT INTO sources VALUES
    ('shanghanlun_wikisource_2607901', '傷寒論', '維基文庫轉錄，固定修訂 2607901（2025-10-18）', 'classic_original', '中文維基文庫貢獻者', 'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96', '古籍原文公有領域；轉錄依維基文庫 CC BY-SA 條款', 'https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use', '2026-12-12')
ON CONFLICT (source_id) DO NOTHING;

INSERT INTO chunks
SELECT chunk_id, 'shanghanlun_wikisource_2607901', label, anchor, excerpt,
       sha256(excerpt), 'verified_for_display'
FROM (
    SELECT 'shl_2607901_guizhi' AS chunk_id, '卷二 · 辨太陽病脈證並治（上）第五 · 桂枝湯方' AS label,
           'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96#%E8%BE%A8%E5%A4%AA%E9%99%BD%E7%97%85%E8%84%88%E8%AD%89%E4%B8%A6%E6%B2%BB%EF%BC%88%E4%B8%8A%EF%BC%89%E7%AC%AC%E4%BA%94:~:text=%E6%B7%85%E6%B7%85%E6%83%A1%E9%A2%A8' AS anchor,
           '淅淅惡風' AS excerpt
    UNION ALL
    SELECT 'shl_2607901_gegen', '卷三 · 辨太陽病脈證並治（中）第六 · 葛根湯方',
           'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96#%E8%BE%A8%E5%A4%AA%E9%99%BD%E7%97%85%E8%84%88%E8%AD%89%E4%B8%A6%E6%B2%BB%EF%BC%88%E4%B8%AD%EF%BC%89%E7%AC%AC%E5%85%AD:~:text=%E9%A0%85%E8%83%8C%E5%BC%B7%E5%87%A0%E5%87%A0',
           '項背強几几'
    UNION ALL
    SELECT 'shl_2607901_mahuang', '卷三 · 辨太陽病脈證並治（中）第六 · 麻黃湯方',
           'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96#%E8%BE%A8%E5%A4%AA%E9%99%BD%E7%97%85%E8%84%88%E8%AD%89%E4%B8%A6%E6%B2%BB%EF%BC%88%E4%B8%AD%EF%BC%89%E7%AC%AC%E5%85%AD:~:text=%E7%84%A1%E6%B1%97%E8%80%8C%E5%96%98%E8%80%85',
           '無汗而喘者'
    UNION ALL
    SELECT 'shl_2607901_taiyang', '卷二 · 辨太陽病脈證並治（上）第五 · 太陽之為病',
           'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96#%E8%BE%A8%E5%A4%AA%E9%99%BD%E7%97%85%E8%84%88%E8%AD%89%E4%B8%A6%E6%B2%BB%EF%BC%88%E4%B8%8A%EF%BC%89%E7%AC%AC%E4%BA%94:~:text=%E9%A0%AD%E9%A0%85%E5%BC%B7%E7%97%9B%E8%80%8C%E6%83%A1%E5%AF%92',
           '頭項強痛而惡寒'
    UNION ALL
    SELECT 'shl_2607901_buchuan', '卷二 · 辨太陽病脈證並治（上）第五 · 傷寒二三日',
           'https://zh.wikisource.org/w/index.php?oldid=2607901&title=%E5%82%B7%E5%AF%92%E8%AB%96#%E8%BE%A8%E5%A4%AA%E9%99%BD%E7%97%85%E8%84%88%E8%AD%89%E4%B8%A6%E6%B2%BB%EF%BC%88%E4%B8%8A%EF%BC%89%E7%AC%AC%E4%BA%94:~:text=%E9%99%BD%E6%98%8E%E5%B0%91%E9%99%BD%E8%AD%89%E4%B8%8D%E8%A6%8B%E8%80%85',
           '陽明少陽證不見者'
)
WHERE true
ON CONFLICT (chunk_id) DO NOTHING;

INSERT INTO herbs VALUES
    ('herb_guizhi', '桂枝'),
    ('herb_shaoyao', '芍药'),
    ('herb_zhigancao', '炙甘草'),
    ('herb_shengjiang', '生姜'),
    ('herb_dazao', '大枣'),
    ('herb_gegen', '葛根'),
    ('herb_mahuang', '麻黄'),
    ('herb_xingren', '杏仁')
ON CONFLICT (herb_id) DO NOTHING;

INSERT INTO formulas VALUES
    ('formula_guizhi_tang', '桂枝汤', '維基文庫轉錄，固定修訂 2607901（2025-10-18）', 'shl_2607901_guizhi'),
    ('formula_gegen_tang', '葛根汤', '維基文庫轉錄，固定修訂 2607901（2025-10-18）', 'shl_2607901_gegen'),
    ('formula_mahuang_tang', '麻黄汤', '維基文庫轉錄，固定修訂 2607901（2025-10-18）', 'shl_2607901_mahuang')
ON CONFLICT (formula_id) DO NOTHING;

INSERT INTO formula_items VALUES
    ('formula_guizhi_tang_1', 'formula_guizhi_tang', 'herb_guizhi', 1, '桂枝', 'shl_2607901_guizhi'),
    ('formula_guizhi_tang_2', 'formula_guizhi_tang', 'herb_shaoyao', 2, '芍藥', 'shl_2607901_guizhi'),
    ('formula_guizhi_tang_3', 'formula_guizhi_tang', 'herb_zhigancao', 3, '甘草（炙）', 'shl_2607901_guizhi'),
    ('formula_guizhi_tang_4', 'formula_guizhi_tang', 'herb_shengjiang', 4, '生薑', 'shl_2607901_guizhi'),
    ('formula_guizhi_tang_5', 'formula_guizhi_tang', 'herb_dazao', 5, '大棗', 'shl_2607901_guizhi'),
    ('formula_gegen_tang_1', 'formula_gegen_tang', 'herb_gegen', 1, '葛根', 'shl_2607901_gegen'),
    ('formula_gegen_tang_2', 'formula_gegen_tang', 'herb_mahuang', 2, '麻黃', 'shl_2607901_gegen'),
    ('formula_gegen_tang_3', 'formula_gegen_tang', 'herb_guizhi', 3, '桂枝', 'shl_2607901_gegen'),
    ('formula_gegen_tang_4', 'formula_gegen_tang', 'herb_shengjiang', 4, '生薑', 'shl_2607901_gegen'),
    ('formula_gegen_tang_5', 'formula_gegen_tang', 'herb_zhigancao', 5, '甘草（炙）', 'shl_2607901_gegen'),
    ('formula_gegen_tang_6', 'formula_gegen_tang', 'herb_shaoyao', 6, '芍藥', 'shl_2607901_gegen'),
    ('formula_gegen_tang_7', 'formula_gegen_tang', 'herb_dazao', 7, '大棗', 'shl_2607901_gegen'),
    ('formula_mahuang_tang_1', 'formula_mahuang_tang', 'herb_mahuang', 1, '麻黃', 'shl_2607901_mahuang'),
    ('formula_mahuang_tang_2', 'formula_mahuang_tang', 'herb_guizhi', 2, '桂枝', 'shl_2607901_mahuang'),
    ('formula_mahuang_tang_3', 'formula_mahuang_tang', 'herb_zhigancao', 3, '甘草（炙）', 'shl_2607901_mahuang'),
    ('formula_mahuang_tang_4', 'formula_mahuang_tang', 'herb_xingren', 4, '杏仁', 'shl_2607901_mahuang')
ON CONFLICT (item_id) DO NOTHING;

UPDATE knowledge_snapshot
SET graph_version = 'graph_t04_poc_v2'
WHERE singleton = 1 AND graph_version = 'graph_t07_poc_v1';
