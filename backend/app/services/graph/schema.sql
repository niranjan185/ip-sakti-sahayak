-- ============================================================================
-- IP-SAKTI Sahayak — Legal Knowledge Graph Schema (v2.0.0)
-- Standard-Library SQLite3 DDL with Foreign Keys, WAL Mode, and Constraints
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Schema Versioning Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg_schema_version (
    version             INTEGER PRIMARY KEY,
    applied_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    description         TEXT NOT NULL
);

-- ----------------------------------------------------------------------------
-- 2. Nodes Table (17 Canonical Entity Types)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg_nodes (
    id                  TEXT PRIMARY KEY,
    node_type           TEXT NOT NULL,
    canonical_name      TEXT NOT NULL,
    display_name        TEXT NOT NULL,
    jurisdiction        TEXT NOT NULL,
    attributes_json     TEXT NOT NULL DEFAULT '{}',
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    CHECK (node_type IN (
        'LEGAL_INSTRUMENT', 'ACT', 'SECTION', 'SUBSECTION', 'CLAUSE',
        'RULE', 'SUB_RULE', 'SCHEDULE', 'NOTIFICATION', 'GOVERNING_BODY',
        'FORM', 'CLASSICAL_TEXT', 'CLASSICAL_CHAPTER', 'CLASSICAL_VERSE_OR_REFERENCE',
        'FORMULATION', 'BOTANICAL_ENTITY', 'JURISDICTION'
    )),
    CHECK (jurisdiction IN ('IN', 'INTL', 'WIPO', 'COMPARATIVE', 'UNKNOWN'))
);

CREATE INDEX IF NOT EXISTS idx_nodes_type ON kg_nodes(node_type);
CREATE INDEX IF NOT EXISTS idx_nodes_jurisdiction ON kg_nodes(jurisdiction);
CREATE INDEX IF NOT EXISTS idx_nodes_canonical_name ON kg_nodes(canonical_name);

-- ----------------------------------------------------------------------------
-- 3. Edges Table (18 Canonical Stored Relationship Types)
-- Note: EFFECTIVE_FROM is stored as attributes in kg_temporal_validity.
-- AMENDED_BY is queried as the inverse of canonical AMENDS edges.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg_edges (
    id                  TEXT PRIMARY KEY,
    source_id           TEXT NOT NULL,
    target_id           TEXT NOT NULL,
    relationship_type   TEXT NOT NULL,
    relationship_category TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_id) REFERENCES kg_nodes(id) ON DELETE CASCADE,
    FOREIGN KEY (target_id) REFERENCES kg_nodes(id) ON DELETE CASCADE,
    CHECK (source_id != target_id),
    CHECK (relationship_type IN (
        'HAS_SECTION', 'HAS_SUBSECTION', 'HAS_CLAUSE', 'HAS_RULE', 'HAS_SUB_RULE',
        'HAS_SCHEDULE', 'AMENDS', 'IMPLEMENTED_BY', 'ISSUED_BY',
        'GOVERNED_BY', 'ADMINISTERED_BY', 'PRESCRIBES_FORM', 'REFERENCES',
        'BELONGS_TO_TEXT', 'CONTAINS_FORMULATION', 'CONTAINS_BOTANICAL_ENTITY',
        'APPLIES_IN_JURISDICTION', 'SUPERSEDES'
    )),
    CHECK (relationship_category IN ('STATUTORY', 'ADMINISTRATIVE', 'DOCUMENTARY', 'CONTEXTUAL')),
    CHECK (verification_status IN ('VERIFIED', 'PROVISIONAL_STAGED', 'UNVERIFIED', 'QUARANTINED')),
    UNIQUE (source_id, target_id, relationship_type)
);

CREATE INDEX IF NOT EXISTS idx_edges_source ON kg_edges(source_id, relationship_type);
CREATE INDEX IF NOT EXISTS idx_edges_target ON kg_edges(target_id, relationship_type);
CREATE INDEX IF NOT EXISTS idx_edges_type ON kg_edges(relationship_type);
CREATE INDEX IF NOT EXISTS idx_edges_status ON kg_edges(verification_status);

-- ----------------------------------------------------------------------------
-- 4. Provenance Table (Documentary Evidence Traceability)
-- Polymorphic subject_id references either a node or an edge with referential
-- integrity validated at the application service layer.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg_provenance (
    id                  TEXT PRIMARY KEY,
    subject_id          TEXT NOT NULL,
    subject_type        TEXT NOT NULL,
    corpus_document_id  TEXT NOT NULL,
    document_sha256     TEXT NOT NULL,
    source_chunk_id     TEXT NOT NULL,
    source_page_start   INTEGER,
    source_page_end     INTEGER,
    pinpoint_citation   TEXT NOT NULL,
    supporting_text     TEXT NOT NULL,
    extraction_method   TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    verified_by         TEXT NOT NULL,
    last_verified_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
    confidence_tier     TEXT NOT NULL DEFAULT 'STATUTORY_CERTAINTY',
    CHECK (subject_type IN ('NODE', 'EDGE')),
    CHECK (extraction_method IN ('DETERMINISTIC_PARSED', 'EXPLICIT_CROSS_REFERENCE', 'HUMAN_AUDITED')),
    CHECK (verification_status IN ('VERIFIED', 'PROVISIONAL_STAGED', 'UNVERIFIED', 'QUARANTINED')),
    CHECK (confidence_tier IN ('STATUTORY_CERTAINTY', 'ADMINISTRATIVE_CERTAINTY', 'DOCUMENTARY_INFERRED'))
);

CREATE INDEX IF NOT EXISTS idx_provenance_subject ON kg_provenance(subject_id, subject_type);
CREATE INDEX IF NOT EXISTS idx_provenance_chunk ON kg_provenance(source_chunk_id);
CREATE INDEX IF NOT EXISTS idx_provenance_status ON kg_provenance(verification_status);

-- ----------------------------------------------------------------------------
-- 5. Temporal Validity Table (Lifecycle Tracking & Point-in-Time Support)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg_temporal_validity (
    id                  TEXT PRIMARY KEY,
    subject_id          TEXT NOT NULL,
    publication_date    TEXT,
    enactment_date      TEXT,
    commencement_date   TEXT,
    effective_from      TEXT NOT NULL,
    effective_until     TEXT,
    amendment_date      TEXT,
    supersession_date   TEXT,
    repeal_date         TEXT,
    temporal_status     TEXT NOT NULL DEFAULT 'UNKNOWN',
    version_id          TEXT,
    parent_version_id   TEXT,
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES kg_nodes(id) ON DELETE CASCADE,
    CHECK (temporal_status IN (
        'ENACTED', 'COMMENCED', 'ACTIVE', 'AMENDED', 'SUPERSEDED', 'REPEALED', 'UNKNOWN'
    ))
);

CREATE INDEX IF NOT EXISTS idx_temporal_subject ON kg_temporal_validity(subject_id);
CREATE INDEX IF NOT EXISTS idx_temporal_status ON kg_temporal_validity(temporal_status);
CREATE INDEX IF NOT EXISTS idx_temporal_dates ON kg_temporal_validity(effective_from, effective_until);
