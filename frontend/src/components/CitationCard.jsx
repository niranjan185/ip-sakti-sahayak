import React, { useState } from 'react';
import { BookOpen, Globe, Landmark, ChevronDown, ChevronUp } from 'lucide-react';

export default function CitationCard({ citation, index }) {
  const [expanded, setExpanded] = useState(false);

  if (!citation) return null;

  const isClassical = Boolean(citation.volume || citation.monograph_id || citation.reference_page);
  const isInternational = citation.jurisdiction === 'INTERNATIONAL';

  const cardClass = isClassical
    ? 'citation-classical'
    : isInternational
    ? 'citation-intl'
    : 'citation-india';

  const PillIcon = isClassical ? BookOpen : isInternational ? Globe : Landmark;
  const pillText = isClassical
    ? 'Classical Pharmacopoeia'
    : isInternational
    ? 'International'
    : 'India';

  const pillClass = isClassical
    ? 'jur-pill-classical'
    : isInternational
    ? 'jur-pill-intl'
    : 'jur-pill-india';

  return (
    <div className={`citation-card ${cardClass}`}>
      <div
        className="citation-card-header"
        onClick={() => setExpanded(!expanded)}
        role="button"
        tabIndex={0}
        aria-expanded={expanded}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            setExpanded(!expanded);
          }
        }}
      >
        <div className="citation-header-left">
          {index !== undefined && <span className="citation-index">[{index + 1}]</span>}
          <span className="citation-doc-title">
            {citation.title || citation.source_title || 'Pharmacopoeial Reference'}
          </span>
          <span className="citation-section-badge">{citation.section_ref || citation.monograph_id}</span>
          <span className={`citation-jur-pill ${pillClass}`}>
            <PillIcon size={12} strokeWidth={2} aria-hidden="true" />
            <span>{pillText}</span>
          </span>
          {citation.reference_page && (
            <span className="citation-page-badge">p. {citation.reference_page}</span>
          )}
        </div>
        <span className="citation-toggle-icon" aria-hidden="true">
          {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </span>
      </div>

      {expanded && (
        <div className="citation-details">
          {isClassical ? (
            <>
              <div className="citation-row">
                <span className="citation-label">Pharmacopoeial Volume</span>
                <span className="citation-val"><strong>{citation.volume}</strong></span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Monograph Pinpoint</span>
                <span className="citation-val font-mono">{citation.section_ref}</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Verified Reference Page</span>
                <span className="citation-val">Page {citation.reference_page} ({citation.edition_year} Edition)</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Issuing Authority</span>
                <span className="citation-val">{citation.authority || 'PCIM&H, Ministry of Ayush'}</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Canonical Provenance Tag</span>
                <code className="citation-ref-tag">{citation.formatted_ref}</code>
              </div>
            </>
          ) : (
            <>
              <div className="citation-row">
                <span className="citation-label">Legal Jurisdiction</span>
                <span className="citation-val">
                  <strong>{citation.jurisdiction}</strong>
                  {citation.legal_context ? ` (${citation.legal_context})` : ''}
                </span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Issuing Authority</span>
                <span className="citation-val">{citation.authority}</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Canonical Doc ID</span>
                <span className="citation-val font-mono">{citation.document_id}</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Version / Amendment</span>
                <span className="citation-val font-mono">{citation.version_id}</span>
              </div>
              <div className="citation-row">
                <span className="citation-label">Canonical Provenance</span>
                <code className="citation-ref-tag">{citation.formatted_ref}</code>
              </div>
              <div className="citation-row">
                <span className="citation-label">Source Verification</span>
                <span className="citation-val">
                  {citation.source_url ? (
                    <a
                      href={citation.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="citation-link"
                    >
                      Verify Official Document Source
                    </a>
                  ) : (
                    <span className="unmapped-url">
                      Verified against official instrument text in local corpus
                    </span>
                  )}
                </span>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
