-- Duplicate detection by content. The file hash already exists: document_versions.checksum_sha256.
-- normalized_text_sha256 identifies documents with the same text in different files.
-- A version with index_status 'duplicate' is stored but not indexed; duplicate_of_document_id is the original.

ALTER TABLE document_versions
    ADD COLUMN normalized_text_sha256   text,
    ADD COLUMN duplicate_of_document_id uuid REFERENCES documents(id) ON DELETE SET NULL;

ALTER TABLE document_versions DROP CONSTRAINT document_versions_index_status_check;
ALTER TABLE document_versions ADD CONSTRAINT document_versions_index_status_check
    CHECK (index_status IN ('pending', 'indexing', 'published', 'superseded', 'failed', 'cancelled', 'duplicate'));

CREATE INDEX document_versions_text_hash_idx ON document_versions (workspace_id, normalized_text_sha256)
    WHERE normalized_text_sha256 IS NOT NULL;
CREATE INDEX document_versions_duplicate_of_idx ON document_versions (duplicate_of_document_id)
    WHERE duplicate_of_document_id IS NOT NULL;
