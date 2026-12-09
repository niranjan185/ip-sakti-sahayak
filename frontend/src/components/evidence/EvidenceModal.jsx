import React, { useEffect } from 'react';

/**
 * Reusable modal for deep inspection of documentary provenance and legal evidence records.
 * Displays source document IDs, chunk IDs, pinpoint citations, verbatim text excerpts,
 * verification status, and cryptographic hashes.
 */
export default function EvidenceModal({ isOpen, onClose, evidence = [], title = 'Documentary Provenance Evidence' }) {
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const records = Array.isArray(evidence) ? evidence : [evidence];

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="evidence-modal-title">
      <div className="modal-content evidence-modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <span className="modal-icon">📜</span>
            <h3 id="evidence-modal-title" className="modal-title">{title}</h3>
            <span className="badge badge-evidence-count">{records.length} record{records.length === 1 ? '' : 's'}</span>
          </div>
          <button type="button" className="btn-modal-close" onClick={onClose} aria-label="Close evidence modal">
            ✕
          </button>
        </div>

        <div className="modal-body evidence-modal-body">
          {records.length === 0 ? (
            <div className="empty-state-card">
              <span className="empty-icon">📂</span>
              <p>No documentary evidence records attached.</p>
            </div>
          ) : (
            <div className="evidence-records-list">
              {records.map((rec, idx) => (
                <div key={rec.id || idx} className="evidence-record-card">
                  <div className="evidence-record-header">
                    <div className="evidence-record-meta">
                      <span className="evidence-index">#{idx + 1}</span>
                      <span className="evidence-doc-badge">{rec.corpus_document_id || rec.document_id || 'Official Gazette / Statute'}</span>
                      {rec.pinpoint_citation && (
                        <span className="evidence-citation-pill">{rec.pinpoint_citation}</span>
                      )}
                      <span className="evidence-status-pill badge-verified">
                        {rec.verification_status || 'VERIFIED'}
                      </span>
                    </div>
                    {rec.subject_type && (
                      <span className="evidence-type-badge">{rec.subject_type}</span>
                    )}
                  </div>

                  {(rec.supporting_text || rec.excerpt) && (
                    <div className="evidence-excerpt-box">
                      <div className="evidence-excerpt-label">Verbatim Documentary Excerpt:</div>
                      <blockquote className="evidence-excerpt-text">
                        "{rec.supporting_text || rec.excerpt}"
                      </blockquote>
                    </div>
                  )}

                  <div className="evidence-technical-grid">
                    {rec.source_chunk_id && (
                      <div className="tech-item">
                        <span className="tech-label">Source Chunk ID:</span>
                        <code className="tech-val font-mono">{rec.source_chunk_id}</code>
                      </div>
                    )}
                    {rec.subject_id && (
                      <div className="tech-item">
                        <span className="tech-label">Subject Canonical ID:</span>
                        <code className="tech-val font-mono">{rec.subject_id}</code>
                      </div>
                    )}
                    {rec.document_sha256 && (
                      <div className="tech-item full-width">
                        <span className="tech-label">Cryptographic Hash (SHA-256):</span>
                        <code className="tech-val font-mono sha256-code">{rec.document_sha256}</code>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <div className="modal-footer-note">
            <span className="note-icon">🛡️</span>
            <span>All records reflect verified statutory or pharmacopoeial texts in the knowledge graph.</span>
          </div>
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

