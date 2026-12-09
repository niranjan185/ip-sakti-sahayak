import React from 'react';

/**
 * Standardized loading indicator with status text and progress details.
 */
export default function LoadingState({
  title = 'Processing Request...',
  subtitle = 'Querying vector stores and evaluating regulatory boundaries...',
}) {
  return (
    <div className="loading-state-wrapper" role="status" aria-live="polite">
      <div className="spinner-large" />
      <div className="loading-text-group">
        <h4 className="loading-title">{title}</h4>
        {subtitle && <p className="loading-subtitle">{subtitle}</p>}
      </div>
    </div>
  );
}

