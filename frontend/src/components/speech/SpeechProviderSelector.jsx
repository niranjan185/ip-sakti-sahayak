import React from 'react';
import { isWebSpeechSupported } from './useWebSpeech';

export default function SpeechProviderSelector({
  selectedProvider = 'bhashini',
  onSelectProvider,
  disabled = false,
  capabilities = null,
}) {
  const webSpeechAvailable = isWebSpeechSupported();
  const bhashiniAvailable = capabilities?.speech_enabled !== false;
  const isMockProvider = capabilities?.is_mock === true || capabilities?.configured_provider === 'mock';

  return (
    <div className="speech-provider-selector" role="group" aria-label="Speech provider selection">
      <div className="speech-provider-header">
        <span className="speech-field-label">
          <span className="label-icon">⚙️</span> Speech Recognition Provider:
        </span>
      </div>

      <div className="speech-provider-options">
        {/* Bhashini Backend Provider Option */}
        <label
          className={`provider-card ${selectedProvider === 'bhashini' ? 'is-selected' : ''} ${!bhashiniAvailable ? 'is-disabled' : ''}`}
        >
          <input
            type="radio"
            name="speech-provider"
            value="bhashini"
            checked={selectedProvider === 'bhashini'}
            onChange={() => onSelectProvider('bhashini')}
            disabled={disabled || !bhashiniAvailable}
            className="provider-radio"
          />
          <div className="provider-info">
            <div className="provider-title-row">
              <span className="provider-name">Bhashini (National Language Translation Mission)</span>
              {isMockProvider ? (
                <span className="badge badge-mock" title="Running in deterministic mock mode for local testing">
                  🛠️ Mock Dev Provider
                </span>
              ) : (
                <span className="badge badge-cloud" title="Connecting to Bhashini ULCA/Dhruva API">
                  ☁️ Bhashini Cloud
                </span>
              )}
            </div>
            <p className="provider-desc">
              {isMockProvider
                ? 'Backend is operating in offline mock mode. Returns simulated Indic legal transcripts for development and testing.'
                : 'Direct cloud integration with Govt of India Bhashini ULCA pipeline for Indic speech-to-text.'}
            </p>
          </div>
        </label>

        {/* Browser Web Speech Fallback Option */}
        <label
          className={`provider-card ${selectedProvider === 'webspeech' ? 'is-selected' : ''} ${!webSpeechAvailable ? 'is-disabled' : ''}`}
        >
          <input
            type="radio"
            name="speech-provider"
            value="webspeech"
            checked={selectedProvider === 'webspeech'}
            onChange={() => onSelectProvider('webspeech')}
            disabled={disabled || !webSpeechAvailable}
            className="provider-radio"
          />
          <div className="provider-info">
            <div className="provider-title-row">
              <span className="provider-name">Browser Web Speech API</span>
              {webSpeechAvailable ? (
                <span className="badge badge-browser" title="Supported by your browser">
                  🌐 Browser Native
                </span>
              ) : (
                <span className="badge badge-unsupported" title="Not supported in this browser">
                  🚫 Unsupported
                </span>
              )}
            </div>
            <p className="provider-desc">
              {webSpeechAvailable
                ? 'Uses your browser SpeechRecognition engine. Audio processing behavior depends on your browser and OS vendor, and may involve remote recognition services.'
                : 'Web Speech API is not available in your current browser. Use Chrome, Edge, or Safari.'}
            </p>
          </div>
        </label>
      </div>

      {/* Privacy disclosure for Web Speech */}
      {selectedProvider === 'webspeech' && (
        <div className="provider-privacy-notice" role="note">
          <span className="notice-icon">🔒</span>
          <p className="notice-text">
            <strong>Privacy Disclosure:</strong> Browser speech recognition is provided by your browser and
            operating system vendor. Processing may involve remote speech services managed by your browser vendor
            (e.g. Google on Chrome, Apple on Safari). Audio is not processed by or transmitted to our backend
            application servers.
          </p>
        </div>
      )}
    </div>
  );
}
