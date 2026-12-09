import React, { useState, useEffect, useCallback } from 'react';
import { fetchClassicalOverview, retrieveClassical, compareClassical } from '../api';
import BotanicalAmbiguityWarning from './BotanicalAmbiguityWarning';
import AbstentionNotice from './AbstentionNotice';
import CitationCard from './CitationCard';
import LegalDisclaimer from './LegalDisclaimer';
import LoadingState from './LoadingState';
import ApiErrorState from './ApiErrorState';

export default function ClassicalExplorer({ onBack = null }) {
  const [activeTab, setActiveTab] = useState('browse'); // 'browse' | 'search' | 'compare'

  // Overview State
  const [overviewData, setOverviewData] = useState(null);
  const [isOverviewLoading, setIsOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState(null);

  // Selected Formulation Detail Drawer/Modal
  const [selectedFormulation, setSelectedFormulation] = useState(null);

  // Search State
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResult, setSearchResult] = useState(null);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState(null);

  // Compare State
  const [selectedMonographsForCompare, setSelectedMonographsForCompare] = useState([
    'form-trikatu-churna',
    'form-triphala-churna',
  ]);
  const [compareResult, setCompareResult] = useState(null);
  const [isComparing, setIsComparing] = useState(false);
  const [compareError, setCompareError] = useState(null);

  const loadOverview = useCallback(() => {
    fetchClassicalOverview()
      .then((data) => {
        setOverviewData(data);
        setIsOverviewLoading(false);
      })
      .catch((err) => {
        console.error('Failed to load classical overview:', err);
        setOverviewError(err.message || 'Unable to connect to classical formulary service.');
        setIsOverviewLoading(false);
      });
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  // Handle Formulation Click (fetches full monograph details via retrieve)
  const handleSelectFormulation = async (monographId) => {
    try {
      const res = await retrieveClassical({ query: `Retrieve ${monographId}`, monograph_id: monographId });
      if (res && res.formulations && res.formulations.length > 0) {
        setSelectedFormulation(res.formulations[0]);
      } else {
        setSelectedFormulation(null);
      }
    } catch (err) {
      console.error('Failed to load formulation detail:', err);
    }
  };

  // Handle Search Submission
  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    if (!searchQuery.trim() || isSearching) return;

    setIsSearching(true);
    setSearchError(null);
    setSearchResult(null);

    try {
      const data = await retrieveClassical({ query: searchQuery.trim(), limit: 5 });
      setSearchResult(data);
    } catch (err) {
      console.error('Search failed:', err);
      setSearchError(err.message || 'Classical search encountered an error.');
    } finally {
      setIsSearching(false);
    }
  };

  // Handle Quick Search Prompt
  const handleQuickSearch = (prompt) => {
    setSearchQuery(prompt);
    setIsSearching(true);
    setSearchError(null);
    setSearchResult(null);
    retrieveClassical({ query: prompt, limit: 5 })
      .then((data) => setSearchResult(data))
      .catch((err) => setSearchError(err.message || 'Classical search error.'))
      .finally(() => setIsSearching(false));
  };

  // Handle Compare Submission
  const handleCompare = async () => {
    if (selectedMonographsForCompare.length < 2) {
      setCompareError('Select at least two formulations for comparative analysis.');
      return;
    }
    setIsComparing(true);
    setCompareError(null);
    setCompareResult(null);

    try {
      const data = await compareClassical(selectedMonographsForCompare);
      setCompareResult(data);
    } catch (err) {
      console.error('Comparison failed:', err);
      setCompareError(err.message || 'Formulation comparison encountered an error.');
    } finally {
      setIsComparing(false);
    }
  };

  const handleToggleCompareMonograph = (monoId) => {
    setSelectedMonographsForCompare((prev) =>
      prev.includes(monoId) ? prev.filter((id) => id !== monoId) : [...prev, monoId]
    );
  };

  return (
    <div className="classical-explorer-container">
      {/* Module Header */}
      <div className="explorer-header">
        <div className="explorer-header-left">
          <span className="explorer-icon">🌿</span>
          <div>
            <h2 className="explorer-title">Classical Formulation & Botanical Synonym Explorer</h2>
            <p className="explorer-subtitle">
              Ground-truth Ayurvedic Pharmacopoeia of India (API) monographs, First Schedule treatises & BSI taxonomy
            </p>
          </div>
        </div>
        {onBack && (
          <button type="button" className="btn-cancel-wizard" onClick={onBack}>
            ✕ Exit
          </button>
        )}
      </div>

      {/* Explorer Tabs */}
      <div className="explorer-tabs-bar">
        <button
          type="button"
          className={`explorer-tab-btn ${activeTab === 'browse' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('browse')}
        >
          📖 Verified Monographs ({overviewData?.total_verified_formulations || 7})
        </button>
        <button
          type="button"
          className={`explorer-tab-btn ${activeTab === 'search' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('search')}
        >
          🔍 Search & Synonym Viewer
        </button>
        <button
          type="button"
          className={`explorer-tab-btn ${activeTab === 'compare' ? 'tab-active' : ''}`}
          onClick={() => setActiveTab('compare')}
        >
          ⚖️ Formulation Comparator
        </button>
      </div>

      {/* =====================================================================
          TAB 1: BROWSE VERIFIED MONOGRAPHS
         ===================================================================== */}
      {activeTab === 'browse' && (
        <div className="explorer-tab-content">
          {isOverviewLoading ? (
            <LoadingState
              title="Loading Verified Classical Formulations..."
              subtitle="Fetching PCIM&H gazetted monographs from ayurveda_classical_formulary_corpus..."
            />
          ) : overviewError ? (
            <ApiErrorState message={overviewError} onRetry={loadOverview} />
          ) : (
            <>
              <div className="corpus-meta-banner">
                <div className="meta-item">
                  <span className="meta-label">Verified Reference Monographs:</span>
                  <span className="meta-val font-mono">{overviewData?.total_verified_formulations || 7}</span>
                </div>
                <div className="meta-item">
                  <span className="meta-label">Primary Authority:</span>
                  <span className="meta-val">PCIM&H, Ministry of Ayush</span>
                </div>
                <div className="meta-item">
                  <span className="meta-label">Statutory Basis:</span>
                  <span className="meta-val">Drugs and Cosmetics Act, 1940 First Schedule</span>
                </div>
              </div>

              {/* Monograph Cards Grid */}
              <div className="monographs-grid">
                {(overviewData?.verified_formulations || []).map((form) => (
                  <div
                    key={form.monograph_id}
                    className="monograph-card"
                    onClick={() => handleSelectFormulation(form.monograph_id)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') handleSelectFormulation(form.monograph_id);
                    }}
                  >
                    <div className="monograph-card-top">
                      <span className="monograph-dosage-pill">{form.dosage_form}</span>
                      <span className="monograph-ref-chip font-mono">{form.monograph_id}</span>
                    </div>
                    <h3 className="monograph-name-en">{form.name_english}</h3>
                    <h4 className="monograph-name-sa">{form.name_sanskrit}</h4>
                    <p className="monograph-meta-line font-mono">{form.monograph_ref}</p>

                    <div className="monograph-stats-row">
                      <span className="stat-pill">🌿 {form.ingredient_count} Ingredients</span>
                      <span className="stat-pill">📋 {form.indications_count} Indications</span>
                    </div>

                    <button type="button" className="btn-view-monograph">
                      Inspect Monograph ➔
                    </button>
                  </div>
                ))}
              </div>

              {/* Selected Formulation Modal Drawer */}
              {selectedFormulation && (
                <div className="monograph-modal-overlay" onClick={() => setSelectedFormulation(null)}>
                  <div
                    className="monograph-modal-content"
                    onClick={(e) => e.stopPropagation()}
                    role="dialog"
                    aria-modal="true"
                  >
                    <div className="modal-header">
                      <div>
                        <span className="modal-dosage-badge">{selectedFormulation.dosage_form}</span>
                        <h2 className="modal-title">{selectedFormulation.formulation_name_english}</h2>
                        <h3 className="modal-subtitle">{selectedFormulation.formulation_name_sanskrit}</h3>
                      </div>
                      <button
                        type="button"
                        className="btn-close-modal"
                        onClick={() => setSelectedFormulation(null)}
                      >
                        ✕
                      </button>
                    </div>

                    <div className="modal-body">
                      {/* Classical Treatise and Page Provenance */}
                      <div className="provenance-box">
                        <div className="prov-row">
                          <strong>Parent Classical Treatise:</strong>{' '}
                          <span>{selectedFormulation.classical_source_treatise}</span>
                        </div>
                        <div className="prov-row">
                          <strong>Official Pharmacopoeia:</strong>{' '}
                          <span className="font-mono">{selectedFormulation.pharmacopoeia_monograph_ref}</span>
                        </div>
                        {selectedFormulation.citation && (
                          <div className="prov-citation">
                            <CitationCard citation={selectedFormulation.citation} />
                          </div>
                        )}
                      </div>

                      {/* Ingredients Bill of Materials */}
                      <h4 className="sub-heading">Constituent Botanical & Mineral Ingredients ({selectedFormulation.ingredients.length})</h4>
                      <div className="table-wrapper">
                        <table className="ingredient-bom-table">
                          <thead>
                            <tr>
                              <th>Sanskrit Name</th>
                              <th>Accepted Botanical Binomial</th>
                              <th>Plant Part Used</th>
                              <th>Prescribed Quantity</th>
                              <th>Ratio</th>
                            </tr>
                          </thead>
                          <tbody>
                            {selectedFormulation.ingredients.map((ing) => (
                              <tr key={ing.ingredient_id}>
                                <td>
                                  <strong>{ing.sanskrit_name}</strong>
                                  {ing.is_ambiguous && (
                                    <span className="ambig-tag" title={ing.ambiguity_notes}>
                                      ⚠️ Ambiguous
                                    </span>
                                  )}
                                </td>
                                <td>
                                  <em>{ing.accepted_binomial || 'Classical Mineral / Excipient'}</em>
                                </td>
                                <td>{ing.plant_part || '—'}</td>
                                <td>{ing.quantity_prescribed || '—'}</td>
                                <td className="font-mono">{ing.ratio !== null ? ing.ratio : '—'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {/* Preparation Method */}
                      {selectedFormulation.preparation_method && (
                        <div className="prep-method-box">
                          <h4 className="sub-heading">Preparation Method (Classical Formulation Shodhana / Bhavana)</h4>
                          <p>{selectedFormulation.preparation_method}</p>
                        </div>
                      )}

                      {/* Therapeutic Indications */}
                      <h4 className="sub-heading">Documented Classical Indications (Roga Rogadhikara)</h4>
                      <div className="indications-tags">
                        {selectedFormulation.therapeutic_indications.map((ind, iIdx) => (
                          <span key={iIdx} className="indication-tag">
                            {ind}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* =====================================================================
          TAB 2: SEARCH & BOTANICAL SYNONYM VIEWER
         ===================================================================== */}
      {activeTab === 'search' && (
        <div className="explorer-tab-content">
          <div className="search-box-card">
            <h3 className="section-title">Classical Search & Botanical Disambiguation</h3>
            <p className="section-desc">
              Query classical formulations, specific herbs, botanical binomials, or classical treatises.
            </p>

            <form onSubmit={handleSearch} className="classical-search-form">
              <input
                type="text"
                className="search-input"
                placeholder="e.g. 'Find formulations containing Haritaki', 'Brahmi Ghrita', 'Maricha'"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
              <button type="submit" className="btn-search-submit" disabled={isSearching}>
                {isSearching ? 'Searching...' : '🔍 Search'}
              </button>
            </form>

            <div className="quick-prompts-row">
              <span className="quick-prompts-label">Suggested Queries:</span>
              <button
                type="button"
                className="chip-prompt"
                onClick={() => handleQuickSearch('Find formulations containing Haritaki')}
              >
                Formulations with Haritaki
              </button>
              <button
                type="button"
                className="chip-prompt"
                onClick={() => handleQuickSearch('Brahmi')}
              >
                Disambiguate Brahmi
              </button>
              <button
                type="button"
                className="chip-prompt"
                onClick={() => handleQuickSearch('Shankhapushpi')}
              >
                Disambiguate Shankhapushpi
              </button>
              <button
                type="button"
                className="chip-prompt"
                onClick={() => handleQuickSearch('Retrieve Trikatu Churna')}
              >
                Trikatu Churna
              </button>
            </div>
          </div>

          {isSearching && (
            <LoadingState
              title="Querying Classical Formulary Corpus..."
              subtitle="Applying diacritic normalization, botanical entity linking, and First Schedule citations..."
            />
          )}

          {searchError && <ApiErrorState message={searchError} onRetry={handleSearch} />}

          {/* Search Results Display */}
          {searchResult && (
            <div className="search-results-area">
              {/* Abstention or Safety Notice */}
              {searchResult.status === 'SAFE_ABSTENTION' && (
                <AbstentionNotice
                  title="Classical Boundary Notice"
                  reason={searchResult.explanation}
                  status="SAFE_ABSTENTION"
                />
              )}

              {/* Botanical Ambiguity Warnings */}
              {searchResult.ambiguous_entity_warnings && searchResult.ambiguous_entity_warnings.length > 0 && (
                <BotanicalAmbiguityWarning warnings={searchResult.ambiguous_entity_warnings} />
              )}

              {/* Formulations Retrieved */}
              {searchResult.formulations && searchResult.formulations.length > 0 && (
                <div className="retrieved-formulations-group">
                  <h3 className="section-heading">
                    Matching Formulation Monographs ({searchResult.formulations.length})
                  </h3>
                  <div className="monographs-grid">
                    {searchResult.formulations.map((form) => (
                      <div
                        key={form.monograph_id}
                        className="monograph-card"
                        onClick={() => handleSelectFormulation(form.monograph_id)}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') handleSelectFormulation(form.monograph_id);
                        }}
                      >
                        <div className="monograph-card-top">
                          <span className="monograph-dosage-pill">{form.dosage_form}</span>
                          <span className="monograph-ref-chip font-mono">{form.monograph_id}</span>
                        </div>
                        <h3 className="monograph-name-en">{form.formulation_name_english}</h3>
                        <h4 className="monograph-name-sa">{form.formulation_name_sanskrit}</h4>
                        <p className="monograph-meta-line font-mono">{form.pharmacopoeia_monograph_ref}</p>
                        <div className="monograph-stats-row">
                          <span className="stat-pill">🌿 {form.ingredients.length} Ingredients</span>
                        </div>
                        <button type="button" className="btn-view-monograph">
                          View Details ➔
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Non-Exhaustiveness Disclosure */}
              {searchResult.non_exhaustive_notice && (
                <div className="non-exhaustive-banner">
                  <span className="non-ex-icon">ℹ️</span>
                  <span>{searchResult.non_exhaustive_notice}</span>
                </div>
              )}

              <LegalDisclaimer type="classical" customText={searchResult.disclaimer} />
            </div>
          )}
        </div>
      )}

      {/* =====================================================================
          TAB 3: FORMULATION COMPARATOR
         ===================================================================== */}
      {activeTab === 'compare' && (
        <div className="explorer-tab-content">
          <div className="compare-selector-card">
            <h3 className="section-title">Comparative Formulation Analysis</h3>
            <p className="section-desc">
              Select two or more classical formulations to compare their confirmed botanical ingredients,
              plant parts, and recorded proportions without inferring clinical equivalence.
            </p>

            <div className="formulations-checkbox-grid">
              {(overviewData?.verified_formulations || []).map((form) => {
                const isSelected = selectedMonographsForCompare.includes(form.monograph_id);
                return (
                  <label
                    key={form.monograph_id}
                    className={`compare-checkbox-item ${isSelected ? 'is-selected' : ''}`}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => handleToggleCompareMonograph(form.monograph_id)}
                    />
                    <span>
                      <strong>{form.name_english}</strong> ({form.dosage_form})
                    </span>
                  </label>
                );
              })}
            </div>

            <div className="compare-actions-bar">
              <button
                type="button"
                className="btn-run-compare"
                onClick={handleCompare}
                disabled={isComparing || selectedMonographsForCompare.length < 2}
              >
                {isComparing ? 'Comparing Compositions...' : '⚖️ Compare Selected Formulations'}
              </button>
            </div>
          </div>

          {isComparing && (
            <LoadingState
              title="Executing Comparative Formulation Analysis..."
              subtitle="Aligning ingredient bills of materials, botanical binomials, plant parts, and proportions..."
            />
          )}

          {compareError && <ApiErrorState message={compareError} onRetry={handleCompare} />}

          {/* Comparison Results Area */}
          {compareResult && (
            <div className="compare-results-area">
              <div className="compare-results-header">
                <h3 className="section-heading">
                  Comparison: {Object.values(compareResult.compared_formulation_names).join(' vs. ')}
                </h3>
              </div>

              {/* Common Ingredients Table */}
              <div className="compare-block">
                <h4 className="compare-block-title">
                  Confirmed Common Ingredients ({compareResult.common_ingredients.length})
                </h4>
                {compareResult.common_ingredients.length === 0 ? (
                  <p className="empty-text">No confirmed common botanical ingredients identified.</p>
                ) : (
                  <div className="table-wrapper">
                    <table className="comparison-table">
                      <thead>
                        <tr>
                          <th>Sanskrit Name</th>
                          <th>Accepted Binomial</th>
                          <th>Plant Parts Across Formulations</th>
                          <th>Recorded Proportions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {compareResult.common_ingredients.map((item, idx) => (
                          <tr key={idx}>
                            <td>
                              <strong>{item.sanskrit_name}</strong>
                              {item.is_ambiguous && <span className="ambig-tag">⚠️ Ambiguous</span>}
                            </td>
                            <td><em>{item.accepted_binomial || 'Mineral / Derivative'}</em></td>
                            <td>
                              {Object.entries(item.plant_parts || {}).map(([fid, part]) => (
                                <div key={fid}>
                                  <span className="fid-tag font-mono">{fid}:</span> {part || 'Unspecified'}
                                </div>
                              ))}
                            </td>
                            <td>
                              {Object.entries(item.proportions || {}).map(([fid, prop]) => (
                                <div key={fid}>
                                  <span className="fid-tag font-mono">{fid}:</span> {prop || 'Unspecified'}
                                </div>
                              ))}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Distinct Ingredients Table */}
              <div className="compare-block">
                <h4 className="compare-block-title">
                  Formulation-Specific Ingredients ({compareResult.different_ingredients.length})
                </h4>
                <div className="table-wrapper">
                  <table className="comparison-table">
                    <thead>
                      <tr>
                        <th>Sanskrit Name</th>
                        <th>Accepted Binomial</th>
                        <th>Present In</th>
                        <th>Absent From</th>
                      </tr>
                    </thead>
                    <tbody>
                      {compareResult.different_ingredients.map((item, idx) => (
                        <tr key={idx}>
                          <td><strong>{item.sanskrit_name}</strong></td>
                          <td><em>{item.accepted_binomial || 'Mineral / Derivative'}</em></td>
                          <td>
                            <span className="present-badge">
                              {item.present_in.map((fid) => compareResult.compared_formulation_names[fid] || fid).join(', ')}
                            </span>
                          </td>
                          <td>
                            <span className="absent-badge">
                              {item.absent_from.map((fid) => compareResult.compared_formulation_names[fid] || fid).join(', ')}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Citations Card */}
              {compareResult.citations && compareResult.citations.length > 0 && (
                <div className="compare-citations-block">
                  <h4 className="sub-heading">Pharmacopoeial Provenance Citations</h4>
                  {compareResult.citations.map((cit, cIdx) => (
                    <CitationCard key={cIdx} citation={cit} index={cIdx} />
                  ))}
                </div>
              )}

              {/* Clinical Non-Equivalence Disclaimer */}
              <LegalDisclaimer
                type="classical"
                customText={compareResult.clinical_non_equivalence_disclaimer}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
