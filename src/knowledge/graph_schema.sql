CREATE TABLE IF NOT EXISTS herb_aliases (
    normalized_alias TEXT NOT NULL,
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id),
    alias TEXT NOT NULL,
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id),
    PRIMARY KEY (normalized_alias, herb_id, chunk_id)
);

CREATE TABLE IF NOT EXISTS topics (
    topic_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS herb_topics (
    relation_id TEXT PRIMARY KEY NOT NULL,
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id),
    topic_id TEXT NOT NULL REFERENCES topics (topic_id),
    scope TEXT,
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id)
);

CREATE TABLE IF NOT EXISTS caution_pairs (
    relation_id TEXT PRIMARY KEY NOT NULL,
    first_id TEXT NOT NULL REFERENCES herbs (herb_id),
    second_id TEXT NOT NULL REFERENCES herbs (herb_id),
    fact_id TEXT NOT NULL REFERENCES facts (fact_id),
    CHECK (first_id < second_id),
    UNIQUE (first_id, second_id, fact_id)
);

CREATE VIEW IF NOT EXISTS graph_entities AS
SELECT herb_id AS id, 'Herb' AS type, name AS label FROM herbs
UNION ALL SELECT taxon_id, 'Taxon', botanical_name FROM taxa
UNION ALL SELECT part_id, 'Part', name FROM parts
UNION ALL SELECT formula_id, 'Formula', name FROM formulas
UNION ALL SELECT topic_id, 'Topic', name FROM topics
UNION ALL SELECT source_id, 'Source', title FROM sources;

-- Project the existing typed data into evidence-backed graph edges. The T04
-- composition views remain unchanged for the transaction exporter.
CREATE VIEW IF NOT EXISTS graph_edge_evidence AS
SELECT r.edge_id, r.from_id, r.to_id, r.predicate, NULL AS scope, e.chunk_id
FROM relations r JOIN relation_evidence e USING (edge_id)
UNION ALL
SELECT relation_id || ':origin', herb_id, taxon_id, 'HAS_ORIGIN', scope, chunk_id
FROM herb_origins
UNION ALL
SELECT relation_id || ':part', herb_id, part_id, 'HAS_MEDICINAL_PART', scope, chunk_id
FROM herb_origins WHERE part_id IS NOT NULL
UNION ALL
SELECT relation_id, herb_id, topic_id, 'HAS_TOPIC', scope, chunk_id FROM herb_topics
UNION ALL
SELECT p.relation_id, p.first_id, p.second_id, 'CAUTION_WITH',
       json_extract(f.value_json, '$.scope'), e.chunk_id
FROM caution_pairs p
JOIN facts f USING (fact_id)
JOIN fact_evidence e USING (fact_id)
WHERE f.field = 'cautions';
