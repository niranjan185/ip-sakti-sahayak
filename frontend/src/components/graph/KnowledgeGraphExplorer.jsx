import React, { useState, useEffect } from 'react';
import { checkGraphHealth } from '../../services/graphApi';
import GraphVisualizer from './GraphVisualizer';
import EntitySearch from '../entities/EntitySearch';
import EntityDetailsPanel from '../entities/EntityDetailsPanel';
import RelationshipExplorer from '../relationships/RelationshipExplorer';
import AmendmentExplorer from '../amendments/AmendmentExplorer';
import TemporalStatusExplorer from '../temporal/TemporalStatusExplorer';
import HybridRetrievalPanel from '../hybrid/HybridRetrievalPanel';
import EvidenceModal from '../evidence/EvidenceModal';

export default function KnowledgeGraphExplorer({ onBack = null }) {
  // Active Section Tab: 'graph' | 'search' | 'relationships' | 'amendments' | 'temporal' | 'hybrid'
  const [activeSection, setActiveSection] = useState('graph');

  // Shared Cross-Section Selection State
  const [selectedEntityId, setSelectedEntityId] = useState('sec:in-patents-1970-s3');
  const [traversalStartNodeId, setTraversalStartNodeId] = useState('sec:in-patents-1970-s3');

  // Evidence Modal State
  const [evidenceModalOpen, setEvidenceModalOpen] = useState(false);
  const [evidenceModalData, setEvidenceModalData] = useState([]);
  const [evidenceModalTitle, setEvidenceModalTitle] = useState('Documentary Provenance Evidence');

  // Graph Database Health State
  const [healthData, setHealthData] = useState(null);
  const [isHealthLoading, setIsHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState(null);

  // Load Graph Health on Mount
  useEffect(() => {
    let isMounted = true;
    checkGraphHealth()
      .then((data) => {
        if (!isMounted) return;
        setHealthData(data);
        setIsHealthLoading(false);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.error('Failed to load graph health:', err);
        setHealthError(err.message || 'Graph database unavailable');
        setIsHealthLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  // Handlers for cross-component navigation
  const handleSelectEntity = (entityId) => {
    setSelectedEntityId(entityId);
  };

  const handleOpenInGraph = (entityId) => {
    setSelectedEntityId(entityId);
    setTraversalStartNodeId(entityId);
    setActiveSection('graph');
  };

  const handleViewAmendments = (entityId) => {
    setSelectedEntityId(entityId);
    setActiveSection('amendments');
  };

  const handleCheckTemporal = (entityId) => {
    setSelectedEntityId(entityId);
    setActiveSection('temporal');
  };

  const handleOpenEvidence = (records, title = 'Documentary Provenance Evidence') => {
    setEvidenceModalData(records);
    setEvidenceModalTitle(title);
    setEvidenceModalOpen(true);
  };

  return (
    <div className="kg-explorer-page">
      {/* Top Banner with Health Metrics & Back Button */}
      <div className="kg-page-header">
        <div className="kg-header-brand">
          {onBack && (
            <button
              type="button"
              className="btn-back-link"
              onClick={onBack}
              title="Return to Legal Chat"
            >
              ◀ Back to Chat
            </button>
          )}
          <div className="brand-title-group">
            <span className="brand-icon">🕸️</span>
            <div>
              <h2 className="brand-title">Knowledge Graph & Hybrid-RAG Explorer</h2>
              <p className="brand-subtitle">
                Interactive visualizer for canonical entities, statutory amendments, temporal validity, and documentary provenance.
              </p>
            </div>
          </div>
        </div>

        {/* Database Health Metrics Strip */}
        <div className="kg-health-strip">
          {isHealthLoading ? (
            <span className="health-loading">Connecting to Knowledge Graph...</span>
          ) : healthError ? (
            <span className="health-error-badge">⚠️ KG Unavailable</span>
          ) : healthData ? (
            <div className="health-metrics-pills">
              <span className="badge badge-health-status">
                ● {healthData.status?.toUpperCase() || 'HEALTHY'}
              </span>
              <span className="health-pill" title="Canonical Nodes in kg_nodes">
                Nodes: <strong>{healthData.nodes_count?.toLocaleString()}</strong>
              </span>
              <span className="health-pill" title="Relationships in kg_edges">
                Edges: <strong>{healthData.relationships_count?.toLocaleString()}</strong>
              </span>
              <span className="health-pill" title="Documentary Records in kg_provenance">
                Evidence: <strong>{healthData.provenance_count?.toLocaleString()}</strong>
              </span>
              <span className="health-pill" title="Temporal Lifecycles in kg_temporal_validity">
                Temporal: <strong>{healthData.temporal_records_count?.toLocaleString()}</strong>
              </span>
              <span className="health-pill schema-pill" title="Schema Version">
                v{healthData.schema_version}
              </span>
            </div>
          ) : null}
        </div>
      </div>

      {/* Navigation Sub-Tabs */}
      <div className="kg-subnav-tabs">
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'graph' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('graph')}
        >
          🕸️ Graph Visualizer
        </button>
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'search' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('search')}
        >
          🔍 Entity Search & Disambiguation
        </button>
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'relationships' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('relationships')}
        >
          🔗 Relationship Explorer
        </button>
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'amendments' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('amendments')}
        >
          📜 Amendments & History
        </button>
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'temporal' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('temporal')}
        >
          ⏱️ Temporal Status
        </button>
        <button
          type="button"
          className={`kg-tab-btn ${activeSection === 'hybrid' ? 'is-active' : ''}`}
          onClick={() => setActiveSection('hybrid')}
        >
          ⚡ Hybrid Retrieval
        </button>
      </div>

      {/* Main Content Area with Split Layout for Details Panel */}
      <div className="kg-main-layout">
        <div className="kg-primary-viewport">
          {/* Section 1: Graph Visualizer */}
          {activeSection === 'graph' && (
            <GraphVisualizer
              initialStartNodeId={traversalStartNodeId}
              onSelectEntity={handleSelectEntity}
              onViewEvidence={handleOpenEvidence}
            />
          )}

          {/* Section 2: Entity Search & Resolution */}
          {activeSection === 'search' && (
            <EntitySearch
              onSelectEntity={handleSelectEntity}
              onOpenInGraph={handleOpenInGraph}
            />
          )}

          {/* Section 3: Relationship Explorer */}
          {activeSection === 'relationships' && (
            <RelationshipExplorer
              initialEntityId={selectedEntityId}
              onSelectEntity={handleSelectEntity}
              onOpenInGraph={handleOpenInGraph}
              onViewEvidence={handleOpenEvidence}
            />
          )}

          {/* Section 4: Amendment Explorer */}
          {activeSection === 'amendments' && (
            <AmendmentExplorer
              initialEntityId={selectedEntityId}
              onSelectEntity={handleSelectEntity}
              onOpenInGraph={handleOpenInGraph}
              onViewEvidence={handleOpenEvidence}
            />
          )}

          {/* Section 5: Temporal Status Explorer */}
          {activeSection === 'temporal' && (
            <TemporalStatusExplorer
              initialEntityId={selectedEntityId}
              onSelectEntity={handleSelectEntity}
              onOpenInGraph={handleOpenInGraph}
            />
          )}

          {/* Section 6: Hybrid Retrieval Panel */}
          {activeSection === 'hybrid' && (
            <HybridRetrievalPanel
              onSelectEntity={handleSelectEntity}
              onOpenInGraph={handleOpenInGraph}
              onViewEvidence={handleOpenEvidence}
            />
          )}
        </div>

        {/* Collapsible / Sticky Sidebar: Selected Entity Details */}
        <div className="kg-sidebar-details">
          <EntityDetailsPanel
            entityId={selectedEntityId}
            onSelectEntity={handleSelectEntity}
            onOpenInGraph={handleOpenInGraph}
            onViewEvidence={handleOpenEvidence}
            onViewAmendments={handleViewAmendments}
            onCheckTemporal={handleCheckTemporal}
          />
        </div>
      </div>

      {/* Reusable Documentary Evidence Modal */}
      <EvidenceModal
        isOpen={evidenceModalOpen}
        onClose={() => setEvidenceModalOpen(false)}
        evidence={evidenceModalData}
        title={evidenceModalTitle}
      />
    </div>
  );
}

