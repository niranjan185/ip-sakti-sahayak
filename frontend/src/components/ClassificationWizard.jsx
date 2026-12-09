import React, { useState, useEffect, useCallback } from 'react';
import { fetchDiagnosticQuestions, submitDiagnosticAnswers } from '../api';

export default function ClassificationWizard({ onCompleteDiagnosis, onCancel }) {
  const [questions, setQuestions] = useState([]);
  const [currentStep, setCurrentStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [isLoading, setIsLoading] = useState(true);
  const [isDiagnosing, setIsDiagnosing] = useState(false);
  const [diagnosticResult, setDiagnosticResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  const loadQuestions = useCallback(async (isRetry = false) => {
    if (isRetry) {
      setIsLoading(true);
    }
    setErrorMessage(null);
    try {
      const data = await fetchDiagnosticQuestions();
      if (data && data.questions && data.questions.length > 0) {
        setQuestions(data.questions);
      } else {
        throw new Error('No diagnostic questions were returned by the server.');
      }
    } catch (err) {
      console.error('Failed to load questions:', err);
      setErrorMessage(err.message || 'Unable to connect to diagnostic service.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let ignore = false;
    fetchDiagnosticQuestions()
      .then((data) => {
        if (!ignore) {
          if (data && data.questions && data.questions.length > 0) {
            setQuestions(data.questions);
          } else {
            setErrorMessage('No diagnostic questions were returned by the server.');
          }
          setIsLoading(false);
        }
      })
      .catch((err) => {
        if (!ignore) {
          console.error('Failed to load questions:', err);
          setErrorMessage(err.message || 'Unable to connect to diagnostic service.');
          setIsLoading(false);
        }
      });
    return () => {
      ignore = true;
    };
  }, []);

  const handleSelectOption = (optionId) => {
    const currentQuestion = questions[currentStep];
    if (!currentQuestion) return;

    setAnswers((prev) => ({
      ...prev,
      [currentQuestion.question_id]: optionId,
    }));
  };

  const handleNext = () => {
    if (currentStep < questions.length - 1) {
      setCurrentStep((prev) => prev + 1);
    } else {
      handleDiagnose();
    }
  };

  const handlePrevious = () => {
    if (currentStep > 0) {
      setCurrentStep((prev) => prev - 1);
    }
  };

  const handleDiagnose = async () => {
    setIsDiagnosing(true);
    setErrorMessage(null);
    try {
      const result = await submitDiagnosticAnswers(answers);
      setDiagnosticResult(result);
    } catch (err) {
      console.error('Diagnosis submission failed:', err);
      setErrorMessage(err.message || 'Failed to evaluate formulation answers.');
    } finally {
      setIsDiagnosing(false);
    }
  };

  const handleReset = () => {
    setAnswers({});
    setCurrentStep(0);
    setDiagnosticResult(null);
    setErrorMessage(null);
  };

  const handleRevise = () => {
    setDiagnosticResult(null);
    setErrorMessage(null);
  };

  if (isLoading) {
    return (
      <div className="wizard-card wizard-loading">
        <div className="spinner-large" />
        <p className="wizard-loading-text">Loading Diagnostic Decision Framework...</p>
      </div>
    );
  }

  if (errorMessage && !questions.length) {
    return (
      <div className="wizard-card wizard-error-state">
        <div className="wizard-error-icon">⚠️</div>
        <h3>Diagnostic Service Unavailable</h3>
        <p className="wizard-error-detail">{errorMessage}</p>
        <div className="wizard-actions">
          <button type="button" onClick={loadQuestions} className="btn btn-primary">
            🔄 Retry Loading
          </button>
          <button type="button" onClick={onCancel} className="btn btn-secondary">
            Return to Chat
          </button>
        </div>
      </div>
    );
  }

  // Outcome Screen
  if (diagnosticResult) {
    const { status, primary_category, possible_categories, confidence, explanation, disclaimer } = diagnosticResult;
    const isClassified = status === 'classified' && primary_category;
    const isContradiction = status === 'contradiction';
    const isAmbiguous = status === 'ambiguous';

    const statusBadgeClass = {
      classified: 'badge-classified',
      contradiction: 'badge-contradiction',
      ambiguous: 'badge-ambiguous',
      needs_clarification: 'badge-clarification',
      insufficient_information: 'badge-insufficient',
    }[status] || 'badge-neutral';

    const statusTitle = {
      classified: `Preliminary Classification: ${primary_category?.display_name}`,
      contradiction: 'Statutory Incompatibility / Contradiction Bar',
      ambiguous: 'Ambiguous Formulation: Dual Regulatory Pathway',
      needs_clarification: 'Clarification Required',
      insufficient_information: 'Insufficient Formulation Specifications',
    }[status] || 'Preliminary Assessment';

    return (
      <div className="wizard-card diagnostic-outcome-card">
        <div className="outcome-header">
          <div className="outcome-title-group">
            <span className="outcome-icon">
              {isClassified ? '🌿' : isContradiction ? '🚫' : isAmbiguous ? '⚖️' : '❓'}
            </span>
            <div>
              <span className={`outcome-status-badge ${statusBadgeClass}`}>
                Status: {status.toUpperCase().replace('_', ' ')}
              </span>
              <h2 className="outcome-heading">{statusTitle}</h2>
            </div>
          </div>
          <span className="outcome-confidence-pill">
            Confidence: {confidence}
          </span>
        </div>

        {/* Primary Category Details if Classified */}
        {isClassified && (
          <div className="category-details-box">
            <div className="category-field">
              <span className="category-field-label">Governing Statute / Rules:</span>
              <span className="category-field-value">{primary_category.governing_act}</span>
            </div>
            <div className="category-field">
              <span className="category-field-label">Licensing Authority:</span>
              <span className="category-field-value">{primary_category.licensing_authority}</span>
            </div>
            <div className="category-field">
              <span className="category-field-label">Category Scope:</span>
              <span className="category-field-value">{primary_category.short_description}</span>
            </div>
            {primary_category.evidence_status === 'partially_supported' && (
              <div className="category-notice-box">
                <span className="notice-icon">ℹ️</span>
                <span>
                  <strong>Corpus Gap Note:</strong> This category is recognized in Indian regulations, 
                  but primary subordinate gazette rules are flagged as unindexed/absent gaps in the current corpus.
                </span>
              </div>
            )}
          </div>
        )}

        {/* Ambiguous Candidates */}
        {isAmbiguous && possible_categories?.length > 0 && (
          <div className="ambiguous-candidates-section">
            <p className="ambiguous-instruction">
              Your formulation exhibits characteristics of multiple regulatory categories. 
              Select a category to guide your subsequent legal research:
            </p>
            <div className="candidate-cards-grid">
              {possible_categories.map((cat) => (
                <div key={cat.category_id} className="candidate-card">
                  <h4 className="candidate-card-title">{cat.display_name}</h4>
                  <p className="candidate-card-act">{cat.governing_act}</p>
                  <p className="candidate-card-desc">{cat.short_description}</p>
                  <button
                    type="button"
                    className="btn btn-secondary btn-select-candidate"
                    onClick={() => onCompleteDiagnosis(cat.category_id, cat.display_name)}
                  >
                    Select this Category ➔
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Contradiction Warning */}
        {isContradiction && (
          <div className="contradiction-alert-box">
            <div className="contradiction-icon">⚠️</div>
            <div className="contradiction-content">
              <strong>Statutory Conflict Bar:</strong>
              <p>
                The submitted formulation combines characteristics that contradict Indian drug and food safety statutes.
                For instance, Ayurvedic medicines cannot be administered via injection/parenteral routes under Section 3(h) / Rule 2(eb),
                and food products cannot claim curative disease treatments under FSSAI regulations.
              </p>
            </div>
          </div>
        )}

        {/* Statutory Explanation */}
        <div className="outcome-explanation-box">
          <h4 className="explanation-title">Decision Tree Analysis:</h4>
          <p className="explanation-text">{explanation}</p>
        </div>

        {/* Mandatory Statutory Disclaimer */}
        <div className="outcome-disclaimer-box">
          <span className="disclaimer-icon">⚠️</span>
          <p className="disclaimer-text">{disclaimer}</p>
        </div>

        {/* Action Controls */}
        <div className="outcome-actions">
          {isClassified && (
            <button
              type="button"
              className="btn btn-primary btn-action-continue"
              onClick={() => onCompleteDiagnosis(primary_category.category_id, primary_category.display_name)}
            >
              🌿 Continue to Legal Guidance with this Category ➔
            </button>
          )}

          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleRevise}
          >
            ✏️ Revise Answers
          </button>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleReset}
          >
            🔄 Start New Classification
          </button>

          <button
            type="button"
            className="btn btn-tertiary"
            onClick={() => onCompleteDiagnosis(null, null)}
          >
            Skip to General Legal Chat
          </button>
        </div>
      </div>
    );
  }

  // Active Questionnaire Screen
  const currentQuestion = questions[currentStep];
  const selectedOptionId = answers[currentQuestion?.question_id];
  const progressPercent = Math.round(((currentStep + 1) / questions.length) * 100);

  return (
    <div className="wizard-card">
      {/* Wizard Header & Progress */}
      <div className="wizard-header">
        <div className="wizard-progress-group">
          <div className="wizard-progress-bar-bg">
            <div className="wizard-progress-bar-fill" style={{ width: `${progressPercent}%` }} />
          </div>
          <span className="wizard-progress-text">
            Question {currentStep + 1} of {questions.length} ({progressPercent}%)
          </span>
        </div>
        <button
          type="button"
          onClick={onCancel}
          className="btn-close-wizard"
          title="Exit Classification"
        >
          ✕
        </button>
      </div>

      {/* Question Details */}
      <div className="wizard-question-body">
        <h3 className="wizard-question-prompt">{currentQuestion.prompt}</h3>
        {currentQuestion.help_text && (
          <p className="wizard-question-help">{currentQuestion.help_text}</p>
        )}

        {/* Options List */}
        <div className="wizard-options-list">
          {currentQuestion.options.map((option) => {
            const isSelected = selectedOptionId === option.option_id;
            const isUnsure = option.option_id === 'unsure';

            return (
              <label
                key={option.option_id}
                className={`wizard-option-item ${isSelected ? 'is-selected' : ''} ${isUnsure ? 'is-unsure' : ''}`}
              >
                <input
                  type="radio"
                  name={currentQuestion.question_id}
                  value={option.option_id}
                  checked={isSelected}
                  onChange={() => handleSelectOption(option.option_id)}
                  className="wizard-radio-input"
                />
                <div className="wizard-option-content">
                  <div className="wizard-option-label-row">
                    <span className="wizard-option-label">{option.label}</span>
                    {isUnsure && <span className="badge-unsure-tag">Fallback</span>}
                  </div>
                  {option.description && (
                    <p className="wizard-option-desc">{option.description}</p>
                  )}
                </div>
              </label>
            );
          })}
        </div>
      </div>

      {/* Navigation Buttons */}
      <div className="wizard-footer">
        <div className="wizard-footer-left">
          {currentStep > 0 && (
            <button
              type="button"
              onClick={handlePrevious}
              disabled={isDiagnosing}
              className="btn btn-secondary"
            >
              ⬅ Previous
            </button>
          )}
          <button
            type="button"
            onClick={handleReset}
            disabled={isDiagnosing}
            className="btn btn-tertiary"
          >
            Reset
          </button>
        </div>

        <div className="wizard-footer-right">
          <button
            type="button"
            onClick={handleNext}
            disabled={!selectedOptionId || isDiagnosing}
            className="btn btn-primary"
          >
            {isDiagnosing ? (
              <span>Evaluating...</span>
            ) : currentStep === questions.length - 1 ? (
              <span>Diagnose Formulation ➔</span>
            ) : (
              <span>Next Question ➔</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
