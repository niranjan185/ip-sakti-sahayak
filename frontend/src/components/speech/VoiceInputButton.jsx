import React from 'react';
import { Mic } from 'lucide-react';

export default function VoiceInputButton({
  onClick,
  disabled = false,
  isLoading = false,
  className = '',
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || isLoading}
      className={`btn-voice-input ${className}`}
      aria-label="Start voice input"
      title="Voice Input: Speak your legal inquiry (Bhashini or Browser recognition)"
    >
      {isLoading ? (
        <span className="spinner-voice-btn" aria-hidden="true" />
      ) : (
        <Mic size={15} strokeWidth={2} className="voice-icon" aria-hidden="true" />
      )}
      <span className="voice-btn-text">Voice</span>
    </button>
  );
}
