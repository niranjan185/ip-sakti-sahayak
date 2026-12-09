import React from 'react';
import { SUPPORTED_LANGUAGES } from './constants.js';

export default function SpeechLanguageSelector({
  selectedLanguage = 'en',
  onSelectLanguage,
  disabled = false,
  languageSupportMap = null,
}) {
  return (
    <div className="speech-language-selector" role="group" aria-label="Spoken language selection">
      <label htmlFor="speech-language-dropdown" className="speech-field-label">
        <span className="label-icon">🌐</span> Spoken Language:
      </label>
      <div className="speech-select-wrapper">
        <select
          id="speech-language-dropdown"
          className="speech-dropdown"
          value={selectedLanguage}
          onChange={(e) => onSelectLanguage(e.target.value)}
          disabled={disabled}
          aria-label="Select spoken language for transcription"
        >
          {SUPPORTED_LANGUAGES.map((lang) => {
            const isSupported = languageSupportMap
              ? languageSupportMap[lang.code]?.stt_supported !== false
              : true;
            return (
              <option key={lang.code} value={lang.code} disabled={!isSupported}>
                {lang.label} ({lang.native}) {!isSupported ? '— [Unavailable in provider]' : ''}
              </option>
            );
          })}
        </select>
      </div>
    </div>
  );
}
