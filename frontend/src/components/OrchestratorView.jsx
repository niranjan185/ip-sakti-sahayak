import React, { useState, useEffect, useRef } from 'react';
import {
  createOrchestrationWorkflow,
  fetchWorkflowStatus,
  fetchWorkflowPlan,
  fetchWorkflowTasks,
  fetchWorkflowReport,
  cancelOrchestrationWorkflow,
  streamWorkflowEvents,
} from '../api';
import CitationCard from './CitationCard';
import './OrchestratorView.css';

const EXAMPLE_RESEARCH_PROMPTS = [
  {
    title: 'Commercial Classical Formulation with Preservatives',
    text: 'Commercialization of classical Ayurvedic Brahmi Ghrita with added preservatives and modern stabilization excipients in India. What licensing, Section 3(p) exclusions, and SBB ABS notifications apply?',
    jurisdiction: 'INDIA',
  },
  {
    title: 'Ashwagandha Extract Patentability & Synergistic Additives',
    text: 'Patentability assessment of a standardized Withania somnifera extract combined with Piper longum to demonstrate synergistic bioavailability over classical formulations.',
    jurisdiction: 'INDIA',
  },
  {
    title: 'Comparative TRIPS vs Indian Patent Act Section 3(p)',
    text: 'Comparative legal analysis of TRIPS Article 27.3(b) patentability criteria versus Indian Patents Act Section 3(p) traditional knowledge exclusions.',
    jurisdiction: 'COMPARATIVE',
  },
  {
    title: 'CBD and Nagoya Protocol Access & Benefit Sharing',
    text: 'Analysis of access and benefit sharing obligations under CBD 1992 Article 15 and Nagoya Protocol for foreign commercial utilization of biological resources.',
    jurisdiction: 'INTERNATIONAL',
  },
];

export default function OrchestratorView({ activeJurisdiction = 'INDIA' }) {
  const [queryText, setQueryText] = useState('');
  const [selectedJurisdiction, setSelectedJurisdiction] = useState(activeJurisdiction);
  const [evaluationDate, setEvaluationDate] = useState('');
  const [activeWorkflowId, setActiveWorkflowId] = useState(() => {
    return localStorage.getItem('ip_sakti_active_workflow_id') || null;
  });

  const [workflowStatus, setWorkflowStatus] = useState(null);
  const [plan, setPlan] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [report, setReport] = useState(null);
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [events, setEvents] = useState([]);

  const [isLoading, setIsLoading] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  const eventSourceRef = useRef(null);
  const pollTimerRef = useRef(null);

  // Sync jurisdiction prop if user switches header
  useEffect(() => {
    setSelectedJurisdiction(activeJurisdiction);
  }, [activeJurisdiction]);

  // Load existing workflow on mount or when activeWorkflowId changes
  useEffect(() => {
    if (activeWorkflowId) {
      localStorage.setItem('ip_sakti_active_workflow_id', activeWorkflowId);
      loadWorkflowData(activeWorkflowId);
      startEventStream(activeWorkflowId);
    } else {
      localStorage.removeItem('ip_sakti_active_workflow_id');
      cleanupConnections();
    }
    return () => cleanupConnections();
  }, [activeWorkflowId]);

  const cleanupConnections = () => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const loadWorkflowData = async (wfId) => {
    try {
      const [statusData, planData, tasksData, reportData] = await Promise.allSettled([
        fetchWorkflowStatus(wfId),
        fetchWorkflowPlan(wfId),
        fetchWorkflowTasks(wfId),
        fetchWorkflowReport(wfId),
      ]);

      if (statusData.status === 'fulfilled') setWorkflowStatus(statusData.value);
      if (planData.status === 'fulfilled') setPlan(planData.value);
      if (tasksData.status === 'fulfilled') setTasks(tasksData.value);
      if (reportData.status === 'fulfilled' && reportData.value.isReady) {
        setReport(reportData.value.report);
      }
    } catch (err) {
      console.warn('Failed refreshing workflow data:', err);
    }
  };

  // Start Server-Sent Events stream with authenticated fetch and polling fallback
  const startEventStream = (wfId) => {
    cleanupConnections();

    try {
      const stream = streamWorkflowEvents(
        wfId,
        ({ event, data }) => {
          setEvents((prev) => [...prev.slice(-30), data]);
          loadWorkflowData(wfId);
          if (['WORKFLOW_COMPLETED', 'WORKFLOW_FAILED', 'WORKFLOW_CANCELLED', 'WORKFLOW_TIMED_OUT'].includes(event)) {
            cleanupConnections();
            loadWorkflowData(wfId);
          }
        },
        (err) => {
          // Fallback to polling if SSE drops
          console.warn('SSE stream error, falling back to periodic polling:', err);
          cleanupConnections();
          startPollingFallback(wfId);
        }
      );
      eventSourceRef.current = stream;
    } catch (err) {
      console.warn('SSE init failed, using polling:', err);
      startPollingFallback(wfId);
    }
  };

  const handleStreamEvent = (e) => {
    try {
      const data = JSON.parse(e.data);
      setEvents((prev) => [...prev.slice(-30), data]);
      loadWorkflowData(activeWorkflowId);
    } catch {}
  };

  const handleStreamTerminalEvent = (e) => {
    handleStreamEvent(e);
    cleanupConnections();
    loadWorkflowData(activeWorkflowId);
  };

  const startPollingFallback = (wfId) => {
    if (pollTimerRef.current) return;
    pollTimerRef.current = setInterval(async () => {
      try {
        const statusResp = await fetchWorkflowStatus(wfId);
        setWorkflowStatus(statusResp);
        await loadWorkflowData(wfId);
        if (['COMPLETED', 'PARTIALLY_COMPLETED', 'FAILED', 'CANCELLED', 'TIMED_OUT'].includes(statusResp.status)) {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
        }
      } catch {}
    }, 2500);
  };

  const handleSubmitWorkflow = async (e) => {
    e?.preventDefault();
    if (!queryText.trim() || isLoading) return;

    setErrorMessage(null);
    setIsLoading(true);
    setEvents([]);
    setReport(null);
    setSelectedTaskId(null);

    try {
      const resp = await createOrchestrationWorkflow(
        queryText.trim(),
        selectedJurisdiction,
        evaluationDate || null,
        `req-${Date.now()}`
      );
      setActiveWorkflowId(resp.workflow_id);
    } catch (err) {
      setErrorMessage(err.message || 'Failed to initiate research workflow.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleCancelWorkflow = async () => {
    if (!activeWorkflowId || isCancelling) return;
    setIsCancelling(true);
    try {
      await cancelOrchestrationWorkflow(activeWorkflowId);
      await loadWorkflowData(activeWorkflowId);
    } catch (err) {
      setErrorMessage(`Cancellation failed: ${err.message}`);
    } finally {
      setIsCancelling(false);
    }
  };

  const handleNewResearch = () => {
    cleanupConnections();
    setActiveWorkflowId(null);
    setWorkflowStatus(null);
    setPlan(null);
    setTasks([]);
    setReport(null);
    setEvents([]);
    setErrorMessage(null);
  };

  const handleSelectExample = (ex) => {
    setQueryText(ex.text);
    setSelectedJurisdiction(ex.jurisdiction);
  };

  const selectedTask = tasks.find((t) => t.task_id === selectedTaskId);

  return (
    <div className="orchestrator-container">
      {/* Workflow Navigation & Control Bar */}
      <div className="orch-header-bar">
        <div>
          <h2 className="orch-title">🔄 Multi-Source Research Orchestrator</h2>
          <p className="orch-subtitle">
            Autonomous DAG task planning, specialist routing, cross-source evidence reconciliation, and grounded synthesis.
          </p>
        </div>
        {activeWorkflowId && (
          <div className="orch-actions-group">
            <button
              type="button"
              className="btn btn-outline-secondary btn-sm"
              onClick={handleNewResearch}
            >
              ➕ New Research
            </button>
            {workflowStatus && !['COMPLETED', 'PARTIALLY_COMPLETED', 'FAILED', 'CANCELLED', 'TIMED_OUT'].includes(workflowStatus.status) && (
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={handleCancelWorkflow}
                disabled={isCancelling}
              >
                {isCancelling ? 'Cancelling...' : '🛑 Cancel Workflow'}
              </button>
            )}
          </div>
        )}
      </div>

      {errorMessage && (
        <div className="orch-alert-error">
          ⚠️ {errorMessage}
        </div>
      )}

      {/* Query Intake Form (when no active workflow) */}
      {!activeWorkflowId && (
        <div className="orch-intake-card">
          <form onSubmit={handleSubmitWorkflow}>
            <div className="orch-form-group">
              <label htmlFor="orch-query-input" className="orch-label">
                Complex Research Inquiry:
              </label>
              <textarea
                id="orch-query-input"
                className="orch-textarea"
                rows={3}
                placeholder="Enter complex multi-domain inquiry covering patentability, classification, ABS obligations, or classical treatise formulations..."
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
              />
            </div>

            <div className="orch-intake-controls">
              <div className="orch-control-item">
                <label className="orch-sublabel">Sovereign Jurisdiction:</label>
                <select
                  className="orch-select"
                  value={selectedJurisdiction}
                  onChange={(e) => setSelectedJurisdiction(e.target.value)}
                >
                  <option value="INDIA">India (Domestic Acts & Rules)</option>
                  <option value="INTERNATIONAL">International Treaties (CBD / Nagoya / TRIPS)</option>
                  <option value="COMPARATIVE">Comparative (Dual-Jurisdiction Analysis)</option>
                </select>
              </div>

              <div className="orch-control-item">
                <label className="orch-sublabel">Evaluation Date (Optional):</label>
                <input
                  type="date"
                  className="orch-date-input"
                  value={evaluationDate}
                  onChange={(e) => setEvaluationDate(e.target.value)}
                />
              </div>

              <div className="orch-submit-btn-wrap">
                <button
                  type="submit"
                  className="btn btn-primary orch-submit-btn"
                  disabled={isLoading || !queryText.trim()}
                >
                  {isLoading ? 'Planning DAG...' : '🚀 Launch Multi-Source Research'}
                </button>
              </div>
            </div>
          </form>

          {/* Example Research Prompt Chips */}
          <div className="orch-examples-shelf">
            <span className="orch-examples-heading">Example Complex Inquiries:</span>
            <div className="orch-examples-grid">
              {EXAMPLE_RESEARCH_PROMPTS.map((ex, i) => (
                <button
                  key={i}
                  type="button"
                  className="orch-example-chip"
                  onClick={() => handleSelectExample(ex)}
                >
                  <span className="orch-chip-jur">{ex.jurisdiction}</span>
                  <strong className="orch-chip-title">{ex.title}</strong>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Active Workflow Progress Dashboard */}
      {activeWorkflowId && (
        <div className="orch-dashboard-layout">
          {/* Top Status & Progress Banner */}
          <div className="orch-status-banner">
            <div className="orch-status-header">
              <div>
                <span className="orch-wf-id">Workflow: <code>{activeWorkflowId}</code></span>
                <span className={`orch-badge orch-badge-${workflowStatus?.status?.toLowerCase() || 'pending'}`}>
                  {workflowStatus?.status || 'PENDING'}
                </span>
              </div>
              <div className="orch-progress-stats">
                <span>Tasks: <strong>{workflowStatus?.completed_tasks || 0} / {workflowStatus?.total_tasks || 0}</strong></span>
                <span>Progress: <strong>{workflowStatus?.progress_percent || 0}%</strong></span>
              </div>
            </div>

            <div className="orch-progress-bar-bg">
              <div
                className="orch-progress-bar-fill"
                style={{ width: `${workflowStatus?.progress_percent || 0}%` }}
              />
            </div>

            {workflowStatus?.error_summary && (
              <div className="orch-error-notice">
                Error Summary: {workflowStatus.error_summary}
              </div>
            )}
          </div>

          {/* Center Split: Task DAG Grid & Live Activity Log */}
          <div className="orch-split-view">
            {/* Task Execution Pipeline */}
            <div className="orch-tasks-panel">
              <h3 className="orch-panel-heading">📋 DAG Execution Pipeline</h3>
              <div className="orch-tasks-list">
                {tasks.map((task) => (
                  <div
                    key={task.task_id}
                    className={`orch-task-card ${selectedTaskId === task.task_id ? 'is-selected' : ''} is-${task.status.toLowerCase()}`}
                    onClick={() => setSelectedTaskId(task.task_id === selectedTaskId ? null : task.task_id)}
                  >
                    <div className="orch-task-top">
                      <span className="orch-task-type">{task.task_type}</span>
                      <span className={`orch-task-status-pill status-${task.status.toLowerCase()}`}>
                        {task.status}
                      </span>
                    </div>
                    <div className="orch-task-obj">{task.objective}</div>
                    <div className="orch-task-meta">
                      <span>Specialist: <em>{task.specialist}</em></span>
                      {task.evidence_count > 0 && (
                        <span className="orch-evidence-tag">📑 {task.evidence_count} evidence</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {/* Task Details Drawer */}
              {selectedTask && (
                <div className="orch-task-drawer">
                  <h4>Task Details: <code>{selectedTask.task_id}</code></h4>
                  <p><strong>Objective:</strong> {selectedTask.objective}</p>
                  <p><strong>Specialist Service:</strong> {selectedTask.specialist}</p>
                  <p><strong>Status:</strong> {selectedTask.status}</p>
                  <p><strong>Attempts:</strong> {selectedTask.attempt_count}</p>
                  {selectedTask.dependencies?.length > 0 && (
                    <p><strong>Prerequisites:</strong> {selectedTask.dependencies.join(', ')}</p>
                  )}
                  {selectedTask.failure_reason && (
                    <p className="orch-error-text"><strong>Failure Cause:</strong> {selectedTask.failure_reason}</p>
                  )}
                </div>
              )}
            </div>

            {/* Live Event Stream / Activity Log */}
            <div className="orch-events-panel">
              <h3 className="orch-panel-heading">⚡ Real-Time Lifecycle Stream</h3>
              <div className="orch-events-log">
                {events.length === 0 ? (
                  <div className="orch-events-empty">Waiting for lifecycle events...</div>
                ) : (
                  events.map((evt, idx) => (
                    <div key={idx} className="orch-event-item">
                      <span className="orch-event-time">
                        {evt.timestamp ? new Date(evt.timestamp).toLocaleTimeString() : ''}
                      </span>
                      <span className="orch-event-type">{evt.event_type}</span>
                      {evt.task_id && <span className="orch-event-task">[{evt.task_id}]</span>}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Final Synthesized Research Report */}
          {report && (
            <div className="orch-report-container">
              <div className="orch-report-header">
                <h3>📜 Grounded Research Report: {report.user_objective}</h3>
                <span className="orch-report-meta">
                  Status: <strong>{report.overall_status}</strong> | Evaluation Date: <strong>{report.evaluation_date}</strong>
                </span>
              </div>

              {/* Executive Summary */}
              <div className="orch-report-section">
                <h4>Executive Summary</h4>
                <div className="orch-report-prose">{report.executive_summary}</div>
              </div>

              {/* Product Classification */}
              {report.product_classification && (
                <div className="orch-report-section">
                  <h4>Product Classification</h4>
                  <div className="orch-report-prose">
                    <p><strong>Primary Category:</strong> {report.product_classification.primary_category}</p>
                    <p><strong>Statutory Basis:</strong> {report.product_classification.statutory_basis}</p>
                    {report.product_classification.statement && <p>{report.product_classification.statement}</p>}
                  </div>
                </div>
              )}

              {/* Regulatory Findings */}
              {report.regulatory_findings && (
                <div className="orch-report-section">
                  <h4>Regulatory Compliance Findings</h4>
                  <div className="orch-report-prose">{report.regulatory_findings}</div>
                </div>
              )}

              {/* Intellectual Property Findings */}
              {report.intellectual_property_findings && (
                <div className="orch-report-section">
                  <h4>Intellectual Property & Section 3(p) Analysis</h4>
                  <div className="orch-report-prose">{report.intellectual_property_findings}</div>
                </div>
              )}

              {/* Biological Diversity ABS */}
              {report.abs_findings && (
                <div className="orch-report-section">
                  <h4>Biological Diversity Access & Benefit Sharing (ABS)</h4>
                  <div className="orch-report-prose">{report.abs_findings}</div>
                </div>
              )}

              {/* Conditional Scenarios */}
              {report.conditional_scenarios?.length > 0 && (
                <div className="orch-report-section orch-section-conditional">
                  <h4>⚖️ Conditional Scenarios (Unconfirmed Applicant Facts)</h4>
                  {report.conditional_scenarios.map((scen, i) => (
                    <div key={i} className="orch-scenario-card">
                      <strong>Pathway: {scen.branch_id}</strong> — <em>{scen.hypothesis}</em>
                      <ul>
                        {scen.findings.map((f, j) => <li key={j}>{f}</li>)}
                      </ul>
                      {scen.needed_clarifications && (
                        <p className="orch-clarification-prompt">
                          👉 <em>Required factual confirmation:</em> {scen.needed_clarifications}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Classical Formulations */}
              {report.classical_formulation_findings && (
                <div className="orch-report-section">
                  <h4>Classical Formulary Monograph Guidance</h4>
                  <div className="orch-report-prose">{report.classical_formulation_findings}</div>
                </div>
              )}

              {/* Prior Art Leads */}
              {report.prior_art_findings && (
                <div className="orch-report-section">
                  <h4>Patent Prior-Art Research Leads</h4>
                  <div className="orch-report-prose">{report.prior_art_findings}</div>
                </div>
              )}

              {/* International Context */}
              {report.international_context && (
                <div className="orch-report-section">
                  <h4>International Treaties & Comparative Boundaries</h4>
                  <div className="orch-report-prose">{report.international_context}</div>
                </div>
              )}

              {/* Evidence Conflicts */}
              {report.evidence_conflicts?.length > 0 && (
                <div className="orch-report-section orch-section-conflict">
                  <h4>⚠️ Cross-Source Statutory & Specialist Discrepancies</h4>
                  {report.evidence_conflicts.map((conf, i) => (
                    <div key={i} className="orch-conflict-card">
                      <strong>{conf.conflict_type} ({conf.severity}):</strong> {conf.description}
                      <p><strong>Position A:</strong> {conf.source_a_summary}</p>
                      <p><strong>Position B:</strong> {conf.source_b_summary}</p>
                      <p><em>Review Recommendation:</em> {conf.human_review_guidance}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* Temporal Uncertainties */}
              {report.temporal_uncertainties?.length > 0 && (
                <div className="orch-report-section">
                  <h4>⏳ Temporal Status Disclosures</h4>
                  <ul>
                    {report.temporal_uncertainties.map((u, i) => (
                      <li key={i}>
                        <code>{u.provision_ref}</code> ({u.document_id}): <strong>{u.temporal_status}</strong> — {u.explanation}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Actionable Next Steps */}
              {report.recommended_research_steps?.length > 0 && (
                <div className="orch-report-section">
                  <h4>Actionable Next Research Steps</h4>
                  <ol>
                    {report.recommended_research_steps.map((rec, i) => (
                      <li key={i}>{rec}</li>
                    ))}
                  </ol>
                </div>
              )}

              {/* Authoritative Verified Citations */}
              {report.citations?.length > 0 && (
                <div className="orch-report-section">
                  <h4>Verified Statutory & Regulatory Citations ({report.citations.length})</h4>
                  <div className="orch-citations-grid">
                    {report.citations.map((cit, i) => (
                      <CitationCard key={i} citation={cit} index={i} />
                    ))}
                  </div>
                </div>
              )}

              {/* Mandatory Statutory Disclaimer */}
              <div className="orch-report-disclaimer">
                {report.legal_disclaimer}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

