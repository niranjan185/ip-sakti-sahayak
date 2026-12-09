import React from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

/**
 * Standardized API Error state component with retry action.
 */
export default function ApiErrorState({
  title = 'Service Communication Error',
  message,
  onRetry = null,
}) {
  return (
    <div className="api-error-card" role="alert">
      <div className="error-card-header">
        <AlertTriangle size={18} strokeWidth={2} className="error-card-icon" aria-hidden="true" />
        <h4 className="error-card-title">{title}</h4>
      </div>
      <p className="error-card-message">
        {message || 'An unexpected error occurred while communicating with the backend.'}
      </p>
      {onRetry && (
        <div className="error-card-actions">
          <button type="button" className="btn-retry" onClick={onRetry}>
            <RotateCcw size={14} strokeWidth={2} aria-hidden="true" />
            <span>Retry Request</span>
          </button>
        </div>
      )}
    </div>
  );
}
