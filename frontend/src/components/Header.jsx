import React from 'react';

export default function Header() {
  return (
    <header className="app-header">
      <div className="header-brand">
        <div className="brand-icon">⚖️</div>
        <div>
          <h1 className="header-title">IP-SAKTI Sahayak</h1>
          <p className="header-subtitle">Ayurveda IPR and Regulatory Research Assistant</p>
        </div>
      </div>
      <div className="header-badges">
        <span className="badge badge-jurisdiction" title="Curated domestic statutory corpus">
          Jurisdiction: INDIA
        </span>
        <span className="badge badge-phase" title="Citation-grounded research assistant">
          Phase 1 MVP
        </span>
      </div>
    </header>
  );
}
