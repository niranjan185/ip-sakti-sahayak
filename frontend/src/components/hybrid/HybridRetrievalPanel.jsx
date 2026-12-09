import React, { useState } from 'react';
import { submitHybridRetrieval } from '../../services/hybridApi';

const HYBRID_QUERY_PRESETS = [
  {
    label: 'Section 3(p) Traditional Knowledge',
    query: 'Which provision of the Patents Act excludes traditional knowledge from patentability?',
    jurisdiction: 'INDIA',
  },
  {
    label: 'Section 6 BDA & CBD Article 15',
    query: 'Compare the access approval requirements under Section 6 of the Indian Biological Diversity Act with prior informed consent under CBD Article 15.',
    jurisdiction: 'COMPARATIVE',
  },
  {
    label: 'BDA Rule 13 Commercial Access',
    query: 'What is the procedure and approval process for commercial utilization under Rule 13 of the Biological Diversity Rules?',
    jurisdiction: 'INDIA',
  },
  {
    label: 'Brahmi Classical Formulations',
    query: 'What classical formulations contain Brahmi and what are their therapeutic indications?',
    jurisdiction: 'INDIA',
  },
  {
    label: 'TRIPS Article 27 & Indian Section 3(d)',
    query: 'Compare the patentability criteria and permissible exceptions under TRIPS Article 27 with Section 3(d) of the Patents Act.',
    jurisdiction: 'COMPARATIVE',
  },
];

export default function HybridRetrievalPanel({
  onSelectEntity,
  onOpenInGraph,
  _onViewEvidence,
}) {
  const [queryText, setQueryText] = useState('');
  const [jurisdiction, setJurisdiction] = useState('INDIA');
  const [asOfDate, setAsOfDate] = useState('');
  const [topK, setTopK] = useState(5);
  const [enableGraph, setEnableGraph] = useState(true);
  const [enableVector, setEnableVector] = useState(true);

  const [isLoading, setIsLoading] = useState(false);
  const [response, setResponse] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);
  const [expandedBreakdowns, setExpandedBreakdowns] = useState({});

  const toggleBreakdown = (idx) => {
    setExpandedBreakdowns((prev) => ({
      ...prev,
      [idx]: !prev[idx],
    }));
  };

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    if (!queryText.trim() || queryText.trim().length < 3 || isLoading) return;

    setIsLoading(true);
    setErrorMessage(null);
    setResponse(null);
    setExpandedBreakdowns({});

    try {
      const data = await submitHybridRetrieval({
        query: queryText.trim(),
        jurisdiction: jurisdiction || null,
        asOfDate: asOfDate.trim() || null,
        topK,
        maxGraphDepth: 2,
        enableGraphExpansion: enableGraph,
        enableVectorSearch: enableVector,
      });
      setResponse(data);
    } catch (err) {
      console.error('Hybrid retrieval failed:', err);
      setErrorMessage(err.message || 'Hybrid Graph-RAG retrieval failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const applyPreset = (preset) => {
    setQueryText(preset.query);
    setJurisdiction(preset.jurisdiction);
  };

  const getOriginBadge = (origin) => {
    switch (origin) {
      case 'BOTH':
        return <span className="badge badge-origin badge-origin-both">⚡ BOTH (Dense + Graph)</span>;
      case 'GRAPH':
        return <span className="badge badge-origin badge-origin-graph">🕸️ GRAPH Traversal</span>;
      case 'VECTOR':
      default:
        return <span className="badge badge-origin badge-origin-vector">🔍 VECTOR Semantic</span>;
    }
  };

  return (
    <div className="hybrid-retrieval-container">
      {/* Search Header Panel */}
      <div className="hybrid-query-card">
        <div className="panel-header">
          <div className="panel-title-group">
            <span className="panel-icon">⚡</span>
            <h3 className="panel-title">Hybrid Graph-RAG Retrieval Service</h3>
          </div>
          <span className="panel-subtitle">
            Combines dense semantic vector retrieval from ChromaDB with multi-hop structured relationships from the SQLite knowledge graph.
          </span>
        </div>

        <form onSubmit={handleSearch} className="hybrid-form">
          <div className="form-group main-query-group">
            <label htmlFor="hybrid-query-input">
              Legal or Botanical Research Query <span className="required-star">*</span>
            </label>
            <textarea
              id="hybrid-query-input"
              className="form-control query-textarea"
              rows={2}
              placeholder="e.g., Which section excludes traditional knowledge from patenting in India?"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              disabled={isLoading}
            />
          </div>

          <div className="hybrid-controls-grid">
            <div className="form-group">
              <label htmlFor="hybrid-jur-select">Jurisdiction Mode</label>
              <select
                id="hybrid-jur-select"
                className="form-control form-select"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                disabled={isLoading}
              >
                <option value="INDIA">India (Domestic Acts & Rules)</option>
                <option value="INTERNATIONAL">International Treaties (TRIPS, CBD, Nagoya, GRATK)</option>
                <option value="COMPARATIVE">Comparative Analysis (Dual-Partition)</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="hybrid-date-input">
                Temporal As-Of Date <span className="optional-tag">(Optional)</span>
              </label>
              <input
                id="hybrid-date-input"
                type="date"
                className="form-control font-mono"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="form-group">
              <label htmlFor="hybrid-topk-select">Top Results</label>
              <select
                id="hybrid-topk-select"
                className="form-control form-select"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                disabled={isLoading}
              >
                <option value="3">3 Results</option>
                <option value="5">5 Results</option>
                <option value="10">10 Results</option>
                <option value="15">15 Results</option>
              </select>
            </div>

            <div className="form-group toggle-group">
              <label className="toggle-label">Search Channels</label>
              <div className="channel-checkboxes">
                <label className="checkbox-item">
                  <input
                    type="checkbox"
                    checked={enableVector}
                    onChange={(e) => setEnableVector(e.target.checked)}
                    disabled={isLoading}
                  />
                  <span>Dense Vector Search</span>
                </label>
                <label className="checkbox-item">
                  <input
                    type="checkbox"
                    checked={enableGraph}
                    onChange={(e) => setEnableGraph(e.target.checked)}
                    disabled={isLoading}
                  />
                  <span>Graph Traversal ($d \le 2$)</span>
                </label>
              </div>
            </div>
          </div>

          {/* Quick Presets */}
          <div className="hybrid-presets-bar">
            <span className="presets-label">Benchmark Queries:</span>
            <div className="preset-chips">
              {HYBRID_QUERY_PRESETS.map((p, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="preset-chip-btn"
                  onClick={() => applyPreset(p)}
                  disabled={isLoading}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <div className="hybrid-actions-bar">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isLoading || !queryText.trim() || queryText.trim().length < 3}
            >
              {isLoading ? 'Executing Hybrid Retrieval...' : 'Execute Hybrid Search ➔'}
            </button>
            {(queryText || response) && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setQueryText('');
                  setResponse(null);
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

      {/* Error State */}
      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Hybrid Retrieval Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {/* Loading State */}
      {isLoading && (
        <div className="hybrid-loading-indicator">
          <div className="spinner"></div>
          <div>
            <strong>Fusing Retrieval Channels...</strong>
            <p>Analyzing query semantics, identifying canonical entities, and evaluating multi-hop relationships.</p>
          </div>
        </div>
      )}

      {/* Results View */}
      {response && !isLoading && (
        <div className="hybrid-results-section">
          {/* Query Analysis Card */}
          <div className="query-analysis-card">
            <div className="analysis-card-header">
              <span className="analysis-icon">🧠</span>
              <h4 className="analysis-title">Automated Query Analysis & Intent Grounding</h4>
            </div>

            <div className="analysis-grid">
              <div className="analysis-item">
                <span className="analysis-label">Detected Intent:</span>
                <span className="badge badge-intent font-mono">
                  {response.analyzed_query?.primary_intent || 'GENERAL_LEGAL_QUERY'}
                </span>
              </div>

              <div className="analysis-item">
                <span className="analysis-label">Jurisdiction Mode:</span>
                <span className="badge badge-jurisdiction">
                  {response.jurisdiction || 'INDIA'}
                </span>
              </div>

              <div className="analysis-item">
                <span className="analysis-label">Retrieval Latency:</span>
                <span className="analysis-val font-mono">{response.latency_ms?.toFixed(1) || 0} ms</span>
              </div>

              <div className="analysis-item">
                <span className="analysis-label">Candidate Fusions:</span>
                <span className="analysis-val">
                  <strong>{response.total_candidates}</strong> total ({response.total_merged_candidates} merged, {response.total_vector_candidates} vector, {response.total_graph_candidates} graph)
                </span>
              </div>
            </div>

            {/* Resolved Entities in Query */}
            {response.entity_linking?.linked_entities && response.entity_linking.linked_entities.length > 0 && (
              <div className="linked-entities-chips-row">
                <span className="chips-row-label">Grounding Graph Entities:</span>
                <div className="chips-wrapper">
                  {response.entity_linking.linked_entities.map((le, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className="entity-linking-chip font-mono"
                      onClick={() => onSelectEntity && onSelectEntity(le.canonical_id)}
                      title={`Matching method: ${le.matching_method}`}
                    >
                      🏷️ {le.canonical_name || le.canonical_id}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Results Candidate List */}
          <div className="candidates-list-wrapper">
            <h4 className="candidates-section-title">
              Top Ranked Legal Candidates ({response.candidates.length})
            </h4>

            {response.candidates.length === 0 ? (
              <div className="empty-results-card">
                <span className="empty-icon">📂</span>
                <h4>No Candidates Retrieved</h4>
                <p>No legal passages met the relevance threshold for this query.</p>
              </div>
            ) : (
              <div className="candidates-cards-grid">
                {response.candidates.map((cand, idx) => {
                  const isExpanded = Boolean(expandedBreakdowns[idx]);
                  return (
                    <div key={cand.chunk_id || idx} className="candidate-card">
                      <div className="candidate-card-header">
                        <div className="candidate-title-group">
                          <span className="candidate-rank-badge">#{idx + 1}</span>
                          <h4 className="candidate-doc-title">{cand.document_title}</h4>
                          <span className="candidate-citation-badge">{cand.pinpoint_citation}</span>
                        </div>
                        <div className="candidate-badges-group">
                          {getOriginBadge(cand.retrieval_origin)}
                          <span className="badge badge-score font-mono">
                            Score: {(cand.final_hybrid_score * 100).toFixed(1)}
                          </span>
                        </div>
                      </div>

                      {/* Excerpt */}
                      <blockquote className="candidate-excerpt">
                        "{cand.content}"
                      </blockquote>

                      {/* Graph Path Breadcrumbs if Graph Origin */}
                      {cand.graph_path && cand.graph_path.length > 0 && (
                        <div className="candidate-graph-path">
                          <span className="path-label">🕸️ Graph Traversal Path:</span>
                          <div className="path-breadcrumbs">
                            {cand.graph_path.map((nodeId, pIdx) => (
                              <React.Fragment key={pIdx}>
                                <button
                                  type="button"
                                  className="path-node-btn font-mono"
                                  onClick={() => onSelectEntity && onSelectEntity(nodeId)}
                                >
                                  {nodeId}
                                </button>
                                {pIdx < cand.graph_path.length - 1 && (
                                  <span className="path-arrow">➔</span>
                                )}
                              </React.Fragment>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Score Breakdown Accordion */}
                      {cand.score_breakdown && Object.keys(cand.score_breakdown).length > 0 && (
                        <div className="score-breakdown-wrapper">
                          <button
                            type="button"
                            className="btn-toggle-breakdown"
                            onClick={() => toggleBreakdown(idx)}
                          >
                            {isExpanded ? 'Hide Score Breakdown ▲' : 'Show Score Breakdown ▼'}
                          </button>
                          {isExpanded && (
                            <div className="score-breakdown-table">
                              {Object.entries(cand.score_breakdown).map(([component, val]) => (
                                <div key={component} className="breakdown-row">
                                  <span className="breakdown-key font-mono">{component}:</span>
                                  <span className="breakdown-val font-mono">{typeof val === 'number' ? val.toFixed(4) : val}</span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      {/* Card Footer */}
                      <div className="candidate-card-footer">
                        <div className="meta-left font-mono">
                          <span>Chunk: <code>{cand.chunk_id}</code></span>
                          {cand.jurisdiction && <span> | Jur: {cand.jurisdiction}</span>}
                        </div>

                        <div className="footer-actions">
                          {cand.linked_entity_ids && cand.linked_entity_ids.length > 0 && (
                            <button
                              type="button"
                              className="btn-candidate-action"
                              onClick={() => onSelectEntity && onSelectEntity(cand.linked_entity_ids[0])}
                            >
                              Inspect Entity
                            </button>
                          )}
                          {cand.linked_entity_ids && cand.linked_entity_ids.length > 0 && (
                            <button
                              type="button"
                              className="btn-candidate-action btn-graph-action"
                              onClick={() => onOpenInGraph && onOpenInGraph(cand.linked_entity_ids[0])}
                            >
                              🕸️ Visualizer
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Excluded Candidates Diagnostics Panel */}
          {response.excluded_graph_candidates && response.excluded_graph_candidates.length > 0 && (
            <div className="excluded-candidates-section">
              <div className="excluded-section-header">
                <span className="excluded-icon">🛡️</span>
                <div>
                  <h4 className="excluded-title">
                    Excluded Graph Candidates ({response.excluded_graph_candidates.length}) — Provenance Firewall
                  </h4>
                  <p className="excluded-subtitle">
                    In compliance with Task 5.4.1 safety standards, these graph traversal candidates were disqualified from the final answer context due to missing verified documentary evidence or strict firewall filters. They are surfaced here exclusively for system auditability.
                  </p>
                </div>
              </div>

              <div className="excluded-table-wrapper">
                <table className="excluded-table">
                  <thead>
                    <tr>
                      <th>Candidate ID / Chunk</th>
                      <th>Exclusion Reason</th>
                      <th>Origin Entity</th>
                    </tr>
                  </thead>
                  <tbody>
                    {response.excluded_graph_candidates.map((exc, eIdx) => (
                      <tr key={eIdx}>
                        <td className="font-mono">{exc.chunk_id || exc.candidate_id || 'N/A'}</td>
                        <td className="exclusion-reason">{exc.reason || exc.exclusion_reason || 'Failed provenance integrity check'}</td>
                        <td className="font-mono">{exc.entity_id || exc.origin_id || 'N/A'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Mandatory Legal Disclaimer */}
          <div className="hybrid-disclaimer-banner">
            <span className="disclaimer-icon">⚖️</span>
            <div className="disclaimer-text">
              {response.disclaimer || 'Mandatory Disclaimer: IP-SAKTI Sahayak provides automated research assistance and does not constitute formal legal counsel. Verify all statutory citations against official Gazettes.'}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
