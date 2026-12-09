import React, { useState, useEffect } from 'react';
import { fetchEntityRelationships } from '../../services/graphApi';

const COMMON_RELATIONSHIP_TYPES = [
  'ALL',
  'HAS_SECTION',
  'AMENDS',
  'DEFINES',
  'REGULATES',
  'EXCLUDES',
  'REQUIRES_APPROVAL',
  'CITES',
  'PART_OF',
  'CONTAINS',
];

export default function RelationshipExplorer({
  initialEntityId = 'act:in-patents-1970',
  onSelectEntity,
  onOpenInGraph,
  onViewEvidence,
}) {
  const [entityId, setEntityId] = useState(initialEntityId);
  const [inputEntityId, setInputEntityId] = useState(initialEntityId);
  const [selectedRelType, setSelectedRelType] = useState('ALL');
  const [direction, setDirection] = useState('both');
  const [jurisdiction, setJurisdiction] = useState('ALL');
  const [limit, setLimit] = useState(15);
  const [offset, setOffset] = useState(0);

  const [relationshipsData, setRelationshipsData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  useEffect(() => {
    if (initialEntityId && initialEntityId !== entityId) {
      setEntityId(initialEntityId);
      setInputEntityId(initialEntityId);
      setOffset(0);
    }
  }, [initialEntityId, entityId]);

  useEffect(() => {
    if (!entityId || !entityId.trim()) return;

    let isMounted = true;
    setIsLoading(true);
    setErrorMessage(null);

    fetchEntityRelationships(entityId.trim(), {
      relationshipType: selectedRelType === 'ALL' ? null : selectedRelType,
      direction,
      jurisdiction: jurisdiction === 'ALL' ? null : jurisdiction,
      limit,
      offset,
    })
      .then((data) => {
        if (!isMounted) return;
        setRelationshipsData(data);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.error('Relationship fetch error:', err);
        setErrorMessage(err.message || 'Failed to load relationships.');
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [entityId, selectedRelType, direction, jurisdiction, limit, offset]);

  const handleApplyEntity = (e) => {
    if (e) e.preventDefault();
    if (inputEntityId.trim() && inputEntityId.trim() !== entityId) {
      setEntityId(inputEntityId.trim());
      setOffset(0);
    }
  };

  const handlePrevPage = () => {
    setOffset((prev) => Math.max(0, prev - limit));
  };

  const handleNextPage = () => {
    if (relationshipsData && offset + limit < relationshipsData.total) {
      setOffset((prev) => prev + limit);
    }
  };

  const total = relationshipsData ? relationshipsData.total : 0;
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div className="relationship-explorer-container">
      {/* Top Filter and Search Bar */}
      <div className="rel-filter-panel-card">
        <div className="panel-header">
          <div className="panel-title-group">
            <span className="panel-icon">🔗</span>
            <h3 className="panel-title">Verified Relationship Explorer</h3>
          </div>
          <span className="panel-subtitle">
            Inspect verified 1-hop statutory and taxonomic connections with supporting documentary evidence.
          </span>
        </div>

        <form onSubmit={handleApplyEntity} className="rel-controls-form">
          <div className="rel-form-row">
            <div className="form-group rel-entity-input-group">
              <label htmlFor="rel-subject-entity">Subject Entity ID</label>
              <div className="input-with-button">
                <input
                  id="rel-subject-entity"
                  type="text"
                  className="form-control font-mono"
                  placeholder="e.g. act:in-patents-1970, sec:in-bda-2002-s3"
                  value={inputEntityId}
                  onChange={(e) => setInputEntityId(e.target.value)}
                  disabled={isLoading}
                />
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isLoading || !inputEntityId.trim()}
                >
                  Load
                </button>
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="rel-type-select">Predicate Type</label>
              <select
                id="rel-type-select"
                className="form-control form-select"
                value={selectedRelType}
                onChange={(e) => {
                  setSelectedRelType(e.target.value);
                  setOffset(0);
                }}
                disabled={isLoading}
              >
                {COMMON_RELATIONSHIP_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="rel-direction-select">Direction</label>
              <select
                id="rel-direction-select"
                className="form-control form-select"
                value={direction}
                onChange={(e) => {
                  setDirection(e.target.value);
                  setOffset(0);
                }}
                disabled={isLoading}
              >
                <option value="both">Both (Incoming & Outgoing)</option>
                <option value="outgoing">Outgoing (Subject ➔ Target)</option>
                <option value="incoming">Incoming (Source ➔ Subject)</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="rel-jurisdiction-select">Jurisdiction</label>
              <select
                id="rel-jurisdiction-select"
                className="form-control form-select"
                value={jurisdiction}
                onChange={(e) => {
                  setJurisdiction(e.target.value);
                  setOffset(0);
                }}
                disabled={isLoading}
              >
                <option value="ALL">All Jurisdictions</option>
                <option value="IN">IN (India Domestic)</option>
                <option value="INT">INT (International Treaties)</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="rel-limit-select">Per Page</label>
              <select
                id="rel-limit-select"
                className="form-control form-select"
                value={limit}
                onChange={(e) => {
                  setLimit(Number(e.target.value));
                  setOffset(0);
                }}
                disabled={isLoading}
              >
                <option value="10">10</option>
                <option value="15">15</option>
                <option value="25">25</option>
                <option value="50">50</option>
              </select>
            </div>
          </div>
        </form>
      </div>

      {/* Error state */}
      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Relationship Query Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {/* Loading state */}
      {isLoading && (
        <div className="rel-loading-indicator">
          <div className="spinner"></div>
          <span>Retrieving verified relationships for <code>{entityId}</code>...</span>
        </div>
      )}

      {/* Results view */}
      {relationshipsData && !isLoading && (
        <div className="rel-results-section">
          <div className="rel-results-header">
            <div className="results-count-text">
              Showing <strong>{relationshipsData.relationships.length}</strong> of{' '}
              <strong>{total}</strong> verified relationship{total === 1 ? '' : 's'} for{' '}
              <code className="font-mono">{entityId}</code>
            </div>

            {total > limit && (
              <div className="rel-pagination-controls">
                <button
                  type="button"
                  className="btn-page-nav"
                  onClick={handlePrevPage}
                  disabled={offset === 0 || isLoading}
                >
                  ◀ Prev
                </button>
                <span className="page-indicator">
                  Page {currentPage} of {totalPages}
                </span>
                <button
                  type="button"
                  className="btn-page-nav"
                  onClick={handleNextPage}
                  disabled={offset + limit >= total || isLoading}
                >
                  Next ▶
                </button>
              </div>
            )}
          </div>

          {relationshipsData.relationships.length === 0 ? (
            <div className="empty-results-card">
              <span className="empty-icon">🔗</span>
              <h4>No Relationships Match Selected Filters</h4>
              <p>No verified relationships found matching the selected type or direction. Try setting Predicate to ALL or Direction to Both.</p>
            </div>
          ) : (
            <div className="relationships-grid">
              {relationshipsData.relationships.map((rel, idx) => {
                const isOutgoing = rel.direction === 'outgoing';
                const other = rel.other_node;
                return (
                  <div key={rel.relationship_id || idx} className="relationship-card">
                    <div className="rel-card-header">
                      <div className="rel-predicate-pill-group">
                        <span className={`badge-direction ${isOutgoing ? 'badge-out' : 'badge-in'}`}>
                          {isOutgoing ? '➔ OUTGOING' : '⬅ INCOMING'}
                        </span>
                        <span className="badge badge-rel-type">{rel.predicate}</span>
                        <span className="badge badge-rel-category">{rel.category}</span>
                      </div>
                      <span className="badge badge-verified">VERIFIED</span>
                    </div>

                    <div className="rel-connection-diagram">
                      <div className="node-endpoint node-subject">
                        <span className="endpoint-role">{isOutgoing ? 'Source' : 'Target'}</span>
                        <code className="endpoint-id font-mono">{entityId}</code>
                      </div>
                      <div className="edge-connector-arrow">
                        <span className="arrow-line"></span>
                        <span className="arrow-label">{rel.predicate}</span>
                        <span className="arrow-head">➔</span>
                      </div>
                      <div className="node-endpoint node-other">
                        <span className="endpoint-role">{isOutgoing ? 'Target' : 'Source'}</span>
                        <span className="other-title">
                          {other.display_name || other.canonical_name || other.id}
                        </span>
                        <code className="endpoint-id font-mono">{other.id}</code>
                        <div className="other-meta-tags">
                          <span className="badge-micro-type">{other.node_type}</span>
                          <span className="badge-micro-jur">{other.jurisdiction}</span>
                        </div>
                      </div>
                    </div>

                    <div className="rel-card-footer">
                      <div className="rel-evidence-summary">
                        {rel.provenance && rel.provenance.length > 0 ? (
                          <button
                            type="button"
                            className="btn-view-evidence"
                            onClick={() =>
                              onViewEvidence &&
                              onViewEvidence(
                                rel.provenance,
                                `Evidence: ${rel.predicate} (${entityId} ➔ ${other.id})`
                              )
                            }
                          >
                            🛡️ View Documentary Evidence ({rel.provenance.length} record{rel.provenance.length === 1 ? '' : 's'})
                          </button>
                        ) : (
                          <span className="no-evidence-note">No raw evidence text attached</span>
                        )}
                      </div>

                      <div className="rel-card-actions">
                        <button
                          type="button"
                          className="btn-rel-action"
                          onClick={() => {
                            setInputEntityId(other.id);
                            setEntityId(other.id);
                            setOffset(0);
                            if (onSelectEntity) onSelectEntity(other.id);
                          }}
                          title="Navigate subject to this entity"
                        >
                          Focus Node
                        </button>
                        <button
                          type="button"
                          className="btn-rel-action btn-rel-graph"
                          onClick={() => onOpenInGraph && onOpenInGraph(other.id)}
                          title="Traverse in graph visualizer"
                        >
                          🕸️ Graph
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
