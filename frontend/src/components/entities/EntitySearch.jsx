import React, { useState } from 'react';
import { resolveEntity } from '../../services/graphApi';

const SEARCH_PRESETS = [
  { label: 'Patents S. 3(p)', query: 'Section 3(p)', context: 'Patents Act 1970' },
  { label: 'Ambiguous: Section 3', query: 'Section 3', context: '' },
  { label: 'Ambiguous: Brahmi', query: 'Brahmi', context: '' },
  { label: 'Ambiguous: Shankhapushpi', query: 'Shankhapushpi', context: '' },
  { label: 'BDA S. 6', query: 'Section 6', context: 'Biological Diversity Act' },
  { label: 'BD Rules R. 13', query: 'Rule 13', context: 'Biological Diversity Rules' },
  { label: 'Trikatu Churna', query: 'Trikatu Churna', context: '' },
  { label: 'Act ID: Patents 1970', query: 'act:in-patents-1970', context: '' },
];

export default function EntitySearch({ onSelectEntity, onOpenInGraph }) {
  const [queryText, setQueryText] = useState('');
  const [contextText, setContextText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [searchResponse, setSearchResponse] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    if (!queryText.trim() || isLoading) return;

    setIsLoading(true);
    setErrorMessage(null);
    setSearchResponse(null);

    try {
      const data = await resolveEntity(queryText.trim(), contextText.trim() || null);
      setSearchResponse(data);
    } catch (err) {
      console.error('Entity resolution error:', err);
      setErrorMessage(err.message || 'Failed to resolve entity.');
    } finally {
      setIsLoading(false);
    }
  };

  const applyPreset = (preset) => {
    setQueryText(preset.query);
    setContextText(preset.context || '');
    // Auto-trigger search for fast exploration
    setIsLoading(true);
    setErrorMessage(null);
    setSearchResponse(null);

    resolveEntity(preset.query, preset.context || null)
      .then((data) => setSearchResponse(data))
      .catch((err) => setErrorMessage(err.message || 'Failed to resolve entity.'))
      .finally(() => setIsLoading(false));
  };

  const getNodeTypeBadgeClass = (nodeType) => {
    switch (nodeType) {
      case 'STATUTE':
      case 'ACT':
        return 'badge-type-act';
      case 'SECTION':
        return 'badge-type-section';
      case 'RULE':
        return 'badge-type-rule';
      case 'BOTANICAL_TAXON':
      case 'BOTANICAL':
        return 'badge-type-botanical';
      case 'CLASSICAL_FORMULATION':
      case 'FORMULATION':
        return 'badge-type-formulation';
      case 'INSTITUTION':
      case 'AUTHORITY':
        return 'badge-type-institution';
      default:
        return 'badge-type-default';
    }
  };

  return (
    <div className="entity-search-container">
      <div className="search-panel-card">
        <div className="panel-header">
          <div className="panel-title-group">
            <span className="panel-icon">🔍</span>
            <h3 className="panel-title">Canonical Entity Search & Disambiguation</h3>
          </div>
          <span className="panel-subtitle">
            Resolves statutory sections, rules, botanical taxa, classical formulations, and institutions using ontology matching.
          </span>
        </div>

        <form onSubmit={handleSearch} className="search-form">
          <div className="search-inputs-grid">
            <div className="form-group search-main-input">
              <label htmlFor="entity-query-input">
                Entity Mention, Title, or Canonical ID <span className="required-star">*</span>
              </label>
              <input
                id="entity-query-input"
                type="text"
                className="form-control"
                placeholder="e.g., Section 3(d), Brahmi, Rule 13, act:in-bda-2002, Trikatu Churna"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="form-group search-context-input">
              <label htmlFor="entity-context-input">
                Disambiguation Context <span className="optional-tag">(Optional)</span>
              </label>
              <input
                id="entity-context-input"
                type="text"
                className="form-control"
                placeholder="e.g., Patents Act 1970, Biological Diversity Act, Drugs and Cosmetics"
                value={contextText}
                onChange={(e) => setContextText(e.target.value)}
                disabled={isLoading}
              />
            </div>
          </div>

          <div className="search-presets-bar">
            <span className="presets-label">Quick Presets:</span>
            <div className="preset-chips">
              {SEARCH_PRESETS.map((preset, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="preset-chip-btn"
                  onClick={() => applyPreset(preset)}
                  disabled={isLoading}
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>

          <div className="search-actions-bar">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isLoading || !queryText.trim()}
            >
              {isLoading ? 'Resolving...' : 'Resolve Entity ➔'}
            </button>
            {(queryText || contextText || searchResponse) && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setQueryText('');
                  setContextText('');
                  setSearchResponse(null);
                  setErrorMessage(null);
                }}
                disabled={isLoading}
              >
                Clear
              </button>
            )}
          </div>
        </form>
      </div>

      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Resolution Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {isLoading && (
        <div className="search-loading-indicator">
          <div className="spinner"></div>
          <span>Querying entity resolver and checking ontology...</span>
        </div>
      )}

      {searchResponse && (
        <div className="search-results-section">
          {/* Summary Banner */}
          <div className="results-summary-bar">
            <div className="summary-left">
              <span>Query: <strong>"{searchResponse.query}"</strong></span>
              {searchResponse.context && <span> | Context: <em>"{searchResponse.context}"</em></span>}
            </div>
            <div className="summary-right">
              <span className="badge badge-count">
                Found {searchResponse.total_found || 0} entity match{searchResponse.total_found === 1 ? '' : 'es'}
              </span>
              {searchResponse.has_ambiguity && (
                <span className="badge badge-ambiguity-flag">⚠️ Preserved Ambiguity</span>
              )}
            </div>
          </div>

          {/* Ambiguous Entities Section - Highlighted Prominently */}
          {searchResponse.ambiguous_entities && searchResponse.ambiguous_entities.length > 0 && (
            <div className="ambiguity-alert-section">
              <div className="ambiguity-alert-header">
                <span className="alert-icon">⚠️</span>
                <div>
                  <h4 className="alert-title">Preserved Ambiguity: Multiple Viable Candidate Entities</h4>
                  <p className="alert-desc">
                    In compliance with legal evidence rules and ADR-011, ambiguous botanical taxa and cross-instrument provisions are <strong>never automatically collapsed</strong>. Select a specific verified candidate below:
                  </p>
                </div>
              </div>

              <div className="ambiguous-cards-grid">
                {searchResponse.ambiguous_entities.map((amb, aIdx) => (
                  <div key={aIdx} className="ambiguous-entity-card">
                    <div className="ambiguous-card-title">
                      <span className="amb-mention font-mono">"{amb.query_mention}"</span>
                      <span className="badge badge-amb-type">{amb.ambiguity_type}</span>
                    </div>

                    {amb.candidate_details && amb.candidate_details.length > 0 ? (
                      <div className="candidates-selection-list">
                        <div className="candidates-header">Documented Ontology Candidates:</div>
                        {amb.candidate_details.map((cand, cIdx) => (
                          <div key={cand.id || cIdx} className="candidate-option-row">
                            <div className="candidate-option-info">
                              <span className="candidate-name">
                                <strong>{cand.canonical_name || cand.display_name || cand.id}</strong>
                              </span>
                              {cand.scientific_name && (
                                <span className="candidate-sub"><em>{cand.scientific_name}</em></span>
                              )}
                              <code className="candidate-id font-mono">{cand.id}</code>
                              {cand.jurisdiction && (
                                <span className="badge-jurisdiction-micro">{cand.jurisdiction}</span>
                              )}
                            </div>
                            <div className="candidate-option-actions">
                              <button
                                type="button"
                                className="btn-action-small"
                                onClick={() => onSelectEntity && onSelectEntity(cand.id)}
                              >
                                View Details
                              </button>
                              <button
                                type="button"
                                className="btn-action-small btn-action-graph"
                                onClick={() => onOpenInGraph && onOpenInGraph(cand.id)}
                              >
                                Open in Graph
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="candidate-ids-pills">
                        {amb.candidate_ids.map((cId, cIdx) => (
                          <button
                            key={cIdx}
                            type="button"
                            className="candidate-id-chip font-mono"
                            onClick={() => onSelectEntity && onSelectEntity(cId)}
                          >
                            {cId}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Resolved Entities Section */}
          {searchResponse.resolved_entities && searchResponse.resolved_entities.length > 0 && (
            <div className="resolved-entities-section">
              <h4 className="section-title">Resolved Entities (High Confidence)</h4>
              <div className="resolved-cards-grid">
                {searchResponse.resolved_entities.map((entity, idx) => (
                  <div key={entity.canonical_id || idx} className="resolved-entity-card">
                    <div className="card-top-row">
                      <div className="entity-title-group">
                        <span className={`badge ${getNodeTypeBadgeClass(entity.node_type)}`}>
                          {entity.node_type || 'ENTITY'}
                        </span>
                        <h4 className="entity-canonical-name">
                          {entity.display_name || entity.canonical_name || entity.canonical_id}
                        </h4>
                      </div>
                      {entity.jurisdiction && (
                        <span className="badge badge-jurisdiction-tag">
                          {entity.jurisdiction}
                        </span>
                      )}
                    </div>

                    <div className="entity-card-details">
                      <div className="detail-row">
                        <span className="detail-label">Canonical ID:</span>
                        <code className="detail-code font-mono">{entity.canonical_id}</code>
                      </div>
                      <div className="detail-row">
                        <span className="detail-label">Matching Method:</span>
                        <span className="detail-val">{entity.matching_method}</span>
                      </div>
                      {entity.confidence_score !== null && entity.confidence_score !== undefined && (
                        <div className="detail-row">
                          <span className="detail-label">Confidence:</span>
                          <span className="detail-val">{(entity.confidence_score * 100).toFixed(0)}%</span>
                        </div>
                      )}
                      {entity.supporting_evidence && (
                        <div className="detail-row">
                          <span className="detail-label">Evidence:</span>
                          <span className="detail-val evidence-text">"{entity.supporting_evidence}"</span>
                        </div>
                      )}
                    </div>

                    <div className="card-bottom-actions">
                      <button
                        type="button"
                        className="btn btn-outline-primary"
                        onClick={() => onSelectEntity && onSelectEntity(entity.canonical_id)}
                      >
                        Inspect Details
                      </button>
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={() => onOpenInGraph && onOpenInGraph(entity.canonical_id)}
                      >
                        🕸️ Traverse Graph
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Unresolved Mentions */}
          {searchResponse.unresolved_mentions && searchResponse.unresolved_mentions.length > 0 && (
            <div className="unresolved-mentions-bar">
              <span className="unresolved-icon">ℹ️</span>
              <span>
                Unmapped mentions: {searchResponse.unresolved_mentions.map((m) => `"${m}"`).join(', ')}
              </span>
            </div>
          )}

          {searchResponse.resolved_entities.length === 0 &&
            searchResponse.ambiguous_entities.length === 0 && (
              <div className="empty-results-card">
                <span className="empty-icon">🔍</span>
                <h4>No Matching Entities Found</h4>
                <p>
                  No canonical entity matches were identified for "{searchResponse.query}". Try specifying an Act or Rule name in the context input, or choose one of the quick presets above.
                </p>
              </div>
            )}
        </div>
      )}
    </div>
  );
}

