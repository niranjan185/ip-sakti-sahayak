import React from 'react';
import { AlertTriangle, Lightbulb } from 'lucide-react';

/**
 * Reusable banner displaying multi-species botanical taxonomic ambiguity warnings.
 * Adheres to ADR-011 and Phase 4 requirements: never silently resolves ambiguous plant names.
 */
export default function BotanicalAmbiguityWarning({ warnings }) {
  if (!warnings || warnings.length === 0) return null;

  return (
    <div className="botanical-ambiguity-container" role="alert" aria-live="polite">
      {warnings.map((w, idx) => (
        <div key={idx} className="botanical-ambiguity-card">
          <div className="ambiguity-header">
            <AlertTriangle size={18} strokeWidth={2} className="ambiguity-icon" aria-hidden="true" />
            <div className="ambiguity-title-group">
              <h4 className="ambiguity-title">
                Taxonomic Ambiguity Detected: <em>{w.sanskrit_name || w.term}</em>
                {w.vernacular_name ? ` (${w.vernacular_name})` : ''}
              </h4>
              <span className="ambiguity-badge">Multi-Species Divergence</span>
            </div>
          </div>

          <p className="ambiguity-message">
            {w.message || (
              <>
                Classical taxon <strong>{w.sanskrit_name || w.term}</strong> has multi-species ambiguity in Ayurvedic
                literature and the raw drug trade. It maps to multiple distinct botanical taxa under PCIM&amp;H and BSI
                standards. For patent prior art and Biological Diversity Act (ABS) compliance, the exact botanical
                binomial must be specified.
              </>
            )}
          </p>

          {w.candidate_species && w.candidate_species.length > 0 && (
            <div className="ambiguity-candidates-table">
              <div className="candidates-label">Documented Candidate Botanical Taxa:</div>
              <ul className="candidates-list">
                {w.candidate_species.map((cand, cIdx) => (
                  <li key={cIdx} className="candidate-item">
                    <span className="candidate-binomial">
                      <strong>{cand.binomial}</strong> {cand.authority || ''}
                    </span>
                    {cand.family && <span className="candidate-family">[{cand.family}]</span>}
                    {cand.notes && <p className="candidate-notes">{cand.notes}</p>}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {w.clarification_prompt && (
            <div className="ambiguity-clarification-prompt">
              <Lightbulb size={16} strokeWidth={2} className="prompt-icon" aria-hidden="true" />
              <span className="prompt-text">{w.clarification_prompt}</span>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
