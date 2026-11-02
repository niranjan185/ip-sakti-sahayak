import React, { useState, useRef, useEffect } from 'react';

export default function ChatInput({ onSubmit, isLoading, onReset, hasMessages }) {
  const [text, setText] = useState('');
  const inputRef = useRef(null);

  useEffect(() => {
    if (!isLoading && inputRef.current) {
      inputRef.current.focus();
    }
  }, [isLoading]);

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

  return (
    <div className="chat-input-container">
      <form onSubmit={handleSubmit} className="chat-input-form">
        <textarea
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question about Ayurvedic IPR, patents, traditional knowledge, ABS, or drug regulation..."
          disabled={isLoading}
          rows={2}
          className="chat-textarea"
        />

        <div className="chat-input-actions">
          {hasMessages && (
            <button
              type="button"
              onClick={onReset}
              disabled={isLoading}
              className="btn btn-secondary btn-reset"
              title="Start a new session"
            >
              🔄 New Inquiry
            </button>
          )}

          <button
            type="submit"
            disabled={isLoading || text.trim().length < 3}
            className="btn btn-primary btn-submit"
          >
            {isLoading ? (
              <span className="btn-loading-state">
                <span className="spinner" /> Synthesizing...
              </span>
            ) : (
              <span>Submit Inquiry ➔</span>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
