import React from 'react';
import { Landmark, Globe, Scale } from 'lucide-react';

export const JURISDICTION_OPTIONS = [
  {
    id: 'INDIA',
    label: 'India',
    tag: 'Domestic Law',
    icon: Landmark,
    desc: 'Indian domestic acts, rules, and gazettes (Patents Act, Biological Diversity Act, Drugs & Cosmetics, FSSAI).',
  },
  {
    id: 'INTERNATIONAL',
    label: 'International',
    tag: 'Treaties',
    icon: Globe,
    desc: 'Multilateral treaties and international guidance (TRIPS, CBD, Nagoya Protocol, WIPO GRATK, FDA/EMA).',
  },
  {
    id: 'COMPARATIVE',
    label: 'Comparative',
    tag: 'Dual',
    icon: Scale,
    desc: 'Coordinated dual-retrieval comparing Indian domestic law against international instruments with territorial boundary guards.',
  },
];

export default function JurisdictionSelector({
  activeJurisdiction = 'INDIA',
  onSelectJurisdiction,
  disabled = false,
  compact = true,
}) {
  const handleKeyDown = (e, index) => {
    if (disabled) return;
    let nextIndex = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      nextIndex = (index + 1) % JURISDICTION_OPTIONS.length;
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      nextIndex = (index - 1 + JURISDICTION_OPTIONS.length) % JURISDICTION_OPTIONS.length;
    }
    if (nextIndex !== null) {
      e.preventDefault();
      onSelectJurisdiction(JURISDICTION_OPTIONS[nextIndex].id);
      const nextBtn = document.getElementById(`jur-tab-${JURISDICTION_OPTIONS[nextIndex].id}`);
      if (nextBtn) nextBtn.focus();
    }
  };

  const activeOption =
    JURISDICTION_OPTIONS.find((o) => o.id === activeJurisdiction) || JURISDICTION_OPTIONS[0];

  if (compact) {
    return (
      <div className="toolbar-jurisdiction-wrap">
        {/* Segmented Control (Desktop / Tablet) */}
        <div
          className="jur-segmented"
          role="radiogroup"
          aria-label="Legal Jurisdiction Context"
        >
          {JURISDICTION_OPTIONS.map((opt, index) => {
            const IconComp = opt.icon;
            const isSelected = activeJurisdiction === opt.id;
            return (
              <button
                key={opt.id}
                id={`jur-tab-${opt.id}`}
                type="button"
                role="radio"
                aria-checked={isSelected}
                tabIndex={isSelected ? 0 : -1}
                disabled={disabled}
                onClick={() => onSelectJurisdiction(opt.id)}
                onKeyDown={(e) => handleKeyDown(e, index)}
                className={`jur-seg-btn ${isSelected ? 'is-active' : ''}`}
                title={opt.desc}
              >
                <IconComp size={14} strokeWidth={2} aria-hidden="true" />
                <span>{opt.label}</span>
              </button>
            );
          })}
        </div>

        {/* Compact Dropdown Fallback (Narrow Mobile <= 640px) */}
        <div className="jur-mobile-select-wrap" title={activeOption.desc}>
          <Scale size={14} strokeWidth={2} className="jur-mobile-icon" aria-hidden="true" />
          <label htmlFor="mobile-jurisdiction-select" className="visually-hidden">
            Jurisdiction
          </label>
          <select
            id="mobile-jurisdiction-select"
            className="toolbar-select jur-mobile-select"
            value={activeJurisdiction}
            onChange={(e) => onSelectJurisdiction && onSelectJurisdiction(e.target.value)}
            disabled={disabled}
            aria-label="Select legal jurisdiction boundary"
          >
            {JURISDICTION_OPTIONS.map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label} ({opt.tag})
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  }

  return (
    <div className="jurisdiction-selector-container">
      <div className="jurisdiction-tabs" role="radiogroup" aria-label="Legal Jurisdiction Context">
        {JURISDICTION_OPTIONS.map((opt, index) => {
          const IconComp = opt.icon;
          const isSelected = activeJurisdiction === opt.id;
          return (
            <button
              key={opt.id}
              id={`jur-tab-panel-${opt.id}`}
              type="button"
              role="radio"
              aria-checked={isSelected}
              tabIndex={isSelected ? 0 : -1}
              disabled={disabled}
              onClick={() => onSelectJurisdiction(opt.id)}
              onKeyDown={(e) => handleKeyDown(e, index)}
              className={`jur-seg-btn ${isSelected ? 'is-active' : ''}`}
              title={opt.desc}
            >
              <IconComp size={15} strokeWidth={2} aria-hidden="true" />
              <span>{opt.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
