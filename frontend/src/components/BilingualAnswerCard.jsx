import React, { useState } from 'react';
import {
  Scale,
  Landmark,
  Globe,
  Leaf,
  Clock,
  ShieldCheck,
  ShieldAlert,
  Volume2,
  Info,
  AlertTriangle,
  BookOpen,
  ChevronDown,
  FileText,
} from 'lucide-react';
import CitationCard from './CitationCard';
import AudioPlayer from './speech/AudioPlayer';

const CATEGORY_DISPLAY_NAMES = {
  classical_generic_asu: 'Classical / Generic ASU Medicine',
  patent_proprietary_asu: 'Patent or Proprietary ASU Medicine',
  phytopharmaceutical: 'Phytopharmaceutical Drug',
  ayurveda_aahar: 'Ayurveda Aahar (Food)',
  asu_cosmetic: 'Ayurvedic Cosmetic (Saundarya Prasadak)',
};

const LANGUAGE_DISPLAY_NAMES = {
  en: 'English',
  hi: 'Hindi (हिन्दी)',
  te: 'Telugu (తెలుగు)',
  ta: 'Tamil (தமிழ்)',
  kn: 'Kannada (ಕನ್ನಡ)',
  ml: 'Malayalam (മലയാളം)',
};

const JURISDICTION_CONFIG = {
  INDIA: {
    label: 'India (Domestic)',
    badgeClass: 'badge-jur-india',
    icon: Landmark,
  },
  INTERNATIONAL: {
    label: 'International Treaties',
    badgeClass: 'badge-jur-intl',
    icon: Globe,
  },
  COMPARATIVE: {
    label: 'Comparative (Dual)',
    badgeClass: 'badge-jur-comp',
    icon: Scale,
  },
};

function renderFormattedText(text) {
  if (!text) return null;
  const parts = text.split(/(\*\*[^*]+\*\*|\[Ref:\s*[^\]]+\])/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (/^\[Ref:\s*[^\]]+\]$/.test(part)) {
      return (
        <code key={idx} className="inline-ref-chip">
          {part}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function parseComparativeSections(answerText) {
  if (!answerText) return null;

  const header1 = '1. Indian Domestic Statutory Position:';
  const header2 = '2. International Legal Frameworks & Treaties:';
  const header3 = '3. Comparative Observations & Jurisdictional Boundaries:';

  const idx1 = answerText.indexOf(header1);
  const idx2 = answerText.indexOf(header2);
  const idx3 = answerText.indexOf(header3);

  if (idx1 === -1 || idx2 === -1 || idx3 === -1 || !(idx1 < idx2 && idx2 < idx3)) {
    return null;
  }

  const intro = answerText.slice(0, idx1).trim();
  const sec1Text = answerText.slice(idx1 + header1.length, idx2).trim();
  const sec2Text = answerText.slice(idx2 + header2.length, idx3).trim();
  const sec3Raw = answerText.slice(idx3 + header3.length).trim();

  const noteIdx = sec3Raw.lastIndexOf('Note: Generated via');
  let sec3Text = sec3Raw;
  let noteText = '';
  if (noteIdx !== -1) {
    sec3Text = sec3Raw.slice(0, noteIdx).trim();
    noteText = sec3Raw.slice(noteIdx).trim();
  }

  return {
    intro,
    sec1: {
      title: '1. Indian Domestic Statutory Position',
      text: sec1Text,
      hasGap: sec1Text.includes('Evidentiary Gap:'),
    },
    sec2: {
      title: '2. International Legal Frameworks & Treaties',
      text: sec2Text,
      hasGap: sec2Text.includes('Evidentiary Gap:'),
    },
    sec3: {
      title: '3. Comparative Observations & Jurisdictional Boundaries',
      text: sec3Text,
    },
    note: noteText,
  };
}

function inferLegalDomain(data) {
  const text = (data?.answer || '').toLowerCase();
  const jur = data?.jurisdiction || '';
  if (jur === 'COMPARATIVE' || jur === 'INTERNATIONAL') {
    return 'international_comparative';
  }
  if (
    text.includes('biological diversity') ||
    text.includes('nba') ||
    text.includes('sbb') ||
    text.includes('benefit-sharing') ||
    text.includes('abs')
  ) {
    return 'abs_biodiversity';
  }
  if (
    text.includes('traditional knowledge') ||
    text.includes('tkdl') ||
    text.includes('3(p)') ||
    text.includes('3 (p)')
  ) {
    return 'traditional_knowledge';
  }
  if (
    text.includes('drugs and cosmetics') ||
    text.includes('fssai') ||
    text.includes('ayurveda aahar') ||
    text.includes('asu') ||
    text.includes('rule 158b')
  ) {
    return 'ayurveda_regulatory';
  }
  if (text.includes('patent') || text.includes('prior art') || text.includes('3(e)') || text.includes('3(d)')) {
    return 'patents_prior_art';
  }
  return 'general';
}

export default function BilingualAnswerCard({
  data,
  jurisdictionMode = 'INDIA',
  className = '',
}) {
  const [showAudioPlayer, setShowAudioPlayer] = useState(false);
  const [audioPlayerMode, setAudioPlayerMode] = useState('answer');
  const [isAccordionOpen, setIsAccordionOpen] = useState(false);

  if (!data) return null;

  const isAbstention = data.is_abstention ?? false;
  const evidenceIndicator = data.evidence_indicator || 'Medium';
  const citations = data.citations || [];
  const disclaimer = data.disclaimer;
  const appliedCategory = data.applied_category;
  const categoryLabel = appliedCategory
    ? CATEGORY_DISPLAY_NAMES[appliedCategory] || appliedCategory
    : null;
  const jurConfig = JURISDICTION_CONFIG[jurisdictionMode] || JURISDICTION_CONFIG.INDIA;
  const JurIcon = jurConfig.icon;
  const compBreakdown = data.comparative_breakdown;

  const mlCtx = data.multilingual_context || {};
  const respLangCode = mlCtx.response_language || mlCtx.detected_language || 'en';
  const langLabel = LANGUAGE_DISPLAY_NAMES[respLangCode] || respLangCode;
  const isIndicResponse = respLangCode && respLangCode !== 'en';
  const claimSummary = mlCtx.claim_verification_summary;
  const contradictions = mlCtx.contradictions || [];
  const botanicalAmbiguityPresent = mlCtx.botanical_ambiguity_present;
  const botanicalCandidateTaxa = mlCtx.botanical_candidate_taxa || [];
  const temporalStatus = mlCtx.temporal_status;

  const statutoryExcerpts = mlCtx.statutory_excerpts || [];
  const domain = inferLegalDomain(data);

  const comparativeSections =
    jurisdictionMode === 'COMPARATIVE' && !isAbstention
      ? parseComparativeSections(data.answer)
      : null;

  const indicatorClass =
    {
      High: 'indicator-high',
      Medium: 'indicator-medium',
      Low: 'indicator-low',
      Abstain: 'indicator-abstain',
    }[evidenceIndicator] || 'indicator-medium';

  return (
    <div className={`assistant-card bilingual-answer-card ${isAbstention ? 'is-abstention' : ''} ${className}`}>
      {/* Compact Metadata Header Row */}
      <div className="assistant-card-header">
        <div className="assistant-title-group">
          <span className="assistant-icon-box" aria-hidden="true">
            <Scale size={15} strokeWidth={2} />
          </span>
          <span className="assistant-label">IP-SAKTI Guidance</span>
          <span className={`badge-pill ${jurConfig.badgeClass}`}>
            <JurIcon size={12} strokeWidth={2} aria-hidden="true" />
            <span>{jurConfig.label}</span>
          </span>
          {categoryLabel && (
            <span className="badge-pill badge-category-pill" title="Category-conditioned retrieval applied">
              <Leaf size={12} strokeWidth={2} aria-hidden="true" />
              <span>{categoryLabel}</span>
            </span>
          )}
          {langLabel && (
            <span className="badge-pill badge-lang-pill" title={`Response rendered in ${langLabel}`}>
              <Globe size={12} strokeWidth={2} aria-hidden="true" />
              <span>{langLabel}</span>
            </span>
          )}
          {temporalStatus && (
            <span
              className={`badge-pill badge-temporal-${temporalStatus.toLowerCase()}`}
              title={`Temporal scope: ${temporalStatus}`}
            >
              <Clock size={12} strokeWidth={2} aria-hidden="true" />
              <span>{temporalStatus}</span>
            </span>
          )}
          {claimSummary && claimSummary.total_claims > 0 && (
            <span
              className="badge-pill badge-claims-pill"
              title={`${claimSummary.supported_claims} of ${claimSummary.total_claims} claims verified against statutory evidence`}
            >
              <ShieldCheck size={12} strokeWidth={2} aria-hidden="true" />
              <span>
                {claimSummary.supported_claims}/{claimSummary.total_claims} Claims Verified
              </span>
            </span>
          )}
        </div>

        <div className="assistant-meta-group">
          {data.answer && !isAbstention && (
            <div className="tts-controls-group">
              <button
                type="button"
                className={`btn-tts-listen ${showAudioPlayer && audioPlayerMode === 'answer' ? 'is-active' : ''}`}
                onClick={() => {
                  if (showAudioPlayer && audioPlayerMode === 'answer') {
                    setShowAudioPlayer(false);
                  } else {
                    setAudioPlayerMode('answer');
                    setShowAudioPlayer(true);
                  }
                }}
                aria-label="Listen to spoken statutory answer"
                title="Listen to this legal guidance via text-to-speech"
              >
                <Volume2 size={14} strokeWidth={2} aria-hidden="true" />
                <span>{showAudioPlayer && audioPlayerMode === 'answer' ? 'Hide Audio' : 'Listen'}</span>
              </button>
              <button
                type="button"
                className={`btn-tts-disclaimer ${showAudioPlayer && audioPlayerMode === 'disclaimer' ? 'is-active' : ''}`}
                onClick={() => {
                  if (showAudioPlayer && audioPlayerMode === 'disclaimer') {
                    setShowAudioPlayer(false);
                  } else {
                    setAudioPlayerMode('disclaimer');
                    setShowAudioPlayer(true);
                  }
                }}
                aria-label="Listen to spoken legal disclaimer"
                title="Listen to the statutory disclaimer in selected language"
              >
                <ShieldAlert size={14} strokeWidth={2} aria-hidden="true" />
                <span>{showAudioPlayer && audioPlayerMode === 'disclaimer' ? 'Hide Disclaimer' : 'Disclaimer'}</span>
              </button>
            </div>
          )}
          <span className={`evidence-indicator-badge ${indicatorClass}`}>
            Evidence: {evidenceIndicator}
          </span>
        </div>
      </div>

      {/* Multilingual Explanatory Synthesis Banner */}
      {isIndicResponse && (
        <div className="multilingual-notice-banner" role="note">
          <Info size={16} strokeWidth={2} className="multilingual-notice-icon" aria-hidden="true" />
          <div className="multilingual-notice-text">
            <strong>Explanatory Guidance ({langLabel}):</strong> Original statutory source text — reproduced from the retrieved legal instrument. The accompanying Indic-language explanation is an unofficial explanatory rendering. (Machine-assisted draft — unofficial translation).
          </div>
        </div>
      )}

      {/* Botanical Ambiguity Alert (ADR-011) */}
      {botanicalAmbiguityPresent && botanicalCandidateTaxa.length > 0 && (
        <div className="botanical-ambiguity-banner" role="alert">
          <Leaf size={16} strokeWidth={2} className="botanical-banner-icon" aria-hidden="true" />
          <div className="botanical-banner-text">
            <strong>ADR-011 Botanical Ambiguity Notice:</strong> The inquiry references an ambiguous Ayurvedic taxon encompassing multiple species: <em>{botanicalCandidateTaxa.join(', ')}</em>. Statutory compliance requires precise pharmacopoeial identification.
          </div>
        </div>
      )}

      {/* Contradiction Warning */}
      {contradictions.length > 0 && (
        <div className="contradiction-alert-banner" role="alert">
          <AlertTriangle size={16} strokeWidth={2} className="contradiction-alert-icon" aria-hidden="true" />
          <div className="contradiction-alert-text">
            <strong>Legal Assertion Conflict Detected ({contradictions.length}):</strong> {contradictions[0].explanation}
          </div>
        </div>
      )}

      {/* Comparative Dual-Retrieval Summary Pill */}
      {compBreakdown && (
        <div className="comparative-breakdown-bar">
          <div className="breakdown-metrics">
            <span className="breakdown-metric-chip india-metric">
              <Landmark size={13} strokeWidth={2} aria-hidden="true" />
              <span>Domestic Evidence Chunks: <strong>{compBreakdown.india_chunks_retrieved}</strong></span>
            </span>
            <span className="breakdown-metric-chip intl-metric">
              <Globe size={13} strokeWidth={2} aria-hidden="true" />
              <span>International Evidence Chunks: <strong>{compBreakdown.international_chunks_retrieved}</strong></span>
            </span>
          </div>
          {(compBreakdown.india_gap_detected || compBreakdown.international_gap_detected) && (
            <div className="breakdown-gap-badge">
              <AlertTriangle size={13} strokeWidth={2} aria-hidden="true" />
              <span>Evidentiary Gap Disclosed in Scope</span>
            </div>
          )}
        </div>
      )}

      {/* Abstention Notice if applicable */}
      {isAbstention && (
        <div className="abstention-banner" role="alert">
          <ShieldAlert size={18} strokeWidth={2} className="abstention-banner-icon" aria-hidden="true" />
          <div className="abstention-banner-text">
            <strong>Safe Abstention Triggered:</strong> The assistant has withheld substantive legal assertion in accordance with jurisdictional boundary and statutory verification policies.
          </div>
        </div>
      )}

      {/* SECTION A: Explanatory Answer Narrative */}
      <div className="bilingual-section-explanation">
        <div className="bilingual-section-header">
          <span className="bilingual-section-title">
            <FileText size={14} strokeWidth={2} aria-hidden="true" />
            <span>{isIndicResponse ? `Section A: Explanatory Guidance (${langLabel})` : 'Legal Guidance'}</span>
          </span>
          <span className="bilingual-provenance-tag">
            {isIndicResponse ? 'Unofficial Research Explanation' : 'Canonical Synthesis'}
          </span>
        </div>

        {comparativeSections ? (
          <div className="comparative-partitioned-view">
            {comparativeSections.intro && (
              <div className="comparative-intro-banner">{comparativeSections.intro}</div>
            )}

            <div className={`comparative-card comp-card-india ${comparativeSections.sec1.hasGap ? 'has-gap' : ''}`}>
              <div className="comp-card-header">
                <Landmark size={15} strokeWidth={2} aria-hidden="true" />
                <h4 className="comp-card-title">{comparativeSections.sec1.title}</h4>
                <span className="comp-card-tag tag-india">Domestic Statutory Law</span>
              </div>
              <div className="comp-card-body">
                {comparativeSections.sec1.text.split('\n').map((line, lIdx) => {
                  if (!line.trim()) return <div key={lIdx} className="paragraph-spacer" />;
                  const isGap = line.startsWith('Evidentiary Gap:');
                  return (
                    <p key={lIdx} className={`comp-text-p ${isGap ? 'evidentiary-gap-p' : ''}`}>
                      {line}
                    </p>
                  );
                })}
              </div>
            </div>

            <div className={`comparative-card comp-card-intl ${comparativeSections.sec2.hasGap ? 'has-gap' : ''}`}>
              <div className="comp-card-header">
                <Globe size={15} strokeWidth={2} aria-hidden="true" />
                <h4 className="comp-card-title">{comparativeSections.sec2.title}</h4>
                <span className="comp-card-tag tag-intl">International Treaties</span>
              </div>
              <div className="comp-card-body">
                {comparativeSections.sec2.text.split('\n').map((line, lIdx) => {
                  if (!line.trim()) return <div key={lIdx} className="paragraph-spacer" />;
                  const isGap = line.startsWith('Evidentiary Gap:');
                  return (
                    <p key={lIdx} className={`comp-text-p ${isGap ? 'evidentiary-gap-p' : ''}`}>
                      {line}
                    </p>
                  );
                })}
              </div>
            </div>

            <div className="comparative-card comp-card-synthesis">
              <div className="comp-card-header">
                <Scale size={15} strokeWidth={2} aria-hidden="true" />
                <h4 className="comp-card-title">{comparativeSections.sec3.title}</h4>
                <span className="comp-card-tag tag-synthesis">Territorial Boundary Synthesis</span>
              </div>
              <div className="comp-card-body">
                {comparativeSections.sec3.text.split('\n').map((line, lIdx) => {
                  if (!line.trim()) return <div key={lIdx} className="paragraph-spacer" />;
                  return (
                    <p key={lIdx} className="comp-text-p synthesis-bullet">
                      {line}
                    </p>
                  );
                })}
              </div>
            </div>

            {comparativeSections.note && (
              <p className="comparative-synthesis-note">{comparativeSections.note}</p>
            )}
          </div>
        ) : (
          <div className="assistant-answer-body">
            {data.answer ? (
              data.answer.split('\n').map((paragraph, pIdx) => {
                if (!paragraph.trim()) return <div key={pIdx} className="paragraph-spacer" />;
                return (
                  <p key={pIdx} className="answer-paragraph">
                    {renderFormattedText(paragraph)}
                  </p>
                );
              })
            ) : (
              <p className="answer-paragraph empty-answer-note">No answer text returned.</p>
            )}
          </div>
        )}
      </div>

      {/* SECTION B: Authoritative Statutory Source (Expandable Accordion) */}
      {!isAbstention && (
        <details
          className="statutory-accordion"
          open={isAccordionOpen}
          onToggle={(e) => setIsAccordionOpen(e.currentTarget.open)}
        >
          <summary
            className="statutory-accordion-summary"
            aria-label="Toggle authoritative statutory source evidence"
          >
            <div className="accordion-title-group">
              <BookOpen size={15} strokeWidth={2} aria-hidden="true" />
              <span>Original Statutory Source Text (Retrieved Instrument)</span>
              <span className="accordion-badge">
                {statutoryExcerpts.length > 0
                  ? `${statutoryExcerpts.length} primary excerpt${statutoryExcerpts.length === 1 ? '' : 's'}`
                  : citations.length > 0
                  ? `${citations.length} primary citation${citations.length === 1 ? '' : 's'}`
                  : 'Source Excerpts'}
              </span>
            </div>
            <ChevronDown size={16} className="accordion-toggle-indicator" aria-hidden="true" />
          </summary>

          <div className="statutory-accordion-body">
            <div className="statutory-warning-note">
              <strong>Statutory Source Notice:</strong> Original statutory source text — reproduced from the retrieved legal instrument. The accompanying Indic-language explanation is an unofficial explanatory rendering. Unofficial translations do not supersede or modify the original legal text.
            </div>

            {statutoryExcerpts.length > 0 ? (
              statutoryExcerpts.map((ex, exIdx) => (
                <div key={ex.chunk_id || exIdx} className="statutory-excerpt-card">
                  <div className="excerpt-header">
                    <span className="excerpt-title-pinpoint">
                      {ex.title} — <strong>{ex.section_ref}</strong>
                    </span>
                    <span className="excerpt-meta-pill">Chunk: {ex.chunk_id || 'corpus-doc'}</span>
                  </div>

                  {ex.excerpt_text ? (
                    <blockquote className="statutory-verbatim-quote">"{ex.excerpt_text}"</blockquote>
                  ) : null}

                  <div className="excerpt-provenance-row">
                    <span className="excerpt-authority-tag">
                      Authority: {ex.authority || 'Government of India'} ({ex.jurisdiction || 'INDIA'})
                    </span>
                    <code className="citation-ref-tag font-mono">{ex.formatted_ref}</code>
                  </div>
                </div>
              ))
            ) : citations.length > 0 ? (
              citations.map((cit, cIdx) => (
                <div key={cIdx} className="statutory-excerpt-card">
                  <div className="excerpt-header">
                    <span className="excerpt-title-pinpoint">
                      {cit.title} — <strong>{cit.section_ref}</strong>
                    </span>
                    <span className="excerpt-meta-pill">Doc ID: {cit.document_id}</span>
                  </div>
                  <blockquote className="statutory-verbatim-quote">
                    Primary enactment verified under <strong>{cit.title}</strong> ({cit.section_ref}). Consult official gazette publication for verbatim statutory wording.
                  </blockquote>
                  <div className="excerpt-provenance-row">
                    <span className="excerpt-authority-tag">
                      Authority: {cit.authority} ({cit.jurisdiction})
                    </span>
                    <code className="citation-ref-tag font-mono">{cit.formatted_ref}</code>
                  </div>
                </div>
              ))
            ) : (
              <div className="statutory-unavailable-card">
                No authoritative statutory excerpt is attached to this record. Unofficial translations are not a substitute for official statutory gazettes.
              </div>
            )}
          </div>
        </details>
      )}

      {/* Optional Spoken Audio Player */}
      {showAudioPlayer && data.answer && (
        <AudioPlayer
          text={data.answer}
          language={respLangCode || 'en'}
          domain={domain}
          initialMode={audioPlayerMode}
          onClose={() => setShowAudioPlayer(false)}
        />
      )}

      {/* Verified Citations Drawer */}
      {citations.length > 0 && (
        <div className="citations-section">
          <div className="citations-section-header">
            <span className="citations-section-title">
              <BookOpen size={15} strokeWidth={2} aria-hidden="true" />
              <span>Verified Statutory &amp; Regulatory Citations ({citations.length})</span>
            </span>
            <span className="citations-subtitle">
              Inspect document provenance, amendment versions, and issuing authority
            </span>
          </div>
          <div className="citations-grid">
            {citations.map((cit, cIdx) => (
              <CitationCard key={cIdx} citation={cit} index={cIdx} />
            ))}
          </div>
        </div>
      )}

      {/* Mandatory Statutory Disclaimer Footer */}
      {disclaimer && (
        <div className="disclaimer-footer">
          <AlertTriangle size={15} strokeWidth={2} className="disclaimer-icon" aria-hidden="true" />
          <p className="disclaimer-text">{disclaimer}</p>
        </div>
      )}
    </div>
  );
}
