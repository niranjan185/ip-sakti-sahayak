import React, { useState, useRef, useEffect } from 'react';
import { RotateCcw, SendHorizontal } from 'lucide-react';
import VoiceInputButton from './speech/VoiceInputButton';
import VoiceRecordingModal from './speech/VoiceRecordingModal';
import LanguageSelector from './LanguageSelector';

export default function ChatInput({
  onSubmit,
  isLoading,
  onReset,
  hasMessages,
  activeCategory = null,
  activeJurisdiction = 'INDIA',
  responseLanguage = 'en',
  onSelectResponseLanguage = null,
  queryLanguage = null,
  _onSelectQueryLanguage = null,
}) {
  const [text, setText] = useState('');
  const [isVoiceModalOpen, setIsVoiceModalOpen] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    if (!isLoading && inputRef.current) {
      inputRef.current.focus({ preventScroll: true });
    }
  }, [isLoading]);

  // Auto-size textarea up to 160px cleanly without jumping
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = 'auto';
    const nextHeight = Math.min(Math.max(el.scrollHeight, 52), 160);
    el.style.height = `${nextHeight}px`;
  }, [text]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!text.trim() || isLoading) return;
    onSubmit(text);
    setText('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleAcceptTranscript = (transcriptText, mode) => {
    // CRITICAL LEGAL SAFETY INVARIANT:
    // This populates the textarea draft for human review and editing.
    // Under NO circumstances does it automatically trigger handleSubmit or onSubmit!
    if (mode === 'append' && text && text.trim()) {
      setText((prev) => `${prev.trim()} ${transcriptText}`);
    } else {
      setText(transcriptText);
    }
    setTimeout(() => {
      if (inputRef.current) {
        inputRef.current.focus();
      }
    }, 50);
  };

  let placeholderText =
    'Ask about Indian Patents Act, Section 3(p), Biological Diversity Act, or Drugs & Cosmetics Rules...';
  if (activeJurisdiction === 'INTERNATIONAL') {
    placeholderText =
      'Ask about international treaties (TRIPS Art. 27, CBD Art. 15 PIC, Nagoya Protocol, WIPO GRATK)...';
  } else if (activeJurisdiction === 'COMPARATIVE') {
    placeholderText =
      'Compare Indian domestic law with international treaties (e.g. Section 3(p) vs TRIPS Art. 27, NBA Sec. 6 vs CBD Art. 15)...';
  } else if (activeCategory) {
    placeholderText = `Ask about ${activeCategory.displayName} (patent exclusions under 3(p), Rule 158B licensing, standards)...`;
  }

  return (
    <div className="chat-composer-wrapper">
      <form onSubmit={handleSubmit} className="chat-composer-card">
        <textarea
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholderText}
          disabled={isLoading}
          rows={2}
          className="chat-textarea"
          aria-label="Legal research inquiry input"
        />

        <div className="chat-composer-bar">
          <div className="composer-left-tools">
            <VoiceInputButton
              onClick={() => setIsVoiceModalOpen(true)}
              disabled={isLoading}
            />

            {onSelectResponseLanguage && (
              <LanguageSelector
                compact={true}
                idPrefix="composer"
                selectedResponseLanguage={responseLanguage}
                onSelectResponseLanguage={onSelectResponseLanguage}
                disabled={isLoading}
                className="composer-lang-selector"
              />
            )}

            {hasMessages && (
              <button
                type="button"
                onClick={onReset}
                disabled={isLoading}
                className="btn-composer-secondary"
                title="Start a new inquiry session"
              >
                <RotateCcw size={14} strokeWidth={2} aria-hidden="true" />
                <span>New Inquiry</span>
              </button>
            )}
          </div>

          <div className="composer-right-actions">
            <span className="composer-kbd-hint">Enter to send · Shift+Enter newline</span>
            <button
              type="submit"
              disabled={isLoading || text.trim().length < 3}
              className="btn-composer-submit"
            >
              {isLoading ? (
                <span className="btn-loading-state">
                  <span className="spinner" />
                  <span>Synthesizing...</span>
                </span>
              ) : (
                <>
                  <span>Submit Inquiry</span>
                  <SendHorizontal size={15} strokeWidth={2} aria-hidden="true" />
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      <VoiceRecordingModal
        isOpen={isVoiceModalOpen}
        onClose={() => setIsVoiceModalOpen(false)}
        onAcceptTranscript={handleAcceptTranscript}
        existingText={text}
        initialLanguage={queryLanguage || responseLanguage}
      />
    </div>
  );
}
