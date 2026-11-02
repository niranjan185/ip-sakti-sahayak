import React, { useState } from 'react';

export default function CitationCard({ citation, index }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="citation-card">
      <div 
        className="citation-card-header" 
        onClick={() => setExpanded(!expanded)}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setExpanded(!expanded); }}
      >
        <div className="citation-header-left">
          <span className="citation-index">[{index + 1}]</span>
          <span className="citation-doc-title">{citation.title}</span>
          <span className="citation-section-badge">{citation.section_ref}</span>
        </div>
        <span className="citation-toggle-icon">{expanded ? '▲' : '▼'}</span>
      </div>

      {expanded && (
        <div className="citation-details">
          <div className="citation-row">
            <span className="citation-label">Issuing Authority:</span>
            <span className="citation-val">{citation.authority}</span>
          </div>
          <div className="citation-row">
            <span className="citation-label">Document ID:</span>
            <span className="citation-val font-mono">{citation.document_id}</span>
          </div>
          <div className="citation-row">
            <span className="citation-label">Version ID:</span>
            <span className="citation-val font-mono">{citation.version_id}</span>
          </div>
          <div className="citation-row">
            <span className="citation-label">Canonical Provenance Tag:</span>
            <code className="citation-ref-tag">{citation.formatted_ref}</code>
          </div>
          {citation.source_url && (
            <div className="citation-row">
              <span className="citation-label">Official Link:</span>
              <a 
                href={citation.source_url} 
                target="_blank" 
                rel="noopener noreferrer" 
                className="citation-link"
              >
                View Gazette Source ↗
              </a>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
