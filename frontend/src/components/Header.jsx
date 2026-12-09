import React from 'react';
import { Menu, ChevronRight, Leaf, X, KeyRound, UserCheck, LogOut } from 'lucide-react';
import JurisdictionSelector from './JurisdictionSelector';
import LanguageSelector from './LanguageSelector';
import { NAV_MODULES } from './Sidebar';

export default function Header({
  activeMode = 'chat',
  activeCategory = null,
  onClearCategory,
  activeJurisdiction = 'INDIA',
  onSelectJurisdiction,
  isJurisdictionDisabled = false,
  currentUser = null,
  onOpenLogin,
  onLogout,
  selectedResponseLanguage = 'en',
  onSelectResponseLanguage,
  onOpenMobileNav,
}) {
  const activeModule = NAV_MODULES.find((m) => m.id === activeMode) || NAV_MODULES[0];

  return (
    <header className="saas-toolbar" role="banner">
      <div className="toolbar-left">
        <button
          type="button"
          className="toolbar-mobile-menu-btn"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
        >
          <Menu size={18} strokeWidth={2} />
        </button>

        <div className="toolbar-breadcrumb" aria-label="Current module">
          <span className="toolbar-app-crumb">IP-SAKTI</span>
          <ChevronRight size={14} className="toolbar-crumb-sep" aria-hidden="true" />
          <h1 className="toolbar-module-title">{activeModule.label}</h1>
        </div>

        {activeCategory && (
          <span className="toolbar-category-chip" title="Active product category retrieval boost">
            <Leaf size={13} strokeWidth={2} aria-hidden="true" />
            <span className="toolbar-category-name">{activeCategory.displayName}</span>
            {onClearCategory && (
              <button
                type="button"
                className="toolbar-category-clear"
                onClick={onClearCategory}
                aria-label="Clear category context"
                title="Clear category context"
              >
                <X size={12} strokeWidth={2.2} />
              </button>
            )}
          </span>
        )}
      </div>

      <div className="toolbar-right">
        <JurisdictionSelector
          activeJurisdiction={activeJurisdiction}
          onSelectJurisdiction={onSelectJurisdiction}
          disabled={isJurisdictionDisabled}
          compact={true}
        />

        <LanguageSelector
          compact={true}
          idPrefix="header"
          selectedResponseLanguage={selectedResponseLanguage}
          onSelectResponseLanguage={onSelectResponseLanguage}
        />

        <div className="toolbar-auth">
          {currentUser ? (
            <div
              className="toolbar-user-pill"
              title={`Authenticated as ${currentUser.username} (${currentUser.role})`}
            >
              <UserCheck size={14} strokeWidth={2} className="toolbar-user-icon" aria-hidden="true" />
              <span className="toolbar-username">{currentUser.username}</span>
              <button
                type="button"
                className="toolbar-signout-btn"
                onClick={onLogout}
                title="Sign Out"
                aria-label="Sign Out"
              >
                <LogOut size={13} strokeWidth={2} aria-hidden="true" />
                <span className="toolbar-signout-label">Sign Out</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="toolbar-signin-btn"
              onClick={onOpenLogin}
              title="Sign in to IP-SAKTI Sahayak"
            >
              <KeyRound size={14} strokeWidth={2} aria-hidden="true" />
              <span>Sign In</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
