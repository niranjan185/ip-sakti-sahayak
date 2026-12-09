import React, { useState } from 'react';
import { submitABSAssessment } from '../api';
import BotanicalAmbiguityWarning from './BotanicalAmbiguityWarning';
import CitationCard from './CitationCard';
import LegalDisclaimer from './LegalDisclaimer';
import LoadingState from './LoadingState';
import ApiErrorState from './ApiErrorState';

const CITIZENSHIP_OPTIONS = [
  { value: 'INDIAN_CITIZEN', label: 'Indian Citizen' },
  { value: 'NON_INDIAN_CITIZEN', label: 'Non-Indian Citizen (Foreigner)' },
  { value: 'NRI', label: 'Non-Resident Indian (NRI)' },
  { value: 'UNSPECIFIED', label: 'Unspecified / Under Evaluation' },
];

const ENTITY_TYPE_OPTIONS = [
  { value: 'INDIVIDUAL', label: 'Individual Person' },
  { value: 'INDIAN_COMPANY', label: 'Indian Domestic Company (No Foreign Control)' },
  { value: 'INDIAN_ENTITY_WITH_FOREIGN_PARTICIPATION', label: 'Indian Entity with Foreign Equity / Shareholding' },
  { value: 'FOREIGN_COMPANY', label: 'Foreign Company / Body Corporate (Incorporated Outside India)' },
  { value: 'AYUSH_PRACTITIONER', label: 'Registered AYUSH Practitioner / Vaidya' },
  { value: 'RESEARCH_INSTITUTION', label: 'Academic / Public Research Institution' },
];

const PROVENANCE_OPTIONS = [
  { value: 'WILD', label: 'Wild Harvested (Forest / Natural Habitat)' },
  { value: 'CULTIVATED', label: 'Cultivated Medicinal Plant (Farm / Plantation)' },
  { value: 'NORMALLY_TRADED_COMMODITY', label: 'Notified Normally Traded as Commodity (NTAC)' },
  { value: 'UNKNOWN', label: 'Unknown / Sourced from Open Market' },
];

const ACTIVITY_OPTIONS = [
  {
    id: 'RESEARCH',
    label: 'Scientific Research',
    description: 'Basic or applied research on biological resources obtained from India.',
  },
  {
    id: 'COMMERCIAL_UTILIZATION',
    label: 'Commercial Utilization',
    description: 'Manufacturing drugs, industrial goods, cosmetics, or commercial commodities.',
  },
  {
    id: 'BIO_SURVEY_BIO_UTILIZATION',
    label: 'Bio-Survey & Bio-Utilization',
    description: 'Surveying, collecting, characterizing, or inventorying biological resources.',
  },
  {
    id: 'TRANSFER_OF_RESEARCH_RESULTS',
    label: 'Transfer of Research Results',
    description: 'Transferring research results to foreign entities or non-Indian persons (Section 4).',
  },
  {
    id: 'INTELLECTUAL_PROPERTY_APPLICATION',
    label: 'Intellectual Property (Patent) Application',
    description: 'Filing a patent application inside or outside India based on Indian biological resources (Section 6).',
  },
  {
    id: 'THIRD_PARTY_TRANSFER',
    label: 'Third-Party Transfer of Accessed Material',
    description: 'Transferring accessed biological resources to another person/entity (Section 20).',
  },
  {
    id: 'COMMERCIALISATION_OF_PATENTED_INVENTION',
    label: 'Commercialisation of Patented Invention',
    description: 'Commercial manufacturing or licensing of a patented invention based on Indian biological resources (Section 6(1B)).',
  },
];

const STEPS = [
  { id: 'applicant', label: 'Applicant' },
  { id: 'resource', label: 'Biological Resource' },
  { id: 'activities', label: 'Activities' },
  { id: 'review', label: 'Review' },
];

export default function ABSWizard({ onCancel = null }) {
  const [currentStep, setCurrentStep] = useState(0);

  // Form State
  const [applicant, setApplicant] = useState({
    citizenship: 'INDIAN_CITIZEN',
    entity_type: 'INDIAN_COMPANY',
    country_of_incorporation: 'India',
    has_foreign_shareholding: false,
    foreign_shareholding_percentage: '',
    is_controlled_by_foreigner: false,
    control_details: '',
    is_registered_ayush_practitioner: false,
  });

  const [resource, setResource] = useState({
    resource_name: 'Brahmi',
    botanical_name: '',
    vernacular_name: '',
    plant_part: 'Whole plant',
    source_state: 'Kerala',
    provenance: 'CULTIVATED',
    has_certificate_of_origin: true,
    is_ntac_notified: false,
  });

  const [selectedActivities, setSelectedActivities] = useState(['COMMERCIAL_UTILIZATION']);

  // Async State
  const [isLoading, setIsLoading] = useState(false);
  const [assessmentResult, setAssessmentResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // Validation
  const validateCurrentStep = () => {
    if (currentStep === 0) {
      if (!applicant.citizenship || !applicant.entity_type) {
        setErrorMessage('Please select both citizenship category and entity type.');
        return false;
      }
    } else if (currentStep === 1) {
      if (!resource.resource_name.trim()) {
        setErrorMessage('Biological resource name is required.');
        return false;
      }
    } else if (currentStep === 2) {
      if (selectedActivities.length === 0) {
        setErrorMessage('Please select at least one proposed activity.');
        return false;
      }
    }
    setErrorMessage(null);
    return true;
  };

  const handleNext = () => {
    if (!validateCurrentStep()) return;
    if (currentStep < STEPS.length - 1) {
      setCurrentStep((prev) => prev + 1);
    } else {
      handleSubmitAssessment();
    }
  };

  const handlePrevious = () => {
    setErrorMessage(null);
    if (currentStep > 0) {
      setCurrentStep((prev) => prev - 1);
    }
  };

  const handleToggleActivity = (activityId) => {
    setSelectedActivities((prev) =>
      prev.includes(activityId) ? prev.filter((id) => id !== activityId) : [...prev, activityId]
    );
  };

  const handleSubmitAssessment = async () => {
    setIsLoading(true);
    setErrorMessage(null);

    const payload = {
      applicant: {
        citizenship: applicant.citizenship,
        entity_type: applicant.entity_type,
        country_of_incorporation: applicant.country_of_incorporation || 'India',
        has_foreign_shareholding: Boolean(applicant.has_foreign_shareholding),
        foreign_shareholding_percentage: applicant.foreign_shareholding_percentage
          ? parseFloat(applicant.foreign_shareholding_percentage)
          : null,
        is_controlled_by_foreigner:
          applicant.entity_type === 'INDIAN_ENTITY_WITH_FOREIGN_PARTICIPATION'
            ? applicant.is_controlled_by_foreigner
            : null,
        control_details: applicant.control_details || null,
        is_registered_ayush_practitioner: Boolean(applicant.is_registered_ayush_practitioner),
      },
      biological_resource: {
        resource_name: resource.resource_name.trim(),
        botanical_name: resource.botanical_name.trim() || null,
        vernacular_name: resource.vernacular_name.trim() || null,
        plant_part: resource.plant_part.trim() || null,
        source_state: resource.source_state.trim() || null,
        provenance: resource.provenance,
        has_certificate_of_origin: Boolean(resource.has_certificate_of_origin),
        is_ntac_notified: Boolean(resource.is_ntac_notified),
      },
      activities: selectedActivities,
    };

    try {
      const data = await submitABSAssessment(payload);
      setAssessmentResult(data);
    } catch (err) {
      console.error('ABS Assessment failed:', err);
      setErrorMessage(err.message || 'Failed to complete ABS regulatory assessment.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setAssessmentResult(null);
    setCurrentStep(0);
    setErrorMessage(null);
  };

  // ---------------------------------------------------------------------------
  // RENDER ASSESSMENT RESULTS
  // ---------------------------------------------------------------------------
  if (assessmentResult) {
    const isClarification = assessmentResult.decision_state === 'CLARIFICATION_REQUIRED';
    const isConditional = assessmentResult.decision_state === 'CONDITIONAL';

    return (
      <div className="abs-results-container">
        <div className="abs-results-header">
          <div className="results-header-left">
            <span className="results-icon">📋</span>
            <div>
              <h2 className="results-title">ABS Regulatory Pathway Assessment</h2>
              <p className="results-subtitle">
                Biological Diversity Act, 2002 & Biological Diversity (Amendment) Act, 2023
              </p>
            </div>
          </div>
          <div className="results-header-right">
            <span
              className={`decision-state-pill ${
                isClarification
                  ? 'state-pill-clarification'
                  : isConditional
                  ? 'state-pill-conditional'
                  : 'state-pill-categorical'
              }`}
            >
              {assessmentResult.decision_state}
            </span>
            <button type="button" className="btn-new-assessment" onClick={handleReset}>
              ➕ New Assessment
            </button>
          </div>
        </div>

        {/* Narrative Summary */}
        <div className="abs-summary-card">
          <h4 className="card-section-title">Assessment Summary</h4>
          <p className="summary-narrative">{assessmentResult.summary}</p>
        </div>

        {/* Botanical Ambiguity Warning if flagged */}
        {assessmentResult.resource_classification?.botanical_ambiguity && (
          <BotanicalAmbiguityWarning
            warnings={[assessmentResult.resource_classification.botanical_ambiguity]}
          />
        )}

        {/* Classification Breakdown Row */}
        <div className="abs-classification-grid">
          {/* Applicant Classification */}
          <div className="classification-card">
            <div className="card-header-row">
              <span className="card-icon">👤</span>
              <h4 className="card-title">Applicant Classification</h4>
              <span
                className={`covered-badge ${
                  assessmentResult.applicant_classification.covered_under_section_3_2
                    ? 'badge-sec32'
                    : 'badge-sec7'
                }`}
              >
                {assessmentResult.applicant_classification.covered_under_section_3_2
                  ? 'Section 3(2) Covered'
                  : 'Section 7 Domestic Entity'}
              </span>
            </div>
            <p className="classification-reason">{assessmentResult.applicant_classification.reasoning}</p>
            <div className="detail-meta">
              <span>
                <strong>Category:</strong> {assessmentResult.applicant_classification.statutory_category}
              </span>
              <span>
                <strong>Foreign Control Determined:</strong>{' '}
                {assessmentResult.applicant_classification.foreign_control_determined ? 'Yes' : 'No / Unspecified'}
              </span>
            </div>
          </div>

          {/* Biological Resource Classification */}
          <div className="classification-card">
            <div className="card-header-row">
              <span className="card-icon">🌱</span>
              <h4 className="card-title">Biological Resource Status</h4>
              <span className="resource-status-badge">
                {assessmentResult.resource_classification.is_cultivated
                  ? 'Cultivated (Rule 19)'
                  : assessmentResult.resource_classification.is_ntac_exempt
                  ? 'Section 40 NTAC'
                  : 'Wild / Standard'}
              </span>
            </div>
            <p className="classification-reason">{assessmentResult.resource_classification.reasoning}</p>
            <div className="detail-meta">
              <span>
                <strong>Resource:</strong> {resource.resource_name} ({resource.plant_part})
              </span>
              <span>
                <strong>State:</strong> {resource.source_state || 'Not specified'}
              </span>
            </div>
          </div>
        </div>

        {/* Statutory Pathways */}
        <div className="abs-pathways-section">
          <h3 className="section-heading">
            Identified Statutory Pathways ({assessmentResult.pathways.length})
          </h3>
          <div className="pathways-grid">
            {assessmentResult.pathways.map((pathway, pIdx) => (
              <div key={pIdx} className="pathway-card">
                <div className="pathway-card-header">
                  <div className="pathway-title-group">
                    <span className="pathway-activity-tag">{pathway.activity.replace(/_/g, ' ')}</span>
                    <h4 className="pathway-form-title">
                      {pathway.required_form || 'Prior Approval / Intimation'}
                    </h4>
                  </div>
                  <span
                    className={`authority-pill ${
                      pathway.approval_authority.includes('National')
                        ? 'authority-nba'
                        : 'authority-sbb'
                    }`}
                  >
                    {pathway.approval_authority}
                  </span>
                </div>

                <div className="pathway-provisions">
                  <span className="provision-tag font-mono">
                    {pathway.statutory_section}
                    {pathway.statutory_rule ? ` | ${pathway.statutory_rule}` : ''}
                  </span>
                  <span
                    className={`mandatory-pill ${
                      pathway.is_approval_mandatory ? 'pill-mandatory' : 'pill-exempt'
                    }`}
                  >
                    {pathway.is_approval_mandatory ? 'Approval Mandatory' : 'Potentially Exempt'}
                  </span>
                </div>

                <div className="pathway-timing-box">
                  <span className="timing-icon">⏳</span>
                  <div className="timing-text">
                    <strong>Timing Proviso:</strong> {pathway.timing_proviso}
                  </div>
                </div>

                {pathway.missing_information && pathway.missing_information.length > 0 && (
                  <div className="pathway-missing-info">
                    <strong>Clarification Required:</strong>
                    <ul>
                      {pathway.missing_information.map((item, mIdx) => (
                        <li key={mIdx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Supporting Citations */}
                {pathway.supporting_citations && pathway.supporting_citations.length > 0 && (
                  <div className="pathway-citations">
                    <span className="citations-label">Statutory Provenance Citations:</span>
                    {pathway.supporting_citations.map((cit, cIdx) => (
                      <CitationCard key={cIdx} citation={cit} index={cIdx} />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Exemptions Card */}
        {assessmentResult.exemptions && assessmentResult.exemptions.length > 0 && (
          <div className="abs-exemptions-card">
            <h4 className="card-section-title">Statutory Exemption Analysis (2023 Amendment)</h4>
            <div className="exemptions-list">
              {assessmentResult.exemptions.map((ex, eIdx) => (
                <div key={eIdx} className="exemption-item">
                  <div className="exemption-item-header">
                    <span className="exemption-name">{ex.exemption_name}</span>
                    <span
                      className={`exemption-status ${
                        ex.is_applicable ? 'exemption-active' : 'exemption-inactive'
                      }`}
                    >
                      {ex.is_applicable ? '✓ Applicable' : '✗ Not Applicable'}
                    </span>
                  </div>
                  <p className="exemption-reasoning">{ex.reasoning}</p>
                  <span className="exemption-statute font-mono">{ex.statutory_basis}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Non-Calculation Notice */}
        <div className="abs-non-calc-box">
          <span className="non-calc-icon">ℹ️</span>
          <p className="non-calc-text">
            <strong>Benefit-Sharing Royalty Notice:</strong> {assessmentResult.non_calculation_notice}
          </p>
        </div>

        {/* Legal Disclaimer */}
        <LegalDisclaimer type="abs" customText={assessmentResult.overall_disclaimer} />
      </div>
    );
  }

  // ---------------------------------------------------------------------------
  // RENDER WIZARD STEPS
  // ---------------------------------------------------------------------------
  return (
    <div className="wizard-card">
      <div className="wizard-header">
        <div>
          <h2 className="wizard-title">Access & Benefit-Sharing (ABS) Decision Wizard</h2>
          <p className="wizard-subtitle">
            Determine statutory NBA Forms (I–IV, 7, 8, 9), SBB intimation, and 2023 exemptions under Indian law
          </p>
        </div>
        {onCancel && (
          <button type="button" className="btn-cancel-wizard" onClick={onCancel}>
            ✕ Exit
          </button>
        )}
      </div>

      {/* Step Indicator */}
      <div className="wizard-stepper">
        {STEPS.map((s, idx) => (
          <div
            key={s.id}
            className={`step-item ${idx === currentStep ? 'step-active' : ''} ${
              idx < currentStep ? 'step-completed' : ''
            }`}
          >
            <div className="step-circle">{idx < currentStep ? '✓' : idx + 1}</div>
            <span className="step-label">{s.label}</span>
          </div>
        ))}
      </div>

      {/* Error Message */}
      {errorMessage && <ApiErrorState message={errorMessage} onRetry={() => setErrorMessage(null)} />}

      {isLoading ? (
        <LoadingState
          title="Evaluating ABS Regulatory Pathways..."
          subtitle="Applying Section 3(2) foreign control criteria, Biological Diversity Amendment Act 2023 rules, and SBB intimation pathways..."
        />
      ) : (
        <div className="wizard-step-body">
          {/* STEP 0: APPLICANT INFORMATION */}
          {currentStep === 0 && (
            <div className="form-section">
              <h3 className="section-title">Step 1: Applicant Legal Status & Control Structure</h3>
              <p className="section-desc">
                Under Section 3(2) and Section 7 of the Biological Diversity Act, regulatory pathways diverge
                based on nationality, incorporation, and foreign control under Companies Act 2013 Section 2(27).
              </p>

              <div className="form-group">
                <label className="form-label" htmlFor="applicant-citizenship">
                  Applicant Citizenship / Nationality Category:
                </label>
                <select
                  id="applicant-citizenship"
                  className="form-select"
                  value={applicant.citizenship}
                  onChange={(e) => setApplicant({ ...applicant, citizenship: e.target.value })}
                >
                  {CITIZENSHIP_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="applicant-entity-type">
                  Legal Entity Classification:
                </label>
                <select
                  id="applicant-entity-type"
                  className="form-select"
                  value={applicant.entity_type}
                  onChange={(e) => setApplicant({ ...applicant, entity_type: e.target.value })}
                >
                  {ENTITY_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              {applicant.entity_type === 'INDIAN_ENTITY_WITH_FOREIGN_PARTICIPATION' && (
                <div className="conditional-box">
                  <h4 className="conditional-title">Foreign Control Assessment (Companies Act Section 2(27))</h4>
                  <p className="conditional-sub">
                    Under the 2023 Amendment (Act 10 of 2023), Indian-incorporated entities are covered under Section 3(2)
                    only if controlled by a foreigner within the statutory meaning of Section 2(27) of the Companies Act,
                    2013 (right to appoint majority of directors or control management decisions).
                  </p>

                  <div className="form-group">
                    <label className="form-label" htmlFor="foreign-shareholding-percentage">
                      Foreign Shareholding Percentage (%):
                    </label>
                    <input
                      id="foreign-shareholding-percentage"
                      type="number"
                      min="0"
                      max="100"
                      step="0.1"
                      className="form-input"
                      placeholder="e.g. 26.0 or 51.0"
                      value={applicant.foreign_shareholding_percentage}
                      onChange={(e) =>
                        setApplicant({
                          ...applicant,
                          foreign_shareholding_percentage: e.target.value,
                          has_foreign_shareholding: parseFloat(e.target.value) > 0,
                        })
                      }
                    />
                  </div>

                  <div className="form-group checkbox-group">
                    <label className="checkbox-label">
                      <input
                        type="checkbox"
                        checked={applicant.is_controlled_by_foreigner}
                        onChange={(e) =>
                          setApplicant({ ...applicant, is_controlled_by_foreigner: e.target.checked })
                        }
                      />
                      <span>
                        Does a foreign person or entity exercise management control (right to appoint majority of directors
                        or control policy decisions under Section 2(27))?
                      </span>
                    </label>
                  </div>
                </div>
              )}

              <div className="form-group checkbox-group">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={applicant.is_registered_ayush_practitioner}
                    onChange={(e) =>
                      setApplicant({
                        ...applicant,
                        is_registered_ayush_practitioner: e.target.checked,
                      })
                    }
                  />
                  <span>
                    Applicant is a Registered AYUSH Practitioner / Vaidya practicing indigenous medicine
                    (Exemption under 2023 Amendment Section 7 proviso)
                  </span>
                </label>
              </div>
            </div>
          )}

          {/* STEP 1: BIOLOGICAL RESOURCE */}
          {currentStep === 1 && (
            <div className="form-section">
              <h3 className="section-title">Step 2: Biological Resource & Provenance</h3>
              <p className="section-desc">
                Identify the biological material, plant part, and geographical origin in India.
              </p>

              <div className="form-group">
                <label className="form-label" htmlFor="resource-name">
                  Biological Resource / Botanical Name: <span className="required">*</span>
                </label>
                <input
                  id="resource-name"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Brahmi, Haritaki, Shunthi, Ashwagandha"
                  value={resource.resource_name}
                  onChange={(e) => setResource({ ...resource, resource_name: e.target.value })}
                />
                <span className="field-hint">
                  Tip: Ambiguous classical names like <em>Brahmi</em> or <em>Shankhapushpi</em> will automatically
                  trigger candidate species options for disambiguation.
                </span>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label className="form-label" htmlFor="botanical-name">
                    Botanical Scientific Binomial (if known):
                  </label>
                  <input
                    id="botanical-name"
                    type="text"
                    className="form-input"
                    placeholder="e.g. Bacopa monnieri or Zingiber officinale"
                    value={resource.botanical_name}
                    onChange={(e) => setResource({ ...resource, botanical_name: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="plant-part">
                    Plant Part Used:
                  </label>
                  <input
                    id="plant-part"
                    type="text"
                    className="form-input"
                    placeholder="e.g. Whole plant, Dried rhizome, Fruit"
                    value={resource.plant_part}
                    onChange={(e) => setResource({ ...resource, plant_part: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label className="form-label" htmlFor="source-state">
                    Source State / Territory in India:
                  </label>
                  <input
                    id="source-state"
                    type="text"
                    className="form-input"
                    placeholder="e.g. Kerala, Uttarakhand, Assam"
                    value={resource.source_state}
                    onChange={(e) => setResource({ ...resource, source_state: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="provenance-select">
                    Provenance / Harvest Method:
                  </label>
                  <select
                    id="provenance-select"
                    className="form-select"
                    value={resource.provenance}
                    onChange={(e) => setResource({ ...resource, provenance: e.target.value })}
                  >
                    {PROVENANCE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-group checkbox-group">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={resource.has_certificate_of_origin}
                    onChange={(e) =>
                      setResource({ ...resource, has_certificate_of_origin: e.target.checked })
                    }
                  />
                  <span>
                    Holds a Certificate of Origin (Form 12 under Biological Diversity Rules, 2024 Rule 19) for cultivated
                    medicinal plants
                  </span>
                </label>
              </div>

              <div className="form-group checkbox-group">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={resource.is_ntac_notified}
                    onChange={(e) => setResource({ ...resource, is_ntac_notified: e.target.checked })}
                  />
                  <span>
                    Notified by Central Government as Normally Traded Commodity (NTAC) under Section 40
                  </span>
                </label>
              </div>
            </div>
          )}

          {/* STEP 2: PROPOSED ACTIVITIES */}
          {currentStep === 2 && (
            <div className="form-section">
              <h3 className="section-title">Step 3: Select Proposed Utilization Activities</h3>
              <p className="section-desc">
                Select all activities you intend to conduct. Multiple pathways can apply simultaneously (e.g. filing a patent
                while manufacturing for commercial utilization).
              </p>

              <div className="activities-selector-grid">
                {ACTIVITY_OPTIONS.map((act) => {
                  const isSelected = selectedActivities.includes(act.id);
                  return (
                    <div
                      key={act.id}
                      className={`activity-select-card ${isSelected ? 'activity-selected' : ''}`}
                      onClick={() => handleToggleActivity(act.id)}
                      role="checkbox"
                      aria-checked={isSelected}
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') handleToggleActivity(act.id);
                      }}
                    >
                      <div className="activity-checkbox">{isSelected ? '✓' : ''}</div>
                      <div className="activity-card-text">
                        <h4 className="activity-title">{act.label}</h4>
                        <p className="activity-desc">{act.description}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 3: REVIEW BEFORE SUBMIT */}
          {currentStep === 3 && (
            <div className="form-section">
              <h3 className="section-title">Step 4: Review Assessment Payload</h3>
              <p className="section-desc">
                Verify your parameters before running the deterministic regulatory assessment engine.
              </p>

              <div className="review-table-container">
                <table className="review-table">
                  <tbody>
                    <tr>
                      <th>Applicant Entity</th>
                      <td>
                        {applicant.entity_type} ({applicant.citizenship})
                      </td>
                    </tr>
                    <tr>
                      <th>Foreign Control</th>
                      <td>
                        {applicant.is_controlled_by_foreigner
                          ? `Yes (Section 2(27) Foreign Control declared; ${applicant.foreign_shareholding_percentage || '0'}% equity)`
                          : 'No statutory foreign control declared'}
                      </td>
                    </tr>
                    <tr>
                      <th>AYUSH Practitioner</th>
                      <td>{applicant.is_registered_ayush_practitioner ? 'Yes (Registered)' : 'No'}</td>
                    </tr>
                    <tr>
                      <th>Biological Resource</th>
                      <td>
                        <strong>{resource.resource_name}</strong>
                        {resource.botanical_name ? ` (${resource.botanical_name})` : ''} - Part: {resource.plant_part}
                      </td>
                    </tr>
                    <tr>
                      <th>Provenance & Origin</th>
                      <td>
                        {resource.provenance} from {resource.source_state || 'India'}
                        {resource.has_certificate_of_origin ? ' (Certificate of Origin: Yes)' : ''}
                      </td>
                    </tr>
                    <tr>
                      <th>Selected Activities</th>
                      <td>
                        <div className="review-activities-chips">
                          {selectedActivities.map((id) => (
                            <span key={id} className="review-activity-chip">
                              {id.replace(/_/g, ' ')}
                            </span>
                          ))}
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="review-notice">
                <span className="notice-icon">⚖️</span>
                <span>
                  This wizard provides preliminary statutory pathway recommendations based on public acts and rules.
                  It does not transmit an official application to the NBA or SBB.
                </span>
              </div>
            </div>
          )}

          {/* Navigation Controls */}
          <div className="wizard-actions">
            <button
              type="button"
              className="btn-wizard-nav btn-wizard-prev"
              onClick={handlePrevious}
              disabled={currentStep === 0}
            >
              ⬅ Previous
            </button>
            <button
              type="button"
              className="btn-wizard-nav btn-wizard-next"
              onClick={handleNext}
            >
              {currentStep === STEPS.length - 1 ? 'Evaluate Pathways ➔' : 'Next Step ➔'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

