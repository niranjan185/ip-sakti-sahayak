import React, { useState, useEffect } from 'react';
import { fetchEntityAmendments } from '../../services/graphApi';

const AMENDMENT_PRESETS = [
  { label: 'BDA 2002 S. 3 (Amended)', entityId: 'sec:in-bda-2002-s3' },
  { label: 'BDA Amendment Act 2023 (Amending)', entityId: 'act:in-bda-2023' },
  { label: 'Patents Act 1970', entityId: 'act:in-patents-1970' },
  { label: 'BD Rules 2004 R. 13', entityId: 'rule:bd-rules-2024-r13' },
];

export default function AmendmentExplorer({
  initialEntityId = 'sec:in-bda-2002-s3',
  onSelectEntity,
  onOpenInGraph,
  onViewEvidence,
}) {
  const [entityId, setEntityId] = useState(initialEntityId);
  const [inputEntityId, setInputEntityId] = useState(initialEntityId);
  const [amendmentsData, setAmendmentsData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  useEffect(() => {
    if (initialEntityId && initialEntityId !== entityId) {
      setEntityId(initialEntityId);
      setInputEntityId(initialEntityId);
    }
  }, [initialEntityId, entityId]);

  useEffect(() => {
    if (!entityId || !entityId.trim()) return;

    let isMounted = true;
    setIsLoading(true);
    setErrorMessage(null);

    fetchEntityAmendments(entityId.trim())
      .then((data) => {
        if (!isMounted) return;
        setAmendmentsData(data);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.error('Amendment fetch error:', err);
        setErrorMessage(err.message || 'Failed to fetch statutory amendments.');
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [entityId]);

  const handleSubmit = (e) => {
    if (e) e.preventDefault();
    if (inputEntityId.trim() && inputEntityId.trim() !== entityId) {
      setEntityId(inputEntityId.trim());
    }
  };

  return (
    <div className="amendment-explorer-container">
      {/* Search Header Card */}
      <div className="amendment-header-card">
        <div className="panel-header">
          <div className="panel-title-group">
            <span className="panel-icon">📜</span>
            <h3 className="panel-title">Statutory Amendment & Legislative History Explorer</h3>
          </div>
          <span className="panel-subtitle">
            Discovers amending instruments, amended provisions, canonical AMENDS edges, and virtual AMENDED_BY lineage.
          </span>
        </div>

        <form onSubmit={handleSubmit} className="amendment-search-form">
          <div className="form-group">
            <label htmlFor="amendment-entity-id">Statutory Entity ID (Provision or Act)</label>
            <div className="input-with-button">
              <input
                id="amendment-entity-id"
                type="text"
                className="form-control font-mono"
                placeholder="e.g. sec:in-bda-2002-s3 or act:in-bda-2023"
                value={inputEntityId}
                onChange={(e) => setInputEntityId(e.target.value)}
                disabled={isLoading}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={isLoading || !inputEntityId.trim()}
              >
                Inspect Amendments ➔
              </button>
            </div>
          </div>

          <div className="amendment-presets-bar">
            <span className="presets-label">Common Amendment Anchors:</span>
            <div className="preset-chips">
              {AMENDMENT_PRESETS.map((p, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="preset-chip-btn font-mono"
                  onClick={() => {
                    setInputEntityId(p.entityId);
                    setEntityId(p.entityId);
                  }}
                  disabled={isLoading}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
        </form>
      </div>

      {/* Safety Notice: Publication vs Commencement Date */}
      <div className="amendment-safety-banner">
        <span className="safety-icon">ℹ️</span>
        <div className="safety-text">
          <strong>Statutory Governance Principle:</strong> Official Gazette publication dates and statutory commencement dates are legally distinct. Amendment provisions take effect only from the official notification date indicated in the temporal lifecycle record.
        </div>
      </div>

      {/* Error state */}
      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Amendment Query Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {/* Loading state */}
      {isLoading && (
        <div className="amendment-loading-indicator">
          <div className="spinner"></div>
          <span>Querying statutory amendments for <code>{entityId}</code>...</span>
        </div>
      )}

      {/* Results View */}
      {amendmentsData && !isLoading && (
        <div className="amendment-results-section">
          <div className="amendment-summary-bar">
            <span>Subject: <code className="font-mono">{amendmentsData.entity_id}</code></span>
            <span className="badge badge-count">
              {amendmentsData.total_amendments} Amendment Connection{amendmentsData.total_amendments === 1 ? '' : 's'} Found
            </span>
          </div>

          {amendmentsData.amendments.length === 0 ? (
            <div className="empty-results-card">
              <span className="empty-icon">📜</span>
              <h4>No Amendment Connections Found</h4>
              <p>
                No canonical <code>AMENDS</code> or virtual <code>AMENDED_BY</code> relationships are recorded for <code className="font-mono">{entityId}</code> in the knowledge graph.
              </p>
            </div>
          ) : (
            <div className="amendments-timeline-list">
              {amendmentsData.amendments.map((item, idx) => {
                const isIncoming = item.direction === 'incoming_amendment';
                const amendingNode = item.amending_node;
                const amendedNode = item.amended_node;

                return (
                  <div key={idx} className="amendment-timeline-card">
                    <div className="amendment-card-header">
                      <div className="amendment-direction-pill-group">
                        <span className={`badge-amendment-direction ${isIncoming ? 'badge-amended-by' : 'badge-amends'}`}>
                          {isIncoming ? '⬅ VIRTUAL AMENDED_BY' : '➔ CANONICAL AMENDS'}
                        </span>
                        <span className="badge badge-rel-type font-mono">
                          {item.relationship?.relationship_type || 'AMENDS'}
                        </span>
                      </div>
                      <span className="badge badge-verified">VERIFIED</span>
                    </div>

                    <div className="amendment-entities-flow">
                      {/* Amending Entity */}
                      <div className="amendment-entity-box amending-box">
                        <div className="entity-box-role">Enacting Instrument</div>
                        <h4 className="entity-box-title">
                          {amendingNode.display_name || amendingNode.canonical_name || amendingNode.id}
                        </h4>
                        <code className="entity-box-id font-mono">{amendingNode.id}</code>
                        <div className="entity-box-badges">
                          <span className="badge-micro-type">{amendingNode.node_type}</span>
                          <span className="badge-micro-jur">{amendingNode.jurisdiction}</span>
                        </div>
                      </div>

                      {/* Direction Arrow */}
                      <div className="amendment-flow-arrow">
                        <span className="flow-line"></span>
                        <span className="flow-label">
                          {isIncoming ? 'amended this provision' : 'modifies provision'}
                        </span>
                        <span className="flow-icon">➔</span>
                      </div>

                      {/* Amended Entity */}
                      <div className="amendment-entity-box amended-box">
                        <div className="entity-box-role">Target Provision / Instrument</div>
                        <h4 className="entity-box-title">
                          {amendedNode.display_name || amendedNode.canonical_name || amendedNode.id}
                        </h4>
                        <code className="entity-box-id font-mono">{amendedNode.id}</code>
                        <div className="entity-box-badges">
                          <span className="badge-micro-type">{amendedNode.node_type}</span>
                          <span className="badge-micro-jur">{amendedNode.jurisdiction}</span>
                        </div>
                      </div>
                    </div>

                    {/* Temporal Validity Details */}
                    {item.temporal_validity && (
                      <div className="amendment-temporal-strip">
                        <span className="temporal-strip-label">⏱️ Enactment Temporal Validity:</span>
                        <span className="temporal-chip">
                          Effective: <strong>{item.temporal_validity.effective_from || 'Gazette Notification'}</strong>
                        </span>
                        {item.temporal_validity.temporal_status && (
                          <span className="temporal-chip status-chip">
                            Status: <strong>{item.temporal_validity.temporal_status}</strong>
                          </span>
                        )}
                        {item.temporal_validity.evidence && (
                          <span className="temporal-chip-evidence">
                            "{item.temporal_validity.evidence}"
                          </span>
                        )}
                      </div>
                    )}

                    {/* Supporting Documentary Evidence */}
                    <div className="amendment-evidence-row">
                      {item.provenance && item.provenance.length > 0 ? (
                        <div className="evidence-preview-group">
                          <span className="evidence-count-text">
                            🛡️ {item.provenance.length} documentary evidence record{item.provenance.length === 1 ? '' : 's'} verified:
                          </span>
                          <button
                            type="button"
                            className="btn-evidence-link"
                            onClick={() =>
                              onViewEvidence &&
                              onViewEvidence(
                                item.provenance,
                                `Statutory Amendment Evidence: ${amendingNode.canonical_name} ➔ ${amendedNode.canonical_name}`
                              )
                            }
                          >
                            Inspect Excerpts & Citations ➔
                          </button>
                        </div>
                      ) : (
                        <span className="no-evidence-note">No raw text excerpt available</span>
                      )}

                      <div className="amendment-card-actions">
                        <button
                          type="button"
                          className="btn-amend-action"
                          onClick={() => {
                            const target = isIncoming ? amendingNode.id : amendedNode.id;
                            setInputEntityId(target);
                            setEntityId(target);
                            if (onSelectEntity) onSelectEntity(target);
                          }}
                        >
                          Focus {isIncoming ? 'Amending' : 'Amended'} Node
                        </button>
                        <button
                          type="button"
                          className="btn-amend-action btn-amend-graph"
                          onClick={() =>
                            onOpenInGraph &&
                            onOpenInGraph(isIncoming ? amendingNode.id : amendedNode.id)
                          }
                        >
                          🕸️ View in Graph
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
