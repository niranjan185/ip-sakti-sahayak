import React from 'react';

export default function RecordingControls({
  recordingState = 'IDLE',
  onStart,
  onPause,
  onResume,
  onStop,
  onDiscard,
  disabled = false,
  provider = 'bhashini',
}) {
  const isRecording = recordingState === 'RECORDING';
  const isPaused = recordingState === 'PAUSED';
  const isProcessing = recordingState === 'PROCESSING';
  const isReady = recordingState === 'READY' || recordingState === 'IDLE';

  return (
    <div className="recording-controls-bar" role="group" aria-label="Audio recording controls">
      {/* Start / Record Button */}
      {isReady && (
        <button
          type="button"
          onClick={onStart}
          disabled={disabled || isProcessing}
          className="btn btn-record-start"
          aria-label="Start recording audio"
        >
          <span className="btn-icon">🎙️</span>
          <span>Start Recording</span>
        </button>
      )}

      {/* Recording in progress */}
      {isRecording && (
        <>
          {provider === 'bhashini' && onPause && (
            <button
              type="button"
              onClick={onPause}
              disabled={disabled || isProcessing}
              className="btn btn-record-pause"
              aria-label="Pause audio recording"
            >
              <span className="btn-icon">⏸️</span>
              <span>Pause</span>
            </button>
          )}

          <button
            type="button"
            onClick={onStop}
            disabled={disabled || isProcessing}
            className="btn btn-record-stop"
            aria-label="Stop recording and prepare transcript"
          >
            <span className="btn-icon">⏹️</span>
            <span>Stop & Finish</span>
          </button>
        </>
      )}

      {/* Paused state */}
      {isPaused && (
        <>
          <button
            type="button"
            onClick={onResume}
            disabled={disabled || isProcessing}
            className="btn btn-record-resume"
            aria-label="Resume audio recording"
          >
            <span className="btn-icon">▶️</span>
            <span>Resume</span>
          </button>

          <button
            type="button"
            onClick={onStop}
            disabled={disabled || isProcessing}
            className="btn btn-record-stop"
            aria-label="Stop recording and prepare transcript"
          >
            <span className="btn-icon">⏹️</span>
            <span>Stop & Finish</span>
          </button>
        </>
      )}

      {/* Discard button */}
      {(isRecording || isPaused || recordingState === 'READY') && (
        <button
          type="button"
          onClick={onDiscard}
          disabled={disabled || isProcessing}
          className="btn btn-record-discard"
          aria-label="Discard recording and reset"
          title="Discard current audio recording"
        >
          <span className="btn-icon">🗑️</span>
          <span>Discard</span>
        </button>
      )}

      {/* Processing indicator */}
      {isProcessing && (
        <div className="processing-indicator" role="status">
          <span className="spinner-small" />
          <span>Processing transcription...</span>
        </div>
      )}
    </div>
  );
}
