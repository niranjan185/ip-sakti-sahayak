import React, { useState, useEffect } from 'react';
import { fetchEntityDetails, fetchEntityRelationships } from '../../services/graphApi';

export default function EntityDetailsPanel({
  entityId,
  onSelectEntity,
  onOpenInGraph,
  onViewEvidence,
  onViewAmendments,
  onCheckTemporal,
}) {
  const [entityData, setEntityData] = useState(null);
  const [relationshipsData, setRelationshipsData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  useEffect(() => {
    if (!entityId) {
      setEntityData(null);
      setRelationshipsData(null);
      setErrorMessage(null);
      return;
    }

    let isMounted = true;
    setIsLoading(true);
    setErrorMessage(null);

    Promise.all([
      fetchEntityDetails(entityId),
      fetchEntityRelationships(entityId, { limit: 15, direction: 'both' }).catch(() => null),
    ])
      .then(([entityRes, relsRes]) => {
        if (!isMounted) return;
        setEntityData(entityRes);
        setRelationshipsData(relsRes);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.error('Failed to load entity details:', err);
        setErrorMessage(err.message || 'Failed to fetch entity details.');
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [entityId]);

  if (!entityId) {
    return (
      <div className="entity-details-empty-state">
        <span className="empty-icon">👈</span>
        <h4>No Entity Selected</h4>
        <p>Select a node in the Graph Visualizer or search for an entity to inspect its metadata, relationships, and verified provenance.</p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="entity-details-loading">
        <div className="spinner"></div>
        <span>Loading canonical entity <code>{entityId}</code>...</span>
      </div>
    );
  }

  if (errorMessage) {
    return (
      <div className="api-error-card" role="alert">
        <span className="error-icon">⚠️</span>
        <div className="error-body">
          <strong>Entity Lookup Failed:</strong> {errorMessage}
          <div className="error-sub">Entity ID: <code>{entityId}</code></div>
        </div>
      </div>
    );
  }

  if (!entityData) return null;

  const temporalStatus = entityData.temporal_validity?.temporal_status;
  const isTemporalActive = temporalStatus === 'ACTIVE';
  const isTemporalUnknown = temporalStatus === 'UNKNOWN';

  const temporalBadgeClass = isTemporalActive
    ? 'badge-status-active'
    : isTemporalUnknown
    ? 'badge-status-unknown'
    : 'badge-status-inactive';

  return (
    <div className="entity-details-panel">
      {/* Header */}
      <div className="entity-panel-header">
        <div className="entity-header-top">
          <span className="badge badge-node-type">{entityData.node_type}</span>
          <span className="badge badge-jurisdiction">{entityData.jurisdiction}</span>
          {entityData.temporal_validity && (
            <span className={`badge ${temporalBadgeClass}`}>
              {isTemporalUnknown ? '⏱️ UNKNOWN Status' : isTemporalActive ? '✓ ACTIVE' : '✕ INACTIVE'}
            </span>
          )}
        </div>

        <h3 className="entity-display-name">
          {entityData.display_name || entityData.canonical_name}
        </h3>
        <code className="entity-id-tag font-mono">{entityData.id}</code>
      </div>

      {/* Quick Action Navigation Bar */}
      <div className="entity-panel-actions">
        <button
          type="button"
          className="btn-panel-action"
          onClick={() => onOpenInGraph && onOpenInGraph(entityData.id)}
          title="Visualize 1-2 hop neighborhood in Graph"
        >
          🕸️ Traverse Graph
        </button>
        <button
          type="button"
          className="btn-panel-action"
          onClick={() => onViewAmendments && onViewAmendments(entityData.id)}
          title="Inspect statutory amendments"
        >
          📜 Amendments
        </button>
        <button
          type="button"
          className="btn-panel-action"
          onClick={() => onCheckTemporal && onCheckTemporal(entityData.id)}
          title="Evaluate point-in-time statutory status"
        >
          ⏱️ Temporal Status
        </button>
        {entityData.provenance && entityData.provenance.length > 0 && (
          <button
            type="button"
            className="btn-panel-action btn-panel-evidence"
            onClick={() =>
              onViewEvidence &&
              onViewEvidence(entityData.provenance, `Evidence for ${entityData.canonical_name}`)
            }
          >
            🛡️ Evidence ({entityData.provenance.length})
          </button>
        )}
      </div>

      {/* Attributes Section */}
      {entityData.attributes && Object.keys(entityData.attributes).length > 0 && (
        <div className="entity-section">
          <h4 className="section-heading">Attributes & Metadata</h4>
          <div className="attributes-table-wrapper">
            <table className="attributes-table">
              <tbody>
                {Object.entries(entityData.attributes).map(([key, val]) => (
                  <tr key={key}>
                    <td className="attr-key font-mono">{key}</td>
                    <td className="attr-val">
                      {typeof val === 'object' ? JSON.stringify(val) : String(val)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Temporal Lifecycle Section */}
      {entityData.temporal_validity && (
        <div className="entity-section">
          <h4 className="section-heading">Temporal Lifecycle Record</h4>
          <div className="temporal-summary-card">
            <div className="temporal-row">
              <span className="temp-label">Statutory Status:</span>
              <span className={`badge ${temporalBadgeClass}`}>
                {entityData.temporal_validity.temporal_status}
              </span>
            </div>
            <div className="temporal-row">
              <span className="temp-label">Effective From:</span>
              <span className="temp-val font-mono">
                {entityData.temporal_validity.effective_from || 'Not Specified'}
              </span>
            </div>
            {entityData.temporal_validity.effective_to && (
              <div className="temporal-row">
                <span className="temp-label">Effective To:</span>
                <span className="temp-val font-mono">{entityData.temporal_validity.effective_to}</span>
              </div>
            )}
            {entityData.temporal_validity.evidence && (
              <div className="temporal-evidence-row">
                <span className="temp-label">Statutory Evidence:</span>
                <blockquote className="temp-evidence-quote">
                  "{entityData.temporal_validity.evidence}"
                </blockquote>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Connected Relationships Quick Links */}
      {relationshipsData && relationshipsData.relationships && relationshipsData.relationships.length > 0 && (
        <div className="entity-section">
          <div className="section-heading-row">
            <h4 className="section-heading">Connected Relationships</h4>
            <span className="count-badge">{relationshipsData.total} verified</span>
          </div>

          <div className="relationships-mini-list">
            {relationshipsData.relationships.map((rel, idx) => {
              const isOutgoing = rel.direction === 'outgoing';
              return (
                <div key={rel.relationship_id || idx} className="rel-mini-card">
                  <div className="rel-mini-header">
                    <span className={`rel-direction-indicator ${isOutgoing ? 'dir-out' : 'dir-in'}`}>
                      {isOutgoing ? '➔ OUTGOING' : '⬅ INCOMING'}
                    </span>
                    <span className="rel-predicate-badge">{rel.predicate}</span>
                  </div>

                  <div className="rel-mini-target">
                    <span className="target-name">
                      {rel.other_node.display_name || rel.other_node.canonical_name}
                    </span>
                    <code className="target-id font-mono">{rel.other_node.id}</code>
                  </div>

                  <div className="rel-mini-actions">
                    <button
                      type="button"
                      className="btn-link-action"
                      onClick={() => onSelectEntity && onSelectEntity(rel.other_node.id)}
                    >
                      Inspect Node ➔
                    </button>
                    {rel.provenance && rel.provenance.length > 0 && (
                      <button
                        type="button"
                        className="btn-evidence-micro"
                        onClick={() =>
                          onViewEvidence &&
                          onViewEvidence(
                            rel.provenance,
                            `Evidence: ${rel.predicate} between ${entityData.canonical_name} and ${rel.other_node.canonical_name}`
                          )
                        }
                      >
                        🛡️ Provenance ({rel.provenance.length})
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Provenance Excerpt Banner */}
      {entityData.provenance && entityData.provenance.length > 0 && (
        <div className="entity-section">
          <div className="section-heading-row">
            <h4 className="section-heading">Documentary Provenance</h4>
            <span className="badge badge-verified">VERIFIED</span>
          </div>
          <div className="provenance-preview-card">
            <div className="prov-preview-meta">
              <span>Doc: <strong>{entityData.provenance[0].corpus_document_id || entityData.provenance[0].document_id}</strong></span>
              {entityData.provenance[0].pinpoint_citation && (
                <span> | Citation: <strong>{entityData.provenance[0].pinpoint_citation}</strong></span>
              )}
            </div>
            {(entityData.provenance[0].supporting_text || entityData.provenance[0].excerpt) && (
              <blockquote className="prov-preview-excerpt">
                "{(entityData.provenance[0].supporting_text || entityData.provenance[0].excerpt).slice(0, 200)}..."
              </blockquote>
            )}
            <button
              type="button"
              className="btn btn-outline-secondary btn-sm"
              onClick={() =>
                onViewEvidence &&
                onViewEvidence(entityData.provenance, `Evidence for ${entityData.canonical_name}`)
              }
            >
              View Full Provenance Records ({entityData.provenance.length}) ➔
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

