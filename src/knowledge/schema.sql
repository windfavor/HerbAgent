CREATE TABLE IF NOT EXISTS knowledge_snapshot (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    graph_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS herbs (
    herb_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS herb_route_ids (
    route_id TEXT PRIMARY KEY NOT NULL,
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id)
);

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL,
    edition TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('classic_original', 'modern_commentary', 'modern_reference')),
    publisher TEXT NOT NULL,
    publication_url TEXT NOT NULL,
    license_name TEXT NOT NULL,
    license_url TEXT NOT NULL,
    verified_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id TEXT PRIMARY KEY NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources (source_id),
    locator_label TEXT NOT NULL,
    locator_anchor TEXT NOT NULL CHECK (locator_anchor LIKE 'https://%'),
    excerpt TEXT NOT NULL,
    content_sha256 TEXT NOT NULL CHECK (length(content_sha256) = 64),
    license_status TEXT NOT NULL CHECK (license_status IN ('verified_for_display', 'withdrawn'))
);

CREATE TABLE IF NOT EXISTS taxa (
    taxon_id TEXT PRIMARY KEY NOT NULL,
    botanical_name TEXT NOT NULL,
    scientific_name TEXT
);

CREATE TABLE IF NOT EXISTS parts (
    part_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS herb_origins (
    relation_id TEXT PRIMARY KEY NOT NULL,
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id),
    taxon_id TEXT NOT NULL REFERENCES taxa (taxon_id),
    part_id TEXT REFERENCES parts (part_id),
    material_state TEXT NOT NULL CHECK (material_state IN ('fresh', 'dried', 'processed', 'unknown')),
    scope TEXT,
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id)
);

CREATE TABLE IF NOT EXISTS facts (
    fact_id TEXT PRIMARY KEY NOT NULL,
    herb_id TEXT NOT NULL REFERENCES herbs (herb_id),
    field TEXT NOT NULL CHECK (field IN ('properties', 'effects', 'cautions', 'authenticity_guide', 'harvest_season')),
    value_json TEXT NOT NULL CHECK (json_valid(value_json))
);

CREATE TABLE IF NOT EXISTS fact_evidence (
    fact_id TEXT NOT NULL REFERENCES facts (fact_id),
    chunk_id TEXT NOT NULL REFERENCES chunks (chunk_id),
    PRIMARY KEY (fact_id, chunk_id)
);
