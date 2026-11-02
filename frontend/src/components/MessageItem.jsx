import React from 'react';
import CitationCard from './CitationCard';

export default function MessageItem({ message }) {
  if (message.sender === 'user') {
    return (
      <div className="message-wrapper message-user">
        <div className="message-user-bubble">
          <div className="message-header-user">
            <span className="user-icon">👤</span>
            <span className="user-label">Your Inquiry</span>
          </div>
          <div className="message-content">{message.text}</div>
        </div>
      </div>
    );
  }

  // Assistant Response
  const { data } = message;
  const isAbstention = data?.is_abstention ?? false;
  const evidenceIndicator = data?.evidence_indicator || 'Medium';
  const citations = data?.citations || [];
  const disclaimer = data?.disclaimer;

  const indicatorClass = {
    High: 'indicator-high',
    Medium: 'indicator-medium',
    Low: 'indicator-low',
    Abstain: 'indicator-abstain',
  }[evidenceIndicator] || 'indicator-medium';

  return (
    <div className={`message-wrapper message-assistant ${isAbstention ? 'is-abstention' : ''}`}>
      <div className="assistant-card">
        {/* Assistant Card Header */}
        <div className="assistant-card-header">
          <div className="assistant-title-group">
            <span className="assistant-icon">⚖️</span>
            <span className="assistant-label">IP-SAKTI Guidance</span>
            {data?.jurisdiction && (
              <span className="badge-pill badge-jurisdiction-pill">
                {data.jurisdiction}
              </span>
            )}
          </div>
          <div className="assistant-meta-group">
            <span className={`evidence-indicator-badge ${indicatorClass}`}>
              Evidence: {evidenceIndicator}
            </span>
          </div>
        </div>

        {/* Abstention Notice if applicable */}
        {isAbstention && (
          <div className="abstention-banner">
            <div className="abstention-banner-icon">🛡️</div>
            <div className="abstention-banner-text">
              <strong>Safe Abstention Triggered:</strong> The assistant has withheld substantive legal assertion in accordance with statutory verification policies.
            </div>
          </div>
        )}

        {/* Main Answer Text */}
        <div className="assistant-answer-body">
          {data?.answer?.split('\n').map((paragraph, pIdx) => {
            if (!paragraph.trim()) return <div key={pIdx} className="paragraph-spacer" />;
            return (
              <p key={pIdx} className="answer-paragraph">
                {paragraph}
              </p>
            );
          })}
        </div>

        {/* Verified Citations Drawer */}
        {citations.length > 0 && (
          <div className="citations-section">
            <div className="citations-section-header">
              <span className="citations-section-title">
                📚 Verified Statutory & Regulatory Citations ({citations.length})
              </span>
              <span className="citations-subtitle">
                Click reference to inspect document provenance
              </span>
            </div>
            <div className="citations-grid">
              {citations.map((cit, cIdx) => (
                <CitationCard key={cIdx} citation={cit} index={cIdx} />
              ))}
            </div>
          </div>
        )}

        {/* Mandatory Statutory Disclaimer */}
        {disclaimer && (
          <div className="disclaimer-footer">
            <span className="disclaimer-icon">⚠️</span>
            <p className="disclaimer-text">{disclaimer}</p>
          </div>
        )}
      </div>
    </div>
  );
}
