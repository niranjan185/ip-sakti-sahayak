import React from 'react';
import { Scale, Search, ShieldAlert } from 'lucide-react';

/**
 * Reusable banner for Safe Abstention, Verdict Refusal, and Regulatory Boundary Notices.
 */
export default function AbstentionNotice({
  title = 'Regulatory / Safety Notice',
  reason,
  status = 'SAFE_ABSTENTION',
  suggestedAction = null,
}) {
  if (!reason) return null;

  const isVerdictRefusal = status === 'REFUSED_VERDICT_REQUEST';
  const isInsufficient = status === 'INSUFFICIENT_EVIDENCE';

  const IconComp = isVerdictRefusal ? Scale : isInsufficient ? Search : ShieldAlert;
  const headerClass = isVerdictRefusal
    ? 'abstention-header-refusal'
    : isInsufficient
    ? 'abstention-header-insufficient'
    : 'abstention-header-boundary';

  return (
    <div className={`abstention-notice-card ${headerClass}`} role="status">
      <div className="abstention-title-row">
        <IconComp size={18} strokeWidth={2} className="abstention-icon" aria-hidden="true" />
        <h4 className="abstention-heading">{title}</h4>
        <span className="abstention-status-badge">{status}</span>
      </div>

      <div className="abstention-body">
        <p className="abstention-reason-text">{reason}</p>
        {suggestedAction && (
          <div className="abstention-suggested-action">
            <strong>Recommended Next Step:</strong> {suggestedAction}
          </div>
        )}
      </div>
    </div>
  );
}
