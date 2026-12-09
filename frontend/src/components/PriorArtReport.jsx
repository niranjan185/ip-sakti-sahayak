import React, { useState } from 'react';
import { matchPriorArt } from '../api';
import BotanicalAmbiguityWarning from './BotanicalAmbiguityWarning';
import AbstentionNotice from './AbstentionNotice';
import CitationCard from './CitationCard';
import LegalDisclaimer from './LegalDisclaimer';
import LoadingState from './LoadingState';
import ApiErrorState from './ApiErrorState';

const MODALITY_OPTIONS = [
  'Churna (Fine Powder)',
  'Ghrita (Medicated Clarified Butter)',
  'Taila (Medicated Oil)',
  'Asava / Arishta (Fermented Decoction)',
  'Vati / Gutika (Tablet / Pill)',
  'Avaleha (Semisolid Jam / Paste)',
  'Kwatha (Decoction)',
  'Capsule / Softgel',
  'Standardized Hydroalcoholic Extract',
  'Nano-emulsion / Novel Delivery',
  'Other / Unspecified',
];

const PRESET_FORMULATIONS = [
  {
    name: 'Trikatu Churna (Exact Match Candidate)',
    modality: 'Churna (Fine Powder)',
    claimed_indication: 'Agnimandya (Digestive impairment)',
    research_context: 'Evaluating traditional bioavailability enhancer combination under Section 3(p)',
    ingredients: [
      { name: 'Shunthi', plant_part: 'Shushka Kanda', quantity_or_proportion: '1 Part', ratio: 0.333 },
      { name: 'Maricha', plant_part: 'Phala', quantity_or_proportion: '1 Part', ratio: 0.333 },
      { name: 'Pippali', plant_part: 'Phala', quantity_or_proportion: '1 Part', ratio: 0.334 },
    ],
  },
  {
    name: 'Enhanced Trikatu Adjuvant Complex',
    modality: 'Capsule / Softgel',
    claimed_indication: 'Kasa and Shwasa',
    research_context: 'Candidate formulation containing classical Trikatu plus modern microcrystalline cellulose adjuvant',
    ingredients: [
      { name: 'Shunthi', botanical_name: 'Zingiber officinale', plant_part: 'Rhizome' },
      { name: 'Maricha', botanical_name: 'Piper nigrum', plant_part: 'Fruit' },
      { name: 'Pippali', botanical_name: 'Piper longum', plant_part: 'Fruit' },
      { name: 'Microcrystalline Cellulose Adjuvant', plant_part: null },
    ],
  },
  {
    name: 'Cognitive Memory Formulation (Ambiguity Test)',
    modality: 'Ghrita (Medicated Clarified Butter)',
    claimed_indication: 'Smriti Mandya (Memory impairment)',
    research_context: 'Testing botanical ambiguity detection for multi-species classical taxa',
    ingredients: [
      { name: 'Brahmi', botanical_name: null, plant_part: 'Whole plant' },
      { name: 'Shankhapushpi', botanical_name: null, plant_part: 'Whole plant' },
    ],
  },
];

export default function PriorArtReport({ onBack = null }) {
  // Input Form State
  const [formulationName, setFormulationName] = useState('Trikatu Churna (Exact Match Candidate)');
  const [modality, setModality] = useState('Churna (Fine Powder)');
  const [claimedIndication, setClaimedIndication] = useState('Agnimandya (Digestive impairment)');
  const [researchContext, setResearchContext] = useState(
    'Evaluating traditional bioavailability enhancer combination under Section 3(p)'
  );
  const [minOverlapThreshold, setMinOverlapThreshold] = useState(0.0);

  const [ingredients, setIngredients] = useState([
    { name: 'Shunthi', botanical_name: '', plant_part: 'Shushka Kanda', quantity_or_proportion: '1 Part' },
    { name: 'Maricha', botanical_name: '', plant_part: 'Phala', quantity_or_proportion: '1 Part' },
    { name: 'Pippali', botanical_name: '', plant_part: 'Phala', quantity_or_proportion: '1 Part' },
  ]);

  // Request & Response State
  const [isLoading, setIsLoading] = useState(false);
  const [matchResult, setMatchResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // Expanded candidate IDs in UI
  const [expandedCandidateId, setExpandedCandidateId] = useState(null);

  // Ingredient list operations
  const handleAddIngredient = () => {
    setIngredients([
      ...ingredients,
      { name: '', botanical_name: '', plant_part: '', quantity_or_proportion: '' },
    ]);
  };

  const handleRemoveIngredient = (index) => {
    setIngredients(ingredients.filter((_, i) => i !== index));
  };

  const handleIngredientChange = (index, field, value) => {
    const updated = [...ingredients];
    updated[index][field] = value;
    setIngredients(updated);
  };

  // Load Preset
  const handleLoadPreset = (preset) => {
    setFormulationName(preset.name);
    setModality(preset.modality);
    setClaimedIndication(preset.claimed_indication);
    setResearchContext(preset.research_context);
    setIngredients(
      preset.ingredients.map((ing) => ({
        name: ing.name,
        botanical_name: ing.botanical_name || '',
        plant_part: ing.plant_part || '',
        quantity_or_proportion: ing.quantity_or_proportion || '',
      }))
    );
    setErrorMessage(null);
  };

  // Submit Match Request
  const handleRunMatch = async (e) => {
    if (e) e.preventDefault();

    const validIngredients = ingredients.filter((ing) => ing.name && ing.name.trim().length > 0);
    if (validIngredients.length === 0 && !formulationName.trim() && !researchContext.trim()) {
      setErrorMessage('Provide at least one ingredient, formulation name, or research context.');
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);

    const payload = {
      proposed_formulation: {
        formulation_name: formulationName.trim() || null,
        modality: modality || null,
        claimed_indication: claimedIndication.trim() || null,
        research_context: researchContext.trim() || null,
        ingredients: validIngredients.map((ing) => ({
          name: ing.name.trim(),
          botanical_name: ing.botanical_name ? ing.botanical_name.trim() : null,
          plant_part: ing.plant_part ? ing.plant_part.trim() : null,
          quantity_or_proportion: ing.quantity_or_proportion ? ing.quantity_or_proportion.trim() : null,
        })),
      },
      max_candidates: 5,
      min_overlap_threshold: parseFloat(minOverlapThreshold) || 0.0,
    };

    try {
      const data = await matchPriorArt(payload);
      setMatchResult(data);
      if (data.candidates && data.candidates.length > 0) {
        setExpandedCandidateId(data.candidates[0].monograph_id);
      }
    } catch (err) {
      console.error('Prior-art matching failed:', err);
      setErrorMessage(err.message || 'Prior-art matching service encountered an error.');
    } finally {
      setIsLoading(false);
    }
  };

  // Tier Badge Color Map
  const getTierBadgeClass = (tier) => {
    switch (tier) {
      case 'EXACT_FORMULATION_MATCH':
        return 'tier-badge-exact';
      case 'INGREDIENT_OVERLAP':
        return 'tier-badge-overlap';
      case 'SIMILAR_FORMULATION_MODALITY':
        return 'tier-badge-modality';
      case 'SIMILAR_THERAPEUTIC_INDICATION':
        return 'tier-badge-indication';
      case 'CONTEXTUAL_PRIOR_ART_RELEVANCE':
      default:
        return 'tier-badge-contextual';
    }
  };

  return (
    <div className="prior-art-container">
      {/* Header */}
      <div className="prior-art-header">
        <div className="header-left">
          <span className="header-icon">📜</span>
          <div>
            <h2 className="header-title">Prior-Art Evidentiary Matcher & Novelty Research Assistant</h2>
            <p className="header-subtitle">
              Compare proposed formulations against verified classical monographs across 5 distinct similarity tiers
            </p>
          </div>
        </div>
        {onBack && (
          <button type="button" className="btn-cancel-wizard" onClick={onBack}>
            ✕ Exit
          </button>
        )}
      </div>

      {/* Preset Quick Fill Bar */}
      <div className="presets-bar">
        <span className="presets-label">Load Reference Example:</span>
        {PRESET_FORMULATIONS.map((preset, pIdx) => (
          <button
            key={pIdx}
            type="button"
            className="chip-preset"
            onClick={() => handleLoadPreset(preset)}
          >
            {preset.name}
          </button>
        ))}
      </div>

      {/* Input Formulation Form */}
      <div className="form-card">
        <h3 className="section-title">Step 1: Define Proposed Formulation</h3>
        <p className="section-desc">
          Enter formulation details and constituent ingredients. The engine resolves botanical nomenclature,
          evaluates directional ingredient overlap, and assigns similarity tiers.
        </p>

        <form onSubmit={handleRunMatch}>
          <div className="form-row">
            <div className="form-group flex-2">
              <label className="form-label" htmlFor="pa-formulation-name">
                Proposed Formulation Name / Title:
              </label>
              <input
                id="pa-formulation-name"
                type="text"
                className="form-input"
                placeholder="e.g. Trikatu Churna Variant, Bioavailability Booster"
                value={formulationName}
                onChange={(e) => setFormulationName(e.target.value)}
              />
            </div>

            <div className="form-group flex-1">
              <label className="form-label" htmlFor="pa-modality-select">
                Dosage Form / Modality:
              </label>
              <select
                id="pa-modality-select"
                className="form-select"
                value={modality}
                onChange={(e) => setModality(e.target.value)}
              >
                {MODALITY_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-row">
            <div className="form-group flex-1">
              <label className="form-label" htmlFor="pa-claimed-indication">
                Claimed Therapeutic Indication / Pathology:
              </label>
              <input
                id="pa-claimed-indication"
                type="text"
                className="form-input"
                placeholder="e.g. Agnimandya, Kasa, Shwasa, Prameha"
                value={claimedIndication}
                onChange={(e) => setClaimedIndication(e.target.value)}
              />
            </div>

            <div className="form-group flex-1">
              <label className="form-label" htmlFor="pa-min-overlap-threshold">
                Minimum Overlap Score Filter: {minOverlapThreshold}
              </label>
              <input
                id="pa-min-overlap-threshold"
                type="range"
                min="0.0"
                max="1.0"
                step="0.05"
                className="form-range"
                value={minOverlapThreshold}
                onChange={(e) => setMinOverlapThreshold(e.target.value)}
              />
              <span className="field-hint">Filters candidates below directional overlap ratio S(A, B)</span>
            </div>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="pa-research-context">
              Additional Research Context / Notes:
            </label>
            <textarea
              id="pa-research-context"
              rows={2}
              className="form-textarea"
              placeholder="e.g. Polyherbal mixture targeting digestive bioenhancement under Indian Patent Act Section 3(p)"
              value={researchContext}
              onChange={(e) => setResearchContext(e.target.value)}
            />
          </div>

          {/* Dynamic Ingredient Table */}
          <div className="ingredients-builder-section">
            <div className="ingredients-header-row">
              <h4 className="sub-heading">Constituent Ingredients ({ingredients.length})</h4>
              <button type="button" className="btn-add-ingredient" onClick={handleAddIngredient}>
                ➕ Add Ingredient
              </button>
            </div>

            <div className="table-wrapper">
              <table className="builder-table">
                <thead>
                  <tr>
                    <th>Ingredient Name *</th>
                    <th>Botanical Binomial (optional)</th>
                    <th>Plant Part</th>
                    <th>Quantity / Proportion</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {ingredients.map((ing, idx) => (
                    <tr key={idx}>
                      <td>
                        <input
                          type="text"
                          className="table-input"
                          placeholder="e.g. Shunthi, Haritaki"
                          value={ing.name}
                          onChange={(e) => handleIngredientChange(idx, 'name', e.target.value)}
                          required
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="table-input font-italic"
                          placeholder="e.g. Zingiber officinale"
                          value={ing.botanical_name}
                          onChange={(e) => handleIngredientChange(idx, 'botanical_name', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="table-input"
                          placeholder="e.g. Rhizome, Fruit"
                          value={ing.plant_part}
                          onChange={(e) => handleIngredientChange(idx, 'plant_part', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="table-input"
                          placeholder="e.g. 1 Part, 33%"
                          value={ing.quantity_or_proportion}
                          onChange={(e) => handleIngredientChange(idx, 'quantity_or_proportion', e.target.value)}
                        />
                      </td>
                      <td>
                        {ingredients.length > 1 && (
                          <button
                            type="button"
                            className="btn-remove-ing"
                            onClick={() => handleRemoveIngredient(idx)}
                            title="Remove ingredient"
                          >
                            ✕
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="form-submit-row">
            <button type="submit" className="btn-submit-match" disabled={isLoading}>
              {isLoading ? 'Evaluating Prior-Art Tiers...' : '🔍 Evaluate Classical Prior Art'}
            </button>
          </div>
        </form>
      </div>

      {/* Loading State */}
      {isLoading && (
        <LoadingState
          title="Executing Prior-Art Evidentiary Matcher..."
          subtitle="Aligning ingredient identities, calculating directional overlap S(A, B), and evaluating 5 similarity tiers..."
        />
      )}

      {/* API Error State */}
      {errorMessage && <ApiErrorState message={errorMessage} onRetry={handleRunMatch} />}

      {/* =====================================================================
          MATCH RESULTS REPORT AREA
         ===================================================================== */}
      {matchResult && (
        <div className="prior-art-results-area">
          <div className="results-status-banner">
            <div className="status-banner-left">
              <span className="status-label">Prior-Art Evidentiary Status:</span>
              <span
                className={`status-pill ${
                  matchResult.query_status === 'SUCCESS'
                    ? 'status-success'
                    : matchResult.query_status === 'REFUSED_VERDICT_REQUEST'
                    ? 'status-refusal'
                    : 'status-abstention'
                }`}
              >
                {matchResult.query_status}
              </span>
            </div>
            <span className="candidates-count-tag">
              {matchResult.total_candidates_found} Candidate Monograph(s) Identified
            </span>
          </div>

          {/* Explanation Banner */}
          {matchResult.explanation && (
            <div className="explanation-card">
              <p>{matchResult.explanation}</p>
            </div>
          )}

          {/* Non-Adjudication Refusal Notice if user asked for a novelty verdict */}
          {matchResult.query_status === 'REFUSED_VERDICT_REQUEST' && (
            <AbstentionNotice
              title="Statutory Non-Adjudication Refusal"
              reason={matchResult.explanation}
              status="REFUSED_VERDICT_REQUEST"
              suggestedAction="Consult a registered Indian patent agent or attorney for patentability and novelty assessments under Section 3(p) and 3(e)."
            />
          )}

          {/* Botanical Ambiguity Warnings */}
          {matchResult.botanical_ambiguity_warnings && matchResult.botanical_ambiguity_warnings.length > 0 && (
            <BotanicalAmbiguityWarning warnings={matchResult.botanical_ambiguity_warnings} />
          )}

          {/* Candidate Prior-Art Cards */}
          {matchResult.candidates && matchResult.candidates.length > 0 && (
            <div className="candidates-list-group">
              <h3 className="section-heading">Retrieved Classical Prior-Art Candidates</h3>

              {matchResult.candidates.map((cand) => {
                const isExpanded = expandedCandidateId === cand.monograph_id;
                const tierClass = getTierBadgeClass(cand.primary_similarity_tier);

                return (
                  <div key={cand.monograph_id} className="candidate-card">
                    <div
                      className="candidate-card-header"
                      onClick={() => setExpandedCandidateId(isExpanded ? null : cand.monograph_id)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ')
                          setExpandedCandidateId(isExpanded ? null : cand.monograph_id);
                      }}
                    >
                      <div className="candidate-header-left">
                        <span className="candidate-rank-badge">#{cand.relevance_rank}</span>
                        <div>
                          <h4 className="candidate-title">{cand.formulation_name_english}</h4>
                          <span className="candidate-title-sa">{cand.formulation_name_sanskrit}</span>
                        </div>
                        <span className={`tier-badge ${tierClass}`}>{cand.primary_similarity_tier}</span>
                      </div>

                      <div className="candidate-header-right">
                        <div className="overlap-stat-chip">
                          <span className="overlap-stat-label">Overlap S(A, B):</span>
                          <span className="overlap-stat-val font-mono">
                            {(cand.ingredient_overlap.overlap_score * 100).toFixed(1)}%
                          </span>
                        </div>
                        <span className="candidate-toggle-icon">{isExpanded ? '▲' : '▼'}</span>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="candidate-details-body">
                        {/* Tier Rationale */}
                        <div className="tier-rationale-box">
                          <span className="rationale-icon">💡</span>
                          <div>
                            <strong>Primary Similarity Tier Assessment:</strong>
                            <p>{cand.tier_explanations[cand.primary_similarity_tier] || 'Evidentiary match rationale.'}</p>
                          </div>
                        </div>

                        {/* Quantitative Overlap Metrics */}
                        <div className="overlap-metrics-grid">
                          <div className="metric-card">
                            <span className="metric-title">Directional Overlap Score S(A, B)</span>
                            <span className="metric-value font-mono">
                              {cand.ingredient_overlap.overlap_score} ({cand.ingredient_overlap.common_ingredient_count} /{' '}
                              {cand.ingredient_overlap.total_candidate_ingredients} candidate herbs)
                            </span>
                            <span className="metric-sub">
                              Denominator: Distinct confirmed proposed ingredients |I_A|
                            </span>
                          </div>
                          <div className="metric-card">
                            <span className="metric-title">Reference Coverage S_rev(A, B)</span>
                            <span className="metric-value font-mono">
                              {cand.ingredient_overlap.reverse_overlap_score} ({cand.ingredient_overlap.common_ingredient_count} /{' '}
                              {cand.ingredient_overlap.total_reference_ingredients} reference herbs)
                            </span>
                            <span className="metric-sub">
                              Denominator: Distinct classical monograph ingredients |I_B|
                            </span>
                          </div>
                        </div>

                        {/* Composition Overlap Matrix */}
                        <h5 className="sub-heading">Compositional Comparison Matrix</h5>
                        <div className="table-wrapper">
                          <table className="comparison-matrix-table">
                            <thead>
                              <tr>
                                <th>Comparison Attribute</th>
                                <th>Proposed Formulation</th>
                                <th>Classical Monograph ({cand.formulation_name_english})</th>
                              </tr>
                            </thead>
                            <tbody>
                              <tr>
                                <td>
                                  <strong>Confirmed Common Ingredients</strong>
                                </td>
                                <td>
                                  {cand.ingredient_overlap.common_ingredients.length > 0 ? (
                                    cand.ingredient_overlap.common_ingredients.map((c, i) => (
                                      <div key={i} className="common-ing-chip">
                                        ✓ {c.candidate_ingredient_name}{' '}
                                        <em>({c.accepted_binomial || c.canonical_sanskrit})</em>
                                        {c.plant_part_matched && <span className="tag-part-match">Part Match</span>}
                                        {c.proportion_matched && <span className="tag-prop-match">Ratio Match</span>}
                                      </div>
                                    ))
                                  ) : (
                                    <span className="empty-val">—</span>
                                  )}
                                </td>
                                <td>
                                  {cand.ingredient_overlap.common_ingredients.length > 0 ? (
                                    cand.ingredient_overlap.common_ingredients.map((c, i) => (
                                      <div key={i} className="common-ing-chip">
                                        ✓ {c.canonical_sanskrit} ({c.reference_plant_part || 'Part in text'}) -{' '}
                                        {c.reference_proportion || 'Ratio in text'}
                                      </div>
                                    ))
                                  ) : (
                                    <span className="empty-val">—</span>
                                  )}
                                </td>
                              </tr>
                              <tr>
                                <td>
                                  <strong>Candidate-Only Ingredients (Novel / Excipients)</strong>
                                </td>
                                <td>
                                  {cand.ingredient_overlap.candidate_only_ingredients.length > 0 ? (
                                    cand.ingredient_overlap.candidate_only_ingredients.map((ing, i) => (
                                      <span key={i} className="candidate-only-pill">
                                        + {ing}
                                      </span>
                                    ))
                                  ) : (
                                    <span className="empty-val">None (All candidate herbs matched in reference)</span>
                                  )}
                                </td>
                                <td className="empty-val">—</td>
                              </tr>
                              <tr>
                                <td>
                                  <strong>Reference-Only Ingredients (Missing from Candidate)</strong>
                                </td>
                                <td className="empty-val">—</td>
                                <td>
                                  {cand.ingredient_overlap.reference_only_ingredients.length > 0 ? (
                                    cand.ingredient_overlap.reference_only_ingredients.map((ing, i) => (
                                      <span key={i} className="reference-only-pill">
                                        - {ing}
                                      </span>
                                    ))
                                  ) : (
                                    <span className="empty-val">None (All reference herbs present in candidate)</span>
                                  )}
                                </td>
                              </tr>
                              <tr>
                                <td>
                                  <strong>Modality & Dosage Form</strong>
                                </td>
                                <td>{modality}</td>
                                <td>{cand.dosage_form}</td>
                              </tr>
                            </tbody>
                          </table>
                        </div>

                        {/* Modality & Indication Evidence */}
                        {cand.modality_match_evidence && (
                          <div className="evidence-callout">
                            <strong>Modality Evidence:</strong> {cand.modality_match_evidence}
                          </div>
                        )}
                        {cand.indication_match_evidence && (
                          <div className="evidence-callout">
                            <strong>Indication Evidence:</strong> {cand.indication_match_evidence}
                          </div>
                        )}

                        {/* Supporting Pharmacopoeial Citation */}
                        <div className="candidate-citation-box">
                          <h5 className="sub-heading">Grounded Pharmacopoeial Provenance</h5>
                          <CitationCard citation={cand.citation} />
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Statutory Patent Context (Section 3(p), 3(e), 3(d)) */}
          <div className="statutory-context-card">
            <h4 className="card-section-title">Applicable Statutory Patent Provisions (Indian Patents Act, 1970)</h4>
            <div className="provisions-notes-list">
              <div className="provision-note-item">
                <strong className="provision-name font-mono">Section 3(p), Indian Patents Act, 1970</strong>
                <p>
                  Bars patenting of inventions that are traditional knowledge or aggregations/duplications of known
                  properties of traditionally known components. Documented classical formulations in PCIM&H pharmacopoeias
                  constitute public prior art under this provision.
                </p>
              </div>
              <div className="provision-note-item">
                <strong className="provision-name font-mono">Section 3(e), Indian Patents Act, 1970</strong>
                <p>
                  Bars patenting of mere admixtures resulting only in aggregation of properties. For polyherbal mixtures,
                  patent examiners require experimental demonstration of unexpected synergistic interaction.
                </p>
              </div>
              <div className="provision-note-item">
                <strong className="provision-name font-mono">Section 3(d), Indian Patents Act, 1970</strong>
                <p>
                  Bars the mere discovery of a new form of a known substance without enhancement of the known efficacy of that substance.
                </p>
              </div>
            </div>
          </div>

          {/* Mandatory Disclaimers */}
          <LegalDisclaimer
            type="prior-art"
            customText={matchResult.disclaimer}
            corpusLimitation={matchResult.corpus_limitation_notice}
          />
        </div>
      )}
    </div>
  );
}

