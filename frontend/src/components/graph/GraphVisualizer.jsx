import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { traverseGraph } from '../../services/graphApi';

const TRAVERSAL_START_PRESETS = [
  { label: 'Patents S. 3(p)', id: 'sec:in-patents-1970-s3' },
  { label: 'Patents Act 1970', id: 'act:in-patents-1970' },
  { label: 'BDA 2002 Act', id: 'act:in-bda-2002' },
  { label: 'BDA 2002 S. 3', id: 'sec:in-bda-2002-s3' },
  { label: 'BDA Amendment Act 2023', id: 'act:in-bda-2023' },
  { label: 'BD Rules 2024 R. 13', id: 'rule:bd-rules-2024-r13' },
  { label: 'Brahmi Botanical', id: 'botanical:brahmi' },
  { label: 'Trikatu Churna', id: 'form:trikatu-churna' },
];

const RELATIONSHIP_TYPES = [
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

const CATEGORY_COLORS = {
  STATUTE: '#2563eb', // Blue
  ACT: '#2563eb',
  SECTION: '#4f46e5', // Indigo
  RULE: '#0891b2', // Cyan
  BOTANICAL: '#16a34a', // Green
  BOTANICAL_TAXON: '#16a34a',
  FORMULATION: '#059669', // Emerald
  CLASSICAL_FORMULATION: '#059669',
  INSTITUTION: '#d97706', // Amber
  AUTHORITY: '#d97706',
  JURISDICTION: '#64748b', // Slate
  DEFAULT: '#6b7280', // Gray
};

const CATEGORY_ICONS = {
  STATUTE: '🏛️',
  ACT: '🏛️',
  SECTION: '📜',
  RULE: '📋',
  BOTANICAL: '🌿',
  BOTANICAL_TAXON: '🌿',
  FORMULATION: '💊',
  CLASSICAL_FORMULATION: '💊',
  INSTITUTION: '🏢',
  AUTHORITY: '🏢',
  JURISDICTION: '🌐',
  DEFAULT: '📍',
};

export default function GraphVisualizer({
  initialStartNodeId = 'sec:in-patents-1970-s3',
  onSelectEntity,
  onViewEvidence,
}) {
  // Traversal Controls State
  const [startNodeInput, setStartNodeInput] = useState(initialStartNodeId);
  const [activeStartNodeId, setActiveStartNodeId] = useState(initialStartNodeId);
  const [direction, setDirection] = useState('outgoing');
  const [maxDepth, setMaxDepth] = useState(2); // Strict <= 2
  const [selectedRelType, setSelectedRelType] = useState('ALL');
  const [limit, setLimit] = useState(30);

  // Traversal Data & Status
  const [traversalData, setTraversalData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  // Graph Layout & Interaction State
  const [nodePositions, setNodePositions] = useState({});
  const [selectedNodeId, setSelectedNodeId] = useState(initialStartNodeId);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [isDraggingNode, setIsDraggingNode] = useState(null);

  // Zoom & Pan Viewport State
  const [transform, setTransform] = useState({ x: 400, y: 300, k: 1 });
  const [isPanning, setIsPanning] = useState(false);
  const [panStart, setPanStart] = useState({ x: 0, y: 0 });

  const svgRef = useRef(null);

  useEffect(() => {
    if (initialStartNodeId && initialStartNodeId !== activeStartNodeId) {
      setStartNodeInput(initialStartNodeId);
      setActiveStartNodeId(initialStartNodeId);
      setSelectedNodeId(initialStartNodeId);
    }
  }, [initialStartNodeId, activeStartNodeId]);

  // Fast Deterministic Radial / Spring Layout
  const calculateInitialLayout = useCallback((nodes, edges, centerId) => {
    const positions = {};
    const width = 800;
    const height = 600;
    const centerX = width / 2;
    const centerY = height / 2;

    const count = nodes.length;
    if (count === 0) {
      setNodePositions({});
      return;
    }

    // Place center node
    positions[centerId] = { x: centerX, y: centerY };

    // Separate other nodes into hop 1 and hop 2
    const hop1 = [];
    const hop2 = [];

    // Find 1-hop neighbors from edges
    const directNeighbors = new Set();
    edges.forEach((e) => {
      if (e.source_id === centerId) directNeighbors.add(e.target_id);
      if (e.target_id === centerId) directNeighbors.add(e.source_id);
    });

    nodes.forEach((n) => {
      if (n.id === centerId) return;
      if (directNeighbors.has(n.id)) {
        hop1.push(n.id);
      } else {
        hop2.push(n.id);
      }
    });

    // Place Hop 1 in inner circle
    const r1 = Math.min(220, Math.max(140, hop1.length * 28));
    hop1.forEach((id, idx) => {
      const angle = (2 * Math.PI * idx) / (hop1.length || 1);
      positions[id] = {
        x: centerX + r1 * Math.cos(angle),
        y: centerY + r1 * Math.sin(angle),
      };
    });

    // Place Hop 2 in outer circle
    const r2 = r1 + 140;
    hop2.forEach((id, idx) => {
      const angle = (2 * Math.PI * idx) / (hop2.length || 1) + 0.3;
      positions[id] = {
        x: centerX + r2 * Math.cos(angle),
        y: centerY + r2 * Math.sin(angle),
      };
    });

    // Handle any remaining unplaced nodes
    nodes.forEach((n, idx) => {
      if (!positions[n.id]) {
        const angle = (2 * Math.PI * idx) / count;
        positions[n.id] = {
          x: centerX + 200 * Math.cos(angle),
          y: centerY + 200 * Math.sin(angle),
        };
      }
    });

    setNodePositions(positions);
    // Center viewport
    setTransform({ x: 0, y: 0, k: 1 });
  }, []);

  // Execute Graph Traversal
  const loadTraversal = useCallback(
    (nodeId) => {
      if (!nodeId || !nodeId.trim()) return;

      setIsLoading(true);
      setErrorMessage(null);
      setSelectedEdge(null);

      // Enforce strict client-side limit: maxDepth cannot exceed 2
      const boundedDepth = Math.min(2, Math.max(1, parseInt(maxDepth, 10) || 2));

      traverseGraph({
        startNodeId: nodeId.trim(),
        relationshipTypes: selectedRelType === 'ALL' ? null : [selectedRelType],
        direction,
        maxDepth: boundedDepth,
        limit,
      })
        .then((data) => {
          setTraversalData(data);
          calculateInitialLayout(data.nodes || [], data.edges || [], nodeId.trim());
        })
        .catch((err) => {
          console.error('Traversal failed:', err);
          setErrorMessage(err.message || 'Graph traversal failed.');
        })
        .finally(() => {
          setIsLoading(false);
        });
    },
    [direction, maxDepth, selectedRelType, limit, calculateInitialLayout]
  );

  useEffect(() => {
    loadTraversal(activeStartNodeId);
  }, [activeStartNodeId, loadTraversal]);

  // Traversal Form Submit
  const handleFormSubmit = (e) => {
    if (e) e.preventDefault();
    if (startNodeInput.trim()) {
      setActiveStartNodeId(startNodeInput.trim());
      setSelectedNodeId(startNodeInput.trim());
    }
  };

  // Node Selection
  const handleNodeClick = (node, e) => {
    e.stopPropagation();
    setSelectedNodeId(node.id);
    setSelectedEdge(null);
    if (onSelectEntity) {
      onSelectEntity(node.id);
    }
  };

  // Edge Selection
  const handleEdgeClick = (edge, e) => {
    e.stopPropagation();
    setSelectedEdge(edge);
    setSelectedNodeId(null);
  };

  // Zoom Controls
  const handleZoom = (factor) => {
    setTransform((prev) => {
      const newK = Math.max(0.3, Math.min(3.0, prev.k * factor));
      return { ...prev, k: newK };
    });
  };

  const handleResetView = () => {
    setTransform({ x: 0, y: 0, k: 1 });
    if (activeStartNodeId) {
      setSelectedNodeId(activeStartNodeId);
      setSelectedEdge(null);
    }
  };

  const handleFitToScreen = () => {
    setTransform({ x: 40, y: 30, k: 0.85 });
  };

  // Pan Handlers (Mouse Drag on Background)
  const handleMouseDown = (e) => {
    if (e.target.tagName === 'svg' || e.target.classList.contains('graph-canvas-bg')) {
      setIsPanning(true);
      setPanStart({ x: e.clientX - transform.x, y: e.clientY - transform.y });
    }
  };

  const handleMouseMove = (e) => {
    if (isPanning) {
      setTransform((prev) => ({
        ...prev,
        x: e.clientX - panStart.x,
        y: e.clientY - panStart.y,
      }));
    } else if (isDraggingNode) {
      const svgRect = svgRef.current?.getBoundingClientRect();
      if (!svgRect) return;
      const mouseX = (e.clientX - svgRect.left - transform.x) / transform.k;
      const mouseY = (e.clientY - svgRect.top - transform.y) / transform.k;

      setNodePositions((prev) => ({
        ...prev,
        [isDraggingNode]: { x: mouseX, y: mouseY },
      }));
    }
  };

  const handleMouseUp = () => {
    setIsPanning(false);
    setIsDraggingNode(null);
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    handleZoom(factor);
  };

  // Map nodes to easy lookup
  const nodesMap = useMemo(() => {
    const map = {};
    if (traversalData?.nodes) {
      traversalData.nodes.forEach((n) => {
        map[n.id] = n;
      });
    }
    return map;
  }, [traversalData]);

  const selectedNode = selectedNodeId ? nodesMap[selectedNodeId] : null;

  return (
    <div className="graph-visualizer-container">
      {/* Traversal Controls Bar */}
      <div className="visualizer-controls-bar">
        <form onSubmit={handleFormSubmit} className="traversal-form-inline">
          <div className="control-item anchor-item">
            <label htmlFor="vis-start-node">Anchor Entity</label>
            <input
              id="vis-start-node"
              type="text"
              className="form-control font-mono"
              placeholder="Canonical entity ID (e.g. sec:in-patents-1970-s3)"
              value={startNodeInput}
              onChange={(e) => setStartNodeInput(e.target.value)}
              disabled={isLoading}
            />
          </div>

          <div className="control-item">
            <label htmlFor="vis-direction">Direction</label>
            <select
              id="vis-direction"
              className="form-control form-select"
              value={direction}
              onChange={(e) => setDirection(e.target.value)}
              disabled={isLoading}
            >
              <option value="outgoing">Outgoing (➔)</option>
              <option value="incoming">Incoming (⬅)</option>
              <option value="both">Both Directions (⇄)</option>
            </select>
          </div>

          {/* Strict Depth <= 2 Restriction */}
          <div className="control-item depth-item">
            <label htmlFor="vis-depth">Max Depth</label>
            <select
              id="vis-depth"
              className="form-control form-select depth-select"
              value={maxDepth}
              onChange={(e) => setMaxDepth(Number(e.target.value))}
              disabled={isLoading}
            >
              <option value="1">1 Hop (Direct Neighbors)</option>
              <option value="2">2 Hops (Bounded Horizon)</option>
            </select>
          </div>

          <div className="control-item">
            <label htmlFor="vis-rel-type">Predicate</label>
            <select
              id="vis-rel-type"
              className="form-control form-select"
              value={selectedRelType}
              onChange={(e) => setSelectedRelType(e.target.value)}
              disabled={isLoading}
            >
              {RELATIONSHIP_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div className="control-item limit-item">
            <label htmlFor="vis-limit">Node Cap</label>
            <select
              id="vis-limit"
              className="form-control form-select"
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              disabled={isLoading}
            >
              <option value="15">15 Nodes</option>
              <option value="30">30 Nodes</option>
              <option value="50">50 Nodes</option>
              <option value="100">100 Nodes</option>
            </select>
          </div>

          <div className="control-item btn-item">
            <label>&nbsp;</label>
            <button
              type="submit"
              className="btn btn-primary btn-traverse-go"
              disabled={isLoading || !startNodeInput.trim()}
            >
              {isLoading ? 'Traversing...' : 'Traverse Graph ➔'}
            </button>
          </div>
        </form>

        {/* Quick Anchor Presets */}
        <div className="visualizer-presets-row">
          <span className="presets-label">Quick Anchors:</span>
          <div className="preset-chips">
            {TRAVERSAL_START_PRESETS.map((p, idx) => (
              <button
                key={idx}
                type="button"
                className="preset-chip-btn font-mono"
                onClick={() => {
                  setStartNodeInput(p.id);
                  setActiveStartNodeId(p.id);
                  setSelectedNodeId(p.id);
                }}
                disabled={isLoading}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Traversal Warnings / Diagnostics */}
      {traversalData?.truncated && (
        <div className="graph-truncation-banner">
          <span className="banner-icon">⚠️</span>
          <span>
            Display capped at {limit} nodes for smooth interactive rendering. Higher-degree neighbors are truncated.
          </span>
        </div>
      )}

      {errorMessage && (
        <div className="api-error-card" role="alert">
          <span className="error-icon">⚠️</span>
          <div className="error-body">
            <strong>Traversal Error:</strong> {errorMessage}
          </div>
        </div>
      )}

      {/* Main Interactive Canvas Area */}
      <div className="canvas-wrapper">
        {/* On-Canvas Toolbar Controls */}
        <div className="canvas-toolbar">
          <button
            type="button"
            className="toolbar-btn"
            onClick={() => handleZoom(1.2)}
            title="Zoom In"
            aria-label="Zoom in"
          >
            ➕
          </button>
          <button
            type="button"
            className="toolbar-btn"
            onClick={() => handleZoom(0.8)}
            title="Zoom Out"
            aria-label="Zoom out"
          >
            ➖
          </button>
          <button
            type="button"
            className="toolbar-btn"
            onClick={handleFitToScreen}
            title="Fit to Viewport"
            aria-label="Fit to screen"
          >
            ⛶
          </button>
          <button
            type="button"
            className="toolbar-btn"
            onClick={handleResetView}
            title="Reset View"
            aria-label="Reset view"
          >
            ↺
          </button>
        </div>

        {/* Category Legend Overlay */}
        <div className="canvas-legend">
          <span className="legend-title">Entity Categories:</span>
          <div className="legend-pills">
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.STATUTE }}>
              🏛️ Statute / Act
            </span>
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.SECTION }}>
              📜 Section
            </span>
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.RULE }}>
              📋 Rule
            </span>
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.BOTANICAL }}>
              🌿 Botanical
            </span>
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.FORMULATION }}>
              💊 Formulation
            </span>
            <span className="legend-pill" style={{ borderColor: CATEGORY_COLORS.INSTITUTION }}>
              🏢 Institution
            </span>
          </div>
        </div>

        {/* SVG Viewport */}
        <svg
          ref={svgRef}
          className="graph-svg-canvas"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onWheel={handleWheel}
        >
          {/* Background rect for click-to-deselect and drag-pan */}
          <rect
            width="100%"
            height="100%"
            className="graph-canvas-bg"
            fill="transparent"
            onClick={() => {
              setSelectedNodeId(null);
              setSelectedEdge(null);
            }}
          />

          {/* SVG Definitions for Arrow Markers */}
          <defs>
            <marker
              id="graph-arrow-default"
              viewBox="0 0 10 10"
              refX="26"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8" />
            </marker>
            <marker
              id="graph-arrow-selected"
              viewBox="0 0 10 10"
              refX="26"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#8b5cf6" />
            </marker>
          </defs>

          {/* Transform Container */}
          <g transform={`translate(${transform.x}, ${transform.y}) scale(${transform.k})`}>
            {/* 1. Edges Layer */}
            {traversalData?.edges &&
              traversalData.edges.map((edge, idx) => {
                const src = nodePositions[edge.source_id];
                const tgt = nodePositions[edge.target_id];
                if (!src || !tgt) return null;

                const isEdgeSelected =
                  selectedEdge &&
                  selectedEdge.source_id === edge.source_id &&
                  selectedEdge.target_id === edge.target_id &&
                  selectedEdge.relationship_type === edge.relationship_type;

                const isNodeConnected =
                  selectedNodeId &&
                  (selectedNodeId === edge.source_id || selectedNodeId === edge.target_id);

                const midX = (src.x + tgt.x) / 2;
                const midY = (src.y + tgt.y) / 2;

                return (
                  <g
                    key={`${edge.source_id}-${edge.relationship_type}-${edge.target_id}-${idx}`}
                    className={`graph-edge-group ${isEdgeSelected ? 'is-selected' : ''} ${isNodeConnected ? 'is-highlighted' : ''}`}
                    onClick={(e) => handleEdgeClick(edge, e)}
                  >
                    <line
                      x1={src.x}
                      y1={src.y}
                      x2={tgt.x}
                      y2={tgt.y}
                      className="graph-edge-line"
                      markerEnd={
                        isEdgeSelected
                          ? 'url(#graph-arrow-selected)'
                          : 'url(#graph-arrow-default)'
                      }
                    />

                    {/* Edge Label Badge */}
                    <g transform={`translate(${midX}, ${midY})`}>
                      <rect
                        x="-38"
                        y="-10"
                        width="76"
                        height="20"
                        rx="10"
                        className="edge-label-bg"
                      />
                      <text x="0" y="3" textAnchor="middle" className="edge-label-text">
                        {edge.relationship_type}
                      </text>
                    </g>
                  </g>
                );
              })}

            {/* 2. Nodes Layer */}
            {traversalData?.nodes &&
              traversalData.nodes.map((node) => {
                const pos = nodePositions[node.id];
                if (!pos) return null;

                const isCenter = node.id === activeStartNodeId;
                const isSelected = selectedNodeId === node.id;
                const nodeType = node.node_type || 'DEFAULT';
                const nodeColor = CATEGORY_COLORS[nodeType] || CATEGORY_COLORS.DEFAULT;
                const nodeIcon = CATEGORY_ICONS[nodeType] || CATEGORY_ICONS.DEFAULT;

                return (
                  <g
                    key={node.id}
                    transform={`translate(${pos.x}, ${pos.y})`}
                    className={`graph-node-group ${isSelected ? 'is-selected' : ''} ${isCenter ? 'is-anchor' : ''}`}
                    onClick={(e) => handleNodeClick(node, e)}
                    onMouseDown={(e) => {
                      e.stopPropagation();
                      setIsDraggingNode(node.id);
                    }}
                  >
                    {/* Outer Glow Halo for Selected or Anchor */}
                    {(isSelected || isCenter) && (
                      <circle
                        r={isCenter ? 32 : 28}
                        className={isCenter ? 'node-halo-anchor' : 'node-halo-selected'}
                      />
                    )}

                    {/* Main Node Circle */}
                    <circle
                      r={isCenter ? 24 : 20}
                      fill={nodeColor}
                      className="node-body-circle"
                    />

                    {/* Center Icon */}
                    <text
                      x="0"
                      y="5"
                      textAnchor="middle"
                      className="node-icon-text"
                      fontSize={isCenter ? 14 : 12}
                    >
                      {nodeIcon}
                    </text>

                    {/* Node Label Text */}
                    <g transform="translate(0, 32)">
                      <rect
                        x="-55"
                        y="-8"
                        width="110"
                        height="18"
                        rx="4"
                        className="node-label-pill-bg"
                      />
                      <text
                        x="0"
                        y="5"
                        textAnchor="middle"
                        className="node-label-caption font-mono"
                      >
                        {(node.display_name || node.canonical_name || node.id).slice(0, 18)}
                      </text>
                    </g>
                  </g>
                );
              })}
          </g>
        </svg>

        {/* Empty State Overlay */}
        {traversalData && traversalData.nodes.length === 0 && !isLoading && (
          <div className="canvas-empty-overlay">
            <span className="empty-icon">🕸️</span>
            <h4>No Connecting Entities Found</h4>
            <p>
              No relationships connected to <code>{activeStartNodeId}</code> match the selected direction or predicate filter.
            </p>
          </div>
        )}
      </div>

      {/* Selected Edge or Selected Node Quick Details Drawer */}
      {selectedEdge && (
        <div className="selection-quick-drawer">
          <div className="drawer-header">
            <div className="drawer-title-group">
              <span className="drawer-icon">🔗</span>
              <h4 className="drawer-title">
                Relationship: <code>{selectedEdge.relationship_type}</code>
              </h4>
            </div>
            <button
              type="button"
              className="btn-drawer-close"
              onClick={() => setSelectedEdge(null)}
            >
              ✕
            </button>
          </div>

          <div className="drawer-body">
            <div className="edge-connection-summary">
              <div className="conn-node">
                <span className="conn-label">Source Node:</span>
                <code className="font-mono">{selectedEdge.source_id}</code>
              </div>
              <span className="conn-arrow">➔ [{selectedEdge.relationship_type}] ➔</span>
              <div className="conn-node">
                <span className="conn-label">Target Node:</span>
                <code className="font-mono">{selectedEdge.target_id}</code>
              </div>
            </div>

            {/* Edge Provenance Record Button */}
            {traversalData?.edge_provenance &&
              traversalData.edge_provenance[selectedEdge.id || `${selectedEdge.source_id}-${selectedEdge.relationship_type}-${selectedEdge.target_id}`] && (
                <div className="edge-evidence-action">
                  <button
                    type="button"
                    className="btn btn-outline-primary btn-sm"
                    onClick={() => {
                      const key = selectedEdge.id || `${selectedEdge.source_id}-${selectedEdge.relationship_type}-${selectedEdge.target_id}`;
                      const prov = traversalData.edge_provenance[key] || [];
                      if (onViewEvidence) {
                        onViewEvidence(
                          prov,
                          `Edge Provenance: ${selectedEdge.source_id} ➔ ${selectedEdge.target_id}`
                        );
                      }
                    }}
                  >
                    🛡️ Inspect Edge Provenance Records
                  </button>
                </div>
              )}
          </div>
        </div>
      )}

      {selectedNode && (
        <div className="selection-quick-drawer">
          <div className="drawer-header">
            <div className="drawer-title-group">
              <span className="drawer-icon">{CATEGORY_ICONS[selectedNode.node_type] || '📍'}</span>
              <h4 className="drawer-title">
                {selectedNode.display_name || selectedNode.canonical_name}
              </h4>
              <span className="badge badge-node-type">{selectedNode.node_type}</span>
            </div>
            <button
              type="button"
              className="btn-drawer-close"
              onClick={() => setSelectedNodeId(null)}
            >
              ✕
            </button>
          </div>

          <div className="drawer-body">
            <div className="node-quick-meta">
              <span>Canonical ID: <code className="font-mono">{selectedNode.id}</code></span>
              <span> | Jurisdiction: <strong>{selectedNode.jurisdiction}</strong></span>
            </div>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-sm btn-outline-primary"
                onClick={() => {
                  setStartNodeInput(selectedNode.id);
                  setActiveStartNodeId(selectedNode.id);
                }}
              >
                Set as Traversal Anchor ➔
              </button>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => onSelectEntity && onSelectEntity(selectedNode.id)}
              >
                Open Full Details Panel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
