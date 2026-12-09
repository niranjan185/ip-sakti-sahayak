import React, { useState, useEffect, useRef, useCallback } from 'react';
import { fetchSpeechCapabilities, transcribeAudio } from '../../api';
import { useSpeechRecording } from './useSpeechRecording';
import { useWebSpeech, isWebSpeechSupported } from './useWebSpeech';
import SpeechLanguageSelector from './SpeechLanguageSelector';
import SpeechProviderSelector from './SpeechProviderSelector';
import RecordingTimer from './RecordingTimer';
import WaveformVisualizer from './WaveformVisualizer';
import RecordingControls from './RecordingControls';
import SpeechStatus from './SpeechStatus';
import TranscriptPreview from './TranscriptPreview';

export default function VoiceRecordingModal({
  isOpen,
  onClose,
  onAcceptTranscript,
  existingText = '',
  initialLanguage = 'en',
}) {
  const [selectedLanguage, setSelectedLanguage] = useState(initialLanguage);
  const [selectedProvider, setSelectedProvider] = useState('bhashini');
  const [capabilities, setCapabilities] = useState(null);
  const [isLoadingCapabilities, setIsLoadingCapabilities] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const [transcriptResult, setTranscriptResult] = useState(null);
  const [isProcessingBackend, setIsProcessingBackend] = useState(false);

  const abortControllerRef = useRef(null);
  const modalRef = useRef(null);

  // Auto-stop handler when time or size limit is reached
  const handleAutoStop = useCallback((reason) => {
    if (reason === 'TIME_LIMIT') {
      setErrorMessage('Maximum recording limit of 60 seconds reached. Finalizing audio...');
    } else if (reason === 'SIZE_LIMIT') {
      setErrorMessage('Maximum audio size limit of 10 MB reached. Finalizing audio...');
    }
  }, []);

  const recording = useSpeechRecording({ onAutoStop: handleAutoStop });
  const webSpeech = useWebSpeech({ language: selectedLanguage });

  // Load backend speech capabilities on mount / open
  useEffect(() => {
    if (isOpen) {
      let isSubscribed = true;
      setIsLoadingCapabilities(true);
      fetchSpeechCapabilities()
        .then((data) => {
          if (isSubscribed) {
            setCapabilities(data);
            // Default to webspeech only if bhashini is disabled
            if (data?.speech_enabled === false && isWebSpeechSupported()) {
              setSelectedProvider('webspeech');
            }
          }
        })
        .catch(() => {
          // Fall back gracefully to webspeech if backend is unreachable
          if (isSubscribed && isWebSpeechSupported()) {
            setSelectedProvider('webspeech');
          }
        })
        .finally(() => {
          if (isSubscribed) setIsLoadingCapabilities(false);
        });

      return () => {
        isSubscribed = false;
      };
    }
  }, [isOpen]);

  // Sync initial language
  useEffect(() => {
    if (initialLanguage) {
      setSelectedLanguage(initialLanguage);
    }
  }, [initialLanguage]);

  // Cleanup all audio resources and close
  const handleModalClose = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    recording.discardRecording();
    webSpeech.resetListening();
    setTranscriptResult(null);
    setErrorMessage(null);
    setIsProcessingBackend(false);
    onClose();
  }, [recording, webSpeech, onClose]);

  // Trap focus and handle ESC key
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        handleModalClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, handleModalClose]);

  // Derive high-level status for display
  let currentStatus = 'IDLE';
  if (isProcessingBackend) {
    currentStatus = 'PROCESSING';
  } else if (transcriptResult) {
    currentStatus = 'TRANSCRIPT_READY';
  } else if (errorMessage) {
    currentStatus = 'ERROR';
  } else if (selectedProvider === 'webspeech') {
    if (webSpeech.isListening) currentStatus = 'RECORDING';
    else if (webSpeech.error) currentStatus = 'ERROR';
    else currentStatus = 'READY';
  } else {
    currentStatus = recording.recordingState;
  }

  // When Bhashini audio recording stops and produces an audio Blob, transcribe it
  useEffect(() => {
    if (selectedProvider === 'bhashini' && recording.audioBlob && !transcriptResult && !isProcessingBackend) {
      setIsProcessingBackend(true);
      setErrorMessage(null);
      const controller = new AbortController();
      abortControllerRef.current = controller;

      transcribeAudio(recording.audioBlob, selectedLanguage, {
        enablePunctuation: true,
        domainBias: 'legal_ayurveda',
        signal: controller.signal,
      })
        .then((res) => {
          setTranscriptResult({
            text: res.transcript || '',
            language: res.language || selectedLanguage,
            provider_id: res.provider_id || 'bhashini',
            confidence: res.confidence,
            is_mock: res.is_mock === true,
          });
        })
        .catch((err) => {
          if (err.name !== 'AbortError') {
            setErrorMessage(err.message || 'Speech transcription failed.');
          }
        })
        .finally(() => {
          setIsProcessingBackend(false);
          abortControllerRef.current = null;
        });
    }
  }, [selectedProvider, recording.audioBlob, transcriptResult, isProcessingBackend, selectedLanguage]);

  // Start recording action based on provider
  const handleStart = async () => {
    setErrorMessage(null);
    setTranscriptResult(null);

    if (selectedProvider === 'webspeech') {
      const ok = webSpeech.startListening(selectedLanguage);
      if (!ok && webSpeech.error) {
        setErrorMessage(webSpeech.error);
      }
    } else {
      await recording.startRecording();
    }
  };

  // Pause action
  const handlePause = () => {
    if (selectedProvider === 'bhashini') {
      recording.pauseRecording();
    }
  };

  // Resume action
  const handleResume = () => {
    if (selectedProvider === 'bhashini') {
      recording.resumeRecording();
    }
  };

  // Stop action
  const handleStop = () => {
    if (selectedProvider === 'webspeech') {
      webSpeech.stopListening();
      const text = (webSpeech.finalTranscript + ' ' + webSpeech.interimTranscript).trim();
      if (!text) {
        setErrorMessage('No speech recognized by browser. Please speak clearly and try again.');
        return;
      }
      setTranscriptResult({
        text,
        language: selectedLanguage,
        provider_id: 'Browser Web Speech API',
        confidence: null,
        is_mock: false,
      });
    } else {
      recording.stopRecording();
    }
  };

  // Discard action
  const handleDiscard = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    recording.discardRecording();
    webSpeech.resetListening();
    setTranscriptResult(null);
    setErrorMessage(null);
    setIsProcessingBackend(false);
  };

  // Final confirmation: apply text to chat inquiry draft
  const handleAccept = (text, mode) => {
    // CRITICAL LEGAL INVARIANT:
    // This passes the reviewed text to populate the chat input box.
    // It NEVER automatically submits or executes a legal query!
    onAcceptTranscript(text, mode);
    handleModalClose();
  };

  if (!isOpen) return null;

  return (
    <div
      className="modal-backdrop speech-modal-backdrop"
      onClick={handleModalClose}
      role="presentation"
    >
      <div
        className="modal-card speech-modal-card"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="speech-modal-title"
        ref={modalRef}
      >
        {/* Header */}
        <div className="speech-modal-header">
          <div className="speech-modal-title-group">
            <span className="speech-modal-icon">🎙️</span>
            <div>
              <h3 id="speech-modal-title" className="speech-modal-title">
                Multilingual Legal Voice Input
              </h3>
              <p className="speech-modal-sub">
                Spoken inquiry transcription for Indian patent and biodiversity legal research
              </p>
            </div>
          </div>
          <button
            type="button"
            className="speech-btn-close"
            onClick={handleModalClose}
            aria-label="Close voice input modal"
          >
            ✕
          </button>
        </div>

        {/* Body */}
        <div className="speech-modal-body">
          {/* Status Banner */}
          <SpeechStatus
            status={currentStatus}
            customMessage={errorMessage || (selectedProvider === 'webspeech' ? webSpeech.error : recording.error)}
          />

          {/* Privacy & Consent Notice */}
          <div className="speech-privacy-callout" role="note">
            <span className="callout-icon">🛡️</span>
            <div className="callout-content">
              <strong>Voice Privacy Guard:</strong>
              <span>
                Microphone audio is processed ephemerally in-memory for transcription. Audio is{' '}
                <strong>never</strong> saved to application storage or local browser databases. Transcription is for
                drafting only and will <strong>never</strong> execute a legal query automatically.
              </span>
            </div>
          </div>

          {/* Configuration Grid (Language & Provider) */}
          {!transcriptResult && (
            <div className="speech-config-grid">
              <SpeechLanguageSelector
                selectedLanguage={selectedLanguage}
                onSelectLanguage={setSelectedLanguage}
                disabled={recording.isRecording || webSpeech.isListening || isProcessingBackend}
                languageSupportMap={capabilities?.languages}
              />

              <SpeechProviderSelector
                selectedProvider={selectedProvider}
                onSelectProvider={setSelectedProvider}
                disabled={recording.isRecording || webSpeech.isListening || isProcessingBackend}
                capabilities={capabilities}
              />
            </div>
          )}

          {/* Active Recording State */}
          {!transcriptResult && (
            <div className="speech-active-session">
              {/* Web Speech Live Transcript Preview */}
              {selectedProvider === 'webspeech' && (webSpeech.isListening || webSpeech.finalTranscript) && (
                <div className="webspeech-live-box" aria-live="polite">
                  <span className="live-box-title">Live Recognition:</span>
                  <p className="live-box-text">
                    <span className="live-final">{webSpeech.finalTranscript}</span>{' '}
                    <span className="live-interim">{webSpeech.interimTranscript}</span>
                  </p>
                </div>
              )}

              {/* Timer & Live Waveform */}
              {selectedProvider === 'bhashini' && (
                <div className="speech-timer-waveform-row">
                  <RecordingTimer
                    duration={recording.duration}
                    isRecording={recording.isRecording}
                  />
                  {recording.isRecording && (
                    <WaveformVisualizer
                      stream={recording.stream}
                      isRecording={recording.isRecording}
                      width={200}
                      height={32}
                    />
                  )}
                </div>
              )}

              {/* Controls */}
              <RecordingControls
                recordingState={currentStatus}
                onStart={handleStart}
                onPause={handlePause}
                onResume={handleResume}
                onStop={handleStop}
                onDiscard={handleDiscard}
                disabled={isLoadingCapabilities || isProcessingBackend}
                provider={selectedProvider}
              />
            </div>
          )}

          {/* Transcript Review Panel */}
          {transcriptResult && (
            <TranscriptPreview
              initialTranscript={transcriptResult.text}
              language={transcriptResult.language}
              providerName={transcriptResult.provider_id}
              confidence={transcriptResult.confidence}
              isMock={transcriptResult.is_mock}
              existingText={existingText}
              onAccept={handleAccept}
              onDiscard={handleDiscard}
            />
          )}
        </div>
      </div>
    </div>
  );
}
