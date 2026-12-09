import React, { useState, useRef, useEffect } from 'react';
import {
  Scale,
  Leaf,
  Info,
  X,
  AlertTriangle,
  FlaskConical,
  ClipboardCheck,
  BookOpen,
  ScrollText,
  Network,
  GitBranch,
  ArrowRight,
} from 'lucide-react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import { JURISDICTION_OPTIONS } from './components/JurisdictionSelector';
import ExamplePrompts from './components/ExamplePrompts';
import MessageItem from './components/MessageItem';
import ChatInput from './components/ChatInput';
import ClassificationWizard from './components/ClassificationWizard';
import ABSWizard from './components/ABSWizard';
import ClassicalExplorer from './components/ClassicalExplorer';
import PriorArtReport from './components/PriorArtReport';
import KnowledgeGraphExplorer from './components/graph/KnowledgeGraphExplorer';
import OrchestratorView from './components/OrchestratorView';
import AuthModal from './components/AuthModal';
import { fetchCurrentUser, logoutUser, submitLegalQuery } from './api';
import './App.css';
import './components/speech/speech.css';
import './styles/saas.css';

const QUICK_MODULE_CARDS = [
  {
    id: 'classify',
    title: 'Product Classifier',
    desc: '4-step diagnostic for Classical, Proprietary ASU, Phytopharmaceutical & Ayurveda Aahar.',
    icon: FlaskConical,
  },
  {
    id: 'abs',
    title: 'ABS Assessment',
    desc: 'NBA Forms I–IV, SBB intimation & 2023 Biological Diversity Act exemptions.',
    icon: ClipboardCheck,
  },
  {
    id: 'classical',
    title: 'Classical Explorer',
    desc: 'First Schedule treatises, PCIM&H pharmacopoeial monographs & botanical synonyms.',
    icon: BookOpen,
  },
  {
    id: 'prior-art',
    title: 'Prior-Art Matcher',
    desc: 'Section 3(p) polyherbal composition overlap & 5-tier similarity analysis.',
    icon: ScrollText,
  },
  {
    id: 'graph',
    title: 'Knowledge Graph',
    desc: 'Explore canonical entities, relationships, amendments & Hybrid Graph-RAG.',
    icon: Network,
  },
  {
    id: 'orchestrator',
    title: 'Research Orchestrator',
    desc: 'Multi-agent planning, cross-specialist aggregation & grounded report synthesis.',
    icon: GitBranch,
  },
];

export default function App() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const [activeMode, setActiveMode] = useState('chat');
  const [activeJurisdiction, setActiveJurisdiction] = useState('INDIA');
  const [activeCategory, setActiveCategory] = useState(null);
  const [responseLanguage, setResponseLanguage] = useState('en');
  const [queryLanguage] = useState(null);
  const [boundaryNotice, setBoundaryNotice] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);
  const messagesEndRef = useRef(null);
  const chatScrollRef = useRef(null);

  useEffect(() => {
    fetchCurrentUser().then((user) => {
      if (user) setCurrentUser(user);
    });
  }, []);

  const handleLogout = async () => {
    await logoutUser();
    setCurrentUser(null);
  };

  useEffect(() => {
    if (messages.length > 0 || isLoading) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    } else if (chatScrollRef.current) {
      chatScrollRef.current.scrollTop = 0;
      requestAnimationFrame(() => {
        if (chatScrollRef.current) chatScrollRef.current.scrollTop = 0;
      });
    }
  }, [messages, isLoading, activeMode]);

  const handleSelectJurisdiction = (jur) => {
    if (jur === activeJurisdiction || isLoading) return;
    setActiveJurisdiction(jur);
    if (messages.length > 0) {
      setBoundaryNotice(
        `Retrieval boundary updated to ${jur}. Prior inquiries retain their historical context.`
      );
      setTimeout(() => setBoundaryNotice(null), 5000);
    }
  };

  const handleSendQuery = async (queryText) => {
    if (!queryText.trim() || isLoading) return;

    setErrorMessage(null);
    const userMsgId = Date.now().toString();
    const userMessage = {
      id: userMsgId,
      sender: 'user',
      text: queryText.trim(),
      jurisdiction: activeJurisdiction,
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const categoryId = activeCategory ? activeCategory.categoryId : null;
      const responseData = await submitLegalQuery(
        queryText.trim(),
        activeJurisdiction,
        categoryId,
        queryLanguage,
        responseLanguage
      );
      const assistantMessage = {
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        data: responseData,
        jurisdiction: responseData.jurisdiction || activeJurisdiction,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      console.error('API Error:', err);
      setErrorMessage(
        err.message || 'An unexpected error occurred while communicating with the backend.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setMessages([]);
    setErrorMessage(null);
    setBoundaryNotice(null);
  };

  const handleCompleteDiagnosis = (categoryId, displayName) => {
    if (categoryId && displayName) {
      setActiveCategory({ categoryId, displayName });
    } else {
      setActiveCategory(null);
    }
    setActiveMode('chat');
  };

  const handleClearCategory = () => {
    setActiveCategory(null);
  };

  const activeJurOption =
    JURISDICTION_OPTIONS.find((o) => o.id === activeJurisdiction) || JURISDICTION_OPTIONS[0];
  const isWideModule = activeMode === 'graph' || activeMode === 'orchestrator';

  return (
    <div className="saas-shell">
      <Sidebar
        activeMode={activeMode}
        onSelectMode={setActiveMode}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        isMobileOpen={isMobileNavOpen}
        onCloseMobile={() => setIsMobileNavOpen(false)}
      />

      <div className="saas-workspace">
        <Header
          activeMode={activeMode}
          activeCategory={activeCategory}
          onClearCategory={handleClearCategory}
          activeJurisdiction={activeJurisdiction}
          onSelectJurisdiction={handleSelectJurisdiction}
          isJurisdictionDisabled={isLoading}
          currentUser={currentUser}
          onOpenLogin={() => setIsAuthModalOpen(true)}
          onLogout={handleLogout}
          selectedResponseLanguage={responseLanguage}
          onSelectResponseLanguage={setResponseLanguage}
          onOpenMobileNav={() => setIsMobileNavOpen(true)}
        />

        {activeMode === 'chat' ? (
          <div className="saas-chat-layout">
            <main ref={chatScrollRef} className="saas-chat-scroll" aria-label="Legal research conversation">
              <div className="saas-chat-column">
                {/* Active Formulation Context Strip */}
                {activeCategory && (
                  <div className="saas-context-strip">
                    <div className="context-bar-left">
                      <Leaf size={16} strokeWidth={2} className="context-strip-icon" aria-hidden="true" />
                      <div className="context-bar-text">
                        <span className="context-bar-title">Formulation Context:</span>{' '}
                        <strong className="context-bar-category">{activeCategory.displayName}</strong>
                        <span className="context-bar-sub">
                          {' '}
                          {activeJurisdiction === 'INTERNATIONAL'
                            ? '(ASU/FSSAI context applies primarily to Indian compliance)'
                            : '(Soft category boosts applied to statutory retrieval)'}
                        </span>
                      </div>
                    </div>
                    <div className="context-bar-actions">
                      <button
                        type="button"
                        className="btn-context-action"
                        onClick={() => setActiveMode('classify')}
                      >
                        Re-classify
                      </button>
                      <button
                        type="button"
                        className="btn-context-action btn-context-clear"
                        onClick={handleClearCategory}
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                )}

                {/* Jurisdiction Switch Notice */}
                {boundaryNotice && (
                  <div className="boundary-switch-toast" role="status">
                    <Info size={16} strokeWidth={2} className="toast-icon" aria-hidden="true" />
                    <span className="toast-text">{boundaryNotice}</span>
                    <button
                      type="button"
                      onClick={() => setBoundaryNotice(null)}
                      className="btn-toast-dismiss"
                      aria-label="Dismiss notice"
                    >
                      <X size={14} />
                    </button>
                  </div>
                )}

                {/* Empty / Welcome State */}
                {messages.length === 0 && (
                  <section className="chat-empty-state" aria-label="Research workspace overview">
                    <div className="empty-hero-card">
                      <div className="empty-hero-top">
                        <div className="empty-hero-icon" aria-hidden="true">
                          <Scale size={22} strokeWidth={2} />
                        </div>
                        <div>
                          <h2 className="empty-hero-title">
                            Ayurvedic IPR, Traditional Knowledge &amp; Regulatory Research
                          </h2>
                          <p className="empty-hero-subtitle">
                            Citation-grounded legal research across Patents Act Section 3(p), Biological Diversity Act (ABS), Drugs &amp; Cosmetics / FSSAI rules, and international treaties.
                          </p>
                        </div>
                      </div>

                      <div className="empty-boundary-bar">
                        <span className="empty-boundary-label">
                          Active Boundary: <strong>{activeJurOption.label}</strong>
                        </span>
                        <span className="empty-boundary-desc">{activeJurOption.desc}</span>
                      </div>
                    </div>

                    <ExamplePrompts
                      onSelectPrompt={handleSendQuery}
                      disabled={isLoading}
                      activeCategoryId={activeCategory?.categoryId}
                      activeJurisdiction={activeJurisdiction}
                    />

                    <div className="quick-tools-section">
                      <div className="quick-tools-header">Specialized Legal &amp; Compliance Workflows</div>
                      <div className="quick-tools-grid">
                        {QUICK_MODULE_CARDS.map((card) => {
                          const IconComp = card.icon;
                          return (
                            <button
                              key={card.id}
                              type="button"
                              className="quick-tool-card"
                              onClick={() => setActiveMode(card.id)}
                            >
                              <div className="quick-tool-top">
                                <span className="quick-tool-icon" aria-hidden="true">
                                  <IconComp size={16} strokeWidth={2} />
                                </span>
                                <span className="quick-tool-title">{card.title}</span>
                                <ArrowRight size={14} className="quick-tool-arrow" aria-hidden="true" />
                              </div>
                              <p className="quick-tool-desc">{card.desc}</p>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  </section>
                )}

                {/* Conversation Messages Stream */}
                {messages.length > 0 && (
                  <div className="messages-stream">
                    {messages.map((msg) => (
                      <MessageItem key={msg.id} message={msg} />
                    ))}
                  </div>
                )}

                {/* Loading State */}
                {isLoading && (
                  <div className="message-wrapper message-assistant">
                    <div className="assistant-card assistant-card-loading" role="status">
                      <div className="loading-content">
                        <div className="spinner-large" />
                        <div className="loading-text-group">
                          <p className="loading-status">
                            Retrieving and Verifying Legal Evidence ({activeJurisdiction})...
                          </p>
                          <p className="loading-substatus">
                            Territorial Boundary Guard · Dual-Vector Retrieval · Hierarchy Reranking · Two-Tier Verification
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* Error Banner */}
                {errorMessage && (
                  <div className="error-banner" role="alert">
                    <AlertTriangle size={18} strokeWidth={2} className="error-icon" aria-hidden="true" />
                    <div className="error-text-group">
                      <strong>Inquiry Processing Error:</strong> {errorMessage}
                    </div>
                    <button
                      type="button"
                      onClick={() => setErrorMessage(null)}
                      className="btn-dismiss-error"
                      aria-label="Dismiss error"
                    >
                      <X size={15} />
                    </button>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>
            </main>

            <footer className="saas-chat-footer">
              <ChatInput
                onSubmit={handleSendQuery}
                isLoading={isLoading}
                onReset={handleReset}
                hasMessages={messages.length > 0}
                activeCategory={activeCategory}
                activeJurisdiction={activeJurisdiction}
                responseLanguage={responseLanguage}
                onSelectResponseLanguage={setResponseLanguage}
                queryLanguage={queryLanguage}
              />
            </footer>
          </div>
        ) : (
          <main className="saas-module-scroll">
            <div className={`saas-module-container ${isWideModule ? 'is-wide' : ''}`}>
              {activeMode === 'classify' && (
                <ClassificationWizard
                  onCompleteDiagnosis={handleCompleteDiagnosis}
                  onCancel={() => setActiveMode('chat')}
                  initialCategory={activeCategory}
                />
              )}

              {activeMode === 'abs' && (
                <ABSWizard onCancel={() => setActiveMode('chat')} />
              )}

              {activeMode === 'classical' && (
                <ClassicalExplorer onBack={() => setActiveMode('chat')} />
              )}

              {activeMode === 'prior-art' && (
                <PriorArtReport onBack={() => setActiveMode('chat')} />
              )}

              {activeMode === 'graph' && (
                <KnowledgeGraphExplorer onBack={() => setActiveMode('chat')} />
              )}

              {activeMode === 'orchestrator' && (
                <OrchestratorView
                  activeJurisdiction={activeJurisdiction}
                  onBack={() => setActiveMode('chat')}
                />
              )}
            </div>
          </main>
        )}
      </div>

      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onLoginSuccess={(user) => setCurrentUser(user)}
      />
    </div>
  );
}
