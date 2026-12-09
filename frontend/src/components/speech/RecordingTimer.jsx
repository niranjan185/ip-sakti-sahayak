import React from 'react';
import { MAX_RECORDING_SECONDS } from './constants.js';

/**
 * Format seconds into mm:ss display string.
 */
function formatTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export default function RecordingTimer({ duration = 0, isRecording = false }) {
  const progressPercent = Math.min(100, (duration / MAX_RECORDING_SECONDS) * 100);

  let timerColorClass = 'timer-normal';
  if (duration >= 55) {
    timerColorClass = 'timer-critical';
  } else if (duration >= 45) {
    timerColorClass = 'timer-warning';
  }

  return (
    <div
      className={`recording-timer-container ${timerColorClass}`}
      role="timer"
      aria-label={`Recording duration: ${duration} of ${MAX_RECORDING_SECONDS} seconds`}
    >
      <div className="timer-display-row">
        <div className="timer-live-indicator">
          {isRecording && <span className="recording-pulse-dot" aria-hidden="true" />}
          <span className="timer-text font-mono">
            {formatTime(duration)} <span className="timer-max">/ {formatTime(MAX_RECORDING_SECONDS)}</span>
          </span>
        </div>
        {duration >= 45 && (
          <span className="timer-limit-warning">
            {duration >= 55 ? 'Auto-stopping at 60s limit...' : 'Nearing 60s duration limit'}
          </span>
        )}
      </div>

      <div className="timer-progress-track" aria-hidden="true">
        <div
          className="timer-progress-bar"
          style={{ width: `${progressPercent}%` }}
        />
      </div>
    </div>
  );
}
