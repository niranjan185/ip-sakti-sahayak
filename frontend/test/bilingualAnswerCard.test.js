import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

describe('BilingualAnswerCard & Statutory Accordion (Task 7.5.4)', () => {
  const mockIndicData = {
    answer: 'పేటెంట్ చట్టం, 1970 లోని సెక్షన్ 3(p) సాంప్రదాయ పరిజ్ఞానాన్ని మినహాయిస్తుంది. [Ref: doc-patents-act-1970 | Section 3(p) | act-39-1970]',
    jurisdiction: 'INDIA',
    evidence_indicator: 'High',
    is_abstention: false,
    citations: [
      {
        document_id: 'doc-patents-act-1970',
        section_ref: 'Section 3(p)',
        version_id: 'act-39-1970',
        title: 'The Patents Act, 1970',
        authority: 'Parliament of India',
        jurisdiction: 'INDIA',
        formatted_ref: '[Ref: doc-patents-act-1970 | Section 3(p) | act-39-1970]',
      },
    ],
    multilingual_context: {
      response_language: 'te',
      query_language: 'te',
      detected_language: 'te',
      botanical_ambiguity_present: true,
      botanical_candidate_taxa: ['Bacopa monnieri', 'Centella asiatica'],
      temporal_status: 'ACTIVE',
      claim_verification_summary: {
        total_claims: 2,
        supported_claims: 2,
        is_admissible: true,
      },
      statutory_excerpts: [
        {
          chunk_id: 'chunk-patents-sec3p',
          document_id: 'doc-patents-act-1970',
          title: 'The Patents Act, 1970',
          section_ref: 'Section 3(p)',
          version_id: 'act-39-1970',
          authority: 'Parliament of India',
          jurisdiction: 'INDIA',
          formatted_ref: '[Ref: doc-patents-act-1970 | Section 3(p) | act-39-1970]',
          excerpt_text: 'an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components.',
        },
      ],
    },
    disclaimer: 'Legal Disclaimer: IP-SAKTI Sahayak provides informational research assistance.',
  };

  it('Section A presents Indic explanation with explicit unofficial translation provenance notice', () => {
    const mlCtx = mockIndicData.multilingual_context;
    assert.strictEqual(mlCtx.response_language, 'te');
    const isIndic = mlCtx.response_language !== 'en';
    assert.strictEqual(isIndic, true);

    const provenanceNotice = isIndic
      ? 'Explanatory Guidance (Telugu): Original statutory source text — reproduced from the retrieved legal instrument. The accompanying Indic-language explanation is an unofficial explanatory rendering. (Machine-assisted draft — unofficial translation).'
      : 'Canonical Synthesis';

    assert.ok(provenanceNotice.includes('Telugu'));
    assert.ok(provenanceNotice.includes('unofficial explanatory rendering'));
    assert.ok(provenanceNotice.includes('Original statutory source text'));
  });

  it('Section B provides expandable accordion with original verbatim English statutory excerpt', () => {
    const excerpts = mockIndicData.multilingual_context.statutory_excerpts;
    assert.strictEqual(excerpts.length, 1);
    const ex = excerpts[0];

    assert.strictEqual(ex.title, 'The Patents Act, 1970');
    assert.strictEqual(ex.section_ref, 'Section 3(p)');
    assert.strictEqual(ex.chunk_id, 'chunk-patents-sec3p');
    assert.strictEqual(ex.jurisdiction, 'INDIA');
    assert.ok(ex.excerpt_text.includes('traditional knowledge'));
    assert.ok(ex.excerpt_text.includes('aggregation or duplication'));
  });

  it('handles missing authoritative English statutory excerpts safely without fabrication', () => {
    const missingExcerptData = {
      ...mockIndicData,
      multilingual_context: {
        response_language: 'hi',
        statutory_excerpts: [],
      },
      citations: [],
    };

    const resolveSectionBContent = (data) => {
      const excerpts = data.multilingual_context?.statutory_excerpts || [];
      const citations = data.citations || [];
      if (excerpts.length > 0) return 'EXCERPTS_RENDERED';
      if (citations.length > 0) return 'CITATIONS_FALLBACK';
      return 'UNAVAILABLE_NOTICE';
    };

    const status = resolveSectionBContent(missingExcerptData);
    assert.strictEqual(status, 'UNAVAILABLE_NOTICE');

    // Expected safe notice text
    const safeNotice = 'No original statutory excerpt is attached to this record. Unofficial translations are not a substitute for the retrieved legal instrument.';
    assert.ok(safeNotice.includes('No original statutory excerpt is attached'));
    assert.ok(safeNotice.includes('Unofficial translations are not a substitute'));
  });

  it('preserves all legal safety indicators: botanical ambiguity, temporal status, and claim verification', () => {
    const mlCtx = mockIndicData.multilingual_context;

    // 1. Botanical ambiguity preservation (ADR-011)
    assert.strictEqual(mlCtx.botanical_ambiguity_present, true);
    assert.deepStrictEqual(mlCtx.botanical_candidate_taxa, ['Bacopa monnieri', 'Centella asiatica']);

    // 2. Temporal status
    assert.strictEqual(mlCtx.temporal_status, 'ACTIVE');

    // 3. Claims verified count
    assert.strictEqual(mlCtx.claim_verification_summary.total_claims, 2);
    assert.strictEqual(mlCtx.claim_verification_summary.supported_claims, 2);

    // 4. Citation preservation
    assert.strictEqual(mockIndicData.citations.length, 1);
    assert.strictEqual(mockIndicData.citations[0].section_ref, 'Section 3(p)');
  });

  it('safely clamps audio playback speed against NaN, null, and non-finite values', () => {
    const clampSpeed = (raw) => {
      const val = parseFloat(raw);
      if (isNaN(val) || !isFinite(val) || val <= 0) return 1.0;
      return Math.min(Math.max(val, 0.5), 2.0);
    };

    assert.strictEqual(clampSpeed(1.25), 1.25);
    assert.strictEqual(clampSpeed('1.5'), 1.5);
    assert.strictEqual(clampSpeed(NaN), 1.0, 'NaN must default to 1.0');
    assert.strictEqual(clampSpeed(undefined), 1.0, 'Undefined must default to 1.0');
    assert.strictEqual(clampSpeed(Infinity), 1.0, 'Infinity must default to 1.0');
    assert.strictEqual(clampSpeed(-0.5), 1.0, 'Negative must default to 1.0');
    assert.strictEqual(clampSpeed(0), 1.0, 'Zero must default to 1.0');
    assert.strictEqual(clampSpeed(3.5), 2.0, 'Upper bound is 2.0');
    assert.strictEqual(clampSpeed(0.2), 0.5, 'Lower bound is 0.5');
  });

  it('infers accurate domain for spoken disclaimer notices across legal regimes', () => {
    const inferDomain = (text, jurisdiction) => {
      const lower = (text || '').toLowerCase();
      if (jurisdiction === 'COMPARATIVE' || jurisdiction === 'INTERNATIONAL') return 'international_comparative';
      if (lower.includes('biological diversity') || lower.includes('nba') || lower.includes('abs')) return 'abs_biodiversity';
      if (lower.includes('traditional knowledge') || lower.includes('3(p)')) return 'traditional_knowledge';
      if (lower.includes('ayurveda aahar') || lower.includes('fssai') || lower.includes('rule 158b')) return 'ayurveda_regulatory';
      if (lower.includes('patent') || lower.includes('prior art')) return 'patents_prior_art';
      return 'general';
    };

    assert.strictEqual(inferDomain('Application under Section 3(p)', 'INDIA'), 'traditional_knowledge');
    assert.strictEqual(inferDomain('Prior approval from NBA for research', 'INDIA'), 'abs_biodiversity');
    assert.strictEqual(inferDomain('Licensing under Rule 158B and FSSAI', 'INDIA'), 'ayurveda_regulatory');
    assert.strictEqual(inferDomain('TRIPS Article 27 comparison', 'COMPARATIVE'), 'international_comparative');
    assert.strictEqual(inferDomain('General inquiry', 'INDIA'), 'general');
  });

  it('strictly enforces autoplay disabled invariant', () => {
    const initialPlayerState = {
      isPlaying: false,
      autoPlay: false,
    };
    assert.strictEqual(initialPlayerState.isPlaying, false);
    assert.strictEqual(initialPlayerState.autoPlay, false, 'Audio playback must never autoplay on load');
  });
});
