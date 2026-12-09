import React, { useState, useEffect } from 'react';
import { fetchEntityTemporalStatus } from '../../services/graphApi';

const TEMPORAL_PRESETS = [
  { label: 'Patents S. 3(p)', entityId: 'sec:in-patents-1970-s3' },
  { label: 'Patents Act 1970', entityId: 'act:in-patents-1970' },
  { label: 'BDA 2002 Act', entityId: 'act:in-bda-2002' },
  { label: 'BDA 2002 S. 3', entityId: 'sec:in-bda-2002-s3' },
  { label: 'BDA Amendment Act 2023', entityId: 'act:in-bda-2023' },
  { label: 'BD Rules 2024 R. 13', entityId: 'rule:bd-rules-2024-r13' },
];

const getTodayString = () => new Date().toISOString().slice(0, 10);

const DATE_PRESETS = [
  { label: 'Pre-TRIPS (1970-01-01)', date: '1970-01-01' },
  { label: 'Pre-BDA (2000-01-01)', date: '2000-01-01' },
  { label: 'BDA Enacted (2002-10-01)', date: '2002-10-01' },
  { label: 'Post-2005 Patent Amd (2005-01-01)', date: '2005-01-01' },
  { label: 'BDA Amd 2023 (2023-08-01)', date: '2023-08-01' },
  { label: 'Current Date', date: 'CURRENT' },
];

export default function TemporalStatusExplorer({
  initialEntityId = 'sec:in-bda-2002-s3',
  onSelectEntity,
  onOpenInGraph,
}) {
  const [entityId, setEntityId] = useState(initialEntityId);
  const [inputEntityId, setInputEntityId] = useState(initialEntityId);
  const [asOfDate, setAsOfDate] = useState(getTodayString);

  const [temporalData, setTemporalData] = useState(null);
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

    fetchEntityTemporalStatus(entityId.trim(), asOfDate || null)
      .then((data) => {
        if (!isMounted) return;
        setTemporalData(data);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.error('Temporal status query failed:', err);
        setErrorMessage(err.message || 'Failed to evaluate temporal status.');
      })
      .finally(() => {
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [entityId, asOfDate]);

  const handleApply = (e) => {
    if (e) e.preventDefault();
    if (inputEntityId.trim() && inputEntityId.trim() !== entityId) {
      setEntityId(inputEntityId.trim());
    }
  };

  const status = temporalData?.temporal_status;
  const isActive = status === 'ACTIVE';
  const isInactive = status === 'INACTIVE';
  const isUnknown = status === 'UNKNOWN';

  return (
    <div className="temporal-explorer-container">
      {/* Control Header Card */}
      <div className="temporal-control-card">
        <div className="panel-header">
          <div className="panel-title-group">
            <span className="panel-icon">⏱️</span>
            <h3 className="panel-title">Point-in-Time Statutory Temporal Status Explorer</h3>
          </div>
          <span className="panel-subtitle">
            Evaluates statutory active validity as of an exact historical date preserving tri-state semantics (ACTIVE, INACTIVE, UNKNOWN).
          </span>
        </div>

        <form onSubmit={handleApply} className="temporal-form">
          <div className="temporal-inputs-grid">
            <div className="form-group">
              <label htmlFor="temp-entity-id">Statutory Entity ID</label>
              <input
                id="temp-entity-id"
                type="text"
                className="form-control font-mono"
                placeholder="e.g. sec:in-bda-2002-s3 or act:in-patents-1970"
                value={inputEntityId}
                onChange={(e) => setInputEntityId(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="form-group">
              <label htmlFor="temp-as-of-date">Evaluation As-Of Date (YYYY-MM-DD)</label>
              <input
                id="temp-as-of-date"
                type="date"
                className="form-control font-mono"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="form-group temporal-btn-group">
              <label>&nbsp;</label>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={isLoading || !inputEntityId.trim()}
              >
                Evaluate Status ➔
              </button>
            </div>
          </div>

          <div className="temporal-presets-row">
            <div className="presets-block">
              <span className="presets-label">Preset Entities:</span>
              <div className="preset-chips">
                {TEMPORAL_PRESETS.map((p, idx) => (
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

            <div className="presets-block">
              <span className="presets-label">Historical Milestones:</span>
              <div className="preset-chips">
                {DATE_PRESETS.map((d, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="preset-chip-btn"
                    onClick={() => setAsOfDate(d.date === 'CURRENT' ? getTodayString() : d.date)}
                    disabled={isLoading}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </form>
      </div>

      {/* Tri-State Semantic Explainer */}
      <div className="temporal-legend-banner">
        <div className="legend-item legend-active">
          <span className="legend-indicator">●</span>
          <strong>ACTIVE:</strong> Confirmed in force on the evaluation date.
        </div>
        <div className="legend-item legend-inactive">
          <span className="legend-indicator">●</span>
          <strong>INACTIVE:</strong> Not yet commenced or formally repealed.
        </div>
        <div className="legend-item legend-unknown">
          <span className="legend-indicator">●</span>
          <strong>UNKNOWN:</strong> Statutory commencement or Gazette notification date cannot be verified from available evidence. Never collapsed to active/inactive.
        </div>
      </div>

      {/* Error state */}
      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Evaluation Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {/* Loading state */}
      {isLoading && (
        <div className="temporal-loading-indicator">
          <div className="spinner"></div>
          <span>Evaluating temporal status for <code>{entityId}</code> as of <code>{asOfDate}</code>...</span>
        </div>
      )}

      {/* Results Card */}
      {temporalData && !isLoading && (
        <div className="temporal-results-section">
          <div className={`temporal-status-card ${isActive ? 'card-active' : isInactive ? 'card-inactive' : 'card-unknown'}`}>
            <div className="status-card-header">
              <div className="status-title-group">
                <span className="status-large-icon">
                  {isActive ? '✅' : isInactive ? '❌' : '⚠️'}
                </span>
                <div>
                  <h3 className="status-heading">
                    {isActive ? 'Statute / Provision is ACTIVE' : isInactive ? 'Statute / Provision is INACTIVE' : 'Statute Status is UNKNOWN'}
                  </h3>
                  <div className="status-sub-meta">
                    Subject: <code className="font-mono">{temporalData.entity_id}</code> | As-Of Date: <strong className="font-mono">{temporalData.as_of_date || 'Current Date'}</strong>
                  </div>
                </div>
              </div>

              <div className="status-badge-container">
                <span className={`badge badge-temporal-large ${isActive ? 'badge-large-active' : isInactive ? 'badge-large-inactive' : 'badge-large-unknown'}`}>
                  {temporalData.temporal_status}
                </span>
              </div>
            </div>

            <div className="status-card-body">
              {isUnknown && (
                <div className="unknown-explanation-box">
                  <span className="box-icon">🛡️</span>
                  <div className="box-text">
                    <strong>Preserved Tri-State Outcome:</strong> In accordance with Task 5.1.2 integrity standards, when statutory gazette commencement is not explicitly documented or evidence is conflicting, the system returns <code>UNKNOWN</code>. This prevents false positive assertions of active legal validity.
                  </div>
                </div>
              )}

              {temporalData.temporal_validity ? (
                <div className="validity-record-grid">
                  <div className="validity-metric">
                    <span className="metric-label">Documented Effective From:</span>
                    <span className="metric-val font-mono">
                      {temporalData.temporal_validity.effective_from || 'Unknown / Not Documented'}
                    </span>
                  </div>

                  <div className="validity-metric">
                    <span className="metric-label">Documented Effective To:</span>
                    <span className="metric-val font-mono">
                      {temporalData.temporal_validity.effective_to || 'Indefinite (In Force)'}
                    </span>
                  </div>

                  <div className="validity-metric">
                    <span className="metric-label">Ontology Lifecycle Status:</span>
                    <span className="metric-val">
                      {temporalData.temporal_validity.temporal_status}
                    </span>
                  </div>

                  {temporalData.temporal_validity.evidence && (
                    <div className="validity-metric full-width">
                      <span className="metric-label">Statutory Evidence / Gazette Pinpoint:</span>
                      <blockquote className="metric-quote">
                        "{temporalData.temporal_validity.evidence}"
                      </blockquote>
                    </div>
                  )}
                </div>
              ) : (
                <div className="no-validity-record">
                  <p>No lifecycle record found in <code>kg_temporal_validity</code> for this entity.</p>
                </div>
              )}
            </div>

            <div className="status-card-footer">
              <button
                type="button"
                className="btn btn-outline-primary"
                onClick={() => onSelectEntity && onSelectEntity(temporalData.entity_id)}
              >
                Inspect Entity Details
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onOpenInGraph && onOpenInGraph(temporalData.entity_id)}
              >
                🕸️ Open in Graph Visualizer
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
