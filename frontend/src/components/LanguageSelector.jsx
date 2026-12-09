import React from 'react';
import { Globe, Languages, Search } from 'lucide-react';
import { SUPPORTED_LANGUAGES } from './speech/constants.js';

export { SUPPORTED_LANGUAGES };

/**
 * Unified Multilingual Language Selector (Task 7.5.1)
 *
 * Provides discoverable, accessible language selection across the six supported Indic & English languages.
 * Supports independent response-language and query-language selection without conflating jurisdiction.
 */
export default function LanguageSelector({
  selectedResponseLanguage = 'en',
  onSelectResponseLanguage,
  selectedQueryLanguage = null,
  onSelectQueryLanguage = null,
  compact = false,
  disabled = false,
  className = '',
  idPrefix = 'header',
}) {
  const currentLang =
    SUPPORTED_LANGUAGES.find((l) => l.code === selectedResponseLanguage) || SUPPORTED_LANGUAGES[0];

  const handleResponseChange = (e) => {
    const newLang = e.target.value;
    if (onSelectResponseLanguage) {
      onSelectResponseLanguage(newLang);
    }
  };

  const handleQueryChange = (e) => {
    const newLang = e.target.value === 'auto' ? null : e.target.value;
    if (onSelectQueryLanguage) {
      onSelectQueryLanguage(newLang);
    }
  };

  const selectId = `${idPrefix}-response-lang-select`;

  if (compact) {
    return (
      <div className={`language-selector-compact ${className}`} role="group" aria-label="Language selection">
        <label htmlFor={selectId} className="visually-hidden">
          Response Language
        </label>
        <div
          className="compact-select-wrapper"
          title={`Response Language: ${currentLang.label} (${currentLang.native})`}
        >
          <Globe size={14} strokeWidth={2} className="compact-lang-icon" aria-hidden="true" />
          <select
            id={selectId}
            className="compact-lang-dropdown"
            value={selectedResponseLanguage}
            onChange={handleResponseChange}
            disabled={disabled}
            aria-label="Select response language for legal synthesis"
          >
            {SUPPORTED_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.native} ({lang.label})
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  }

  return (
    <div className={`language-selector-panel ${className}`} role="region" aria-label="Language Configuration">
      <div className="language-selector-row">
        <div className="language-field-group">
          <label htmlFor="main-response-lang-select" className="language-field-label">
            <Languages size={14} strokeWidth={2} className="lang-icon" aria-hidden="true" />
            <span>Response Language</span>
          </label>
          <div className="language-select-wrapper">
            <select
              id="main-response-lang-select"
              className="language-dropdown"
              value={selectedResponseLanguage}
              onChange={handleResponseChange}
              disabled={disabled}
              aria-label="Select preferred language for explanation and answer narrative"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.native} ({lang.label})
                </option>
              ))}
            </select>
          </div>
        </div>

        {onSelectQueryLanguage && (
          <div className="language-field-group">
            <label htmlFor="main-query-lang-select" className="language-field-label">
              <Search size={14} strokeWidth={2} className="lang-icon" aria-hidden="true" />
              <span>Query Language</span>
            </label>
            <div className="language-select-wrapper">
              <select
                id="main-query-lang-select"
                className="language-dropdown"
                value={selectedQueryLanguage || 'auto'}
                onChange={handleQueryChange}
                disabled={disabled}
                aria-label="Select input query language or auto-detection"
              >
                <option value="auto">Auto-Detect Query Script</option>
                {SUPPORTED_LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.native} ({lang.label})
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
