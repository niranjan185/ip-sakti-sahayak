import React from 'react';
import {
  Scale,
  MessageSquare,
  FlaskConical,
  ClipboardCheck,
  BookOpen,
  ScrollText,
  Network,
  GitBranch,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';

export const NAV_MODULES = [
  {
    id: 'chat',
    label: 'Legal Chat',
    description: 'Source-grounded statutory, treaty & comparative RAG research',
    icon: MessageSquare,
  },
  {
    id: 'classify',
    label: 'Classifier',
    description: 'Diagnostic classification for Classical, Proprietary & ASU categories',
    icon: FlaskConical,
  },
  {
    id: 'abs',
    label: 'ABS Assessment',
    description: 'Biological Diversity Act (NBA / SBB) regulatory pathway assessment',
    icon: ClipboardCheck,
  },
  {
    id: 'classical',
    label: 'Classical Explorer',
    description: 'First Schedule treatises, PCIM&H monographs & botanical taxonomy',
    icon: BookOpen,
  },
  {
    id: 'prior-art',
    label: 'Prior-Art Matcher',
    description: 'Section 3(p) polyherbal composition overlap & prior-art evaluation',
    icon: ScrollText,
  },
  {
    id: 'graph',
    label: 'Knowledge Graph',
    description: 'Interactive legal entity graph, amendments, temporal validity & Hybrid-RAG',
    icon: Network,
  },
  {
    id: 'orchestrator',
    label: 'Multi-Source Orchestrator',
    description: 'Coordinated multi-agent legal research planning & report synthesis',
    icon: GitBranch,
  },
];

export default function Sidebar({
  activeMode = 'chat',
  onSelectMode,
  isCollapsed = false,
  onToggleCollapse,
  isMobileOpen = false,
  onCloseMobile,
}) {
  const handleSelect = (modeId) => {
    if (onSelectMode) onSelectMode(modeId);
    if (onCloseMobile) onCloseMobile();
  };

  return (
    <>
      {isMobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`saas-sidebar ${isCollapsed ? 'is-collapsed' : ''} ${isMobileOpen ? 'is-mobile-open' : ''}`}
        aria-label="Primary module navigation"
      >
        {/* Brand Header */}
        <div className="sidebar-brand">
          <div className="sidebar-brand-mark" aria-hidden="true">
            <Scale size={18} strokeWidth={2} />
          </div>
          {!isCollapsed && (
            <div className="sidebar-brand-text">
              <span className="sidebar-app-name">IP-SAKTI Sahayak</span>
              <span className="sidebar-app-tagline">Ayurveda Legal AI</span>
            </div>
          )}
          {onCloseMobile && (
            <button
              type="button"
              className="sidebar-mobile-close"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
            >
              <X size={18} />
            </button>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="sidebar-nav" aria-label="Research Modules">
          {!isCollapsed && (
            <div className="sidebar-section-label">Research Modules</div>
          )}
          <ul className="sidebar-nav-list">
            {NAV_MODULES.map((mod) => {
              const IconComp = mod.icon;
              const isActive = activeMode === mod.id;
              return (
                <li key={mod.id} className="sidebar-nav-item-wrap">
                  <button
                    type="button"
                    onClick={() => handleSelect(mod.id)}
                    className={`sidebar-nav-btn ${isActive ? 'is-active' : ''}`}
                    aria-current={isActive ? 'page' : undefined}
                    title={isCollapsed ? mod.label : mod.description}
                  >
                    <IconComp size={18} strokeWidth={1.9} className="sidebar-nav-icon" aria-hidden="true" />
                    {!isCollapsed && (
                      <span className="sidebar-nav-label">{mod.label}</span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Sidebar Footer Collapse Toggle (Desktop) */}
        <div className="sidebar-footer">
          <button
            type="button"
            className="sidebar-collapse-btn"
            onClick={onToggleCollapse}
            aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={isCollapsed ? 'Expand navigation' : 'Collapse navigation'}
          >
            {isCollapsed ? (
              <PanelLeftOpen size={18} strokeWidth={1.9} />
            ) : (
              <>
                <PanelLeftClose size={18} strokeWidth={1.9} />
                <span>Collapse Sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  );
}
