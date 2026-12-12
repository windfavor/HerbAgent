CREATE TABLE IF NOT EXISTS formulas (
    formula_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id)
);

CREATE TABLE IF NOT EXISTS formula_items (
    item_id TEXT PRIMARY KEY NOT NULL,
    formula_id TEXT NOT NULL REFERENCES formulas (formula_id),
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id),
    position INTEGER NOT NULL CHECK (position >= 1),
    raw_name TEXT NOT NULL,
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id),
    UNIQUE (formula_id, position)
);

CREATE VIEW IF NOT EXISTS relations AS
SELECT DISTINCT formula_id || ':contains:' || herb_id AS edge_id,
       formula_id AS from_id, herb_id AS to_id, 'CONTAINS' AS predicate
FROM formula_items;

CREATE VIEW IF NOT EXISTS relation_evidence AS
SELECT DISTINCT formula_id || ':contains:' || herb_id AS edge_id, chunk_id
FROM formula_items;
