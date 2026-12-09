import React from 'react';

const STATUS_CONFIG = {
  IDLE: {
    icon: '🎙️',
    label: 'Ready to Record',
    description: 'Select your preferred language and press Start Recording.',
    badgeClass: 'status-idle',
  },
  REQUESTING_PERMISSION: {
    icon: '🔐',
    label: 'Requesting Permission',
    description: 'Please grant microphone access in your browser prompt.',
    badgeClass: 'status-permission',
  },
  READY: {
    icon: '✅',
    label: 'Microphone Active',
    description: 'Microphone is connected and ready.',
    badgeClass: 'status-ready',
  },
  RECORDING: {
    icon: '🔴',
    label: 'Recording in Progress',
    description: 'Listening and capturing audio. Speak clearly.',
    badgeClass: 'status-recording',
  },
  PAUSED: {
    icon: '⏸️',
    label: 'Recording Paused',
    description: 'Audio capture is paused. Press Resume to continue.',
    badgeClass: 'status-paused',
  },
  PROCESSING: {
    icon: '⏳',
    label: 'Transcribing Audio',
    description: 'Transcribing audio into text...',
    badgeClass: 'status-processing',
  },
  TRANSCRIPT_READY: {
    icon: '📝',
    label: 'Transcript Ready',
    description: 'Review and edit the recognized text before using.',
    badgeClass: 'status-success',
  },
  ERROR: {
    icon: '⚠️',
    label: 'Error Occurred',
    description: 'An issue occurred during recording or transcription.',
    badgeClass: 'status-error',
  },
  CANCELLED: {
    icon: '✖️',
    label: 'Cancelled',
    description: 'Recording session was discarded.',
    badgeClass: 'status-cancelled',
  },
};

export default function SpeechStatus({ status = 'IDLE', customMessage = null }) {
  const current = STATUS_CONFIG[status] || STATUS_CONFIG.IDLE;

  return (
    <div className={`speech-status-banner ${current.badgeClass}`} role="status" aria-live="polite">
      <span className="speech-status-icon" aria-hidden="true">{current.icon}</span>
      <div className="speech-status-text-group">
        <span className="speech-status-label">{current.label}</span>
        <span className="speech-status-desc">{customMessage || current.description}</span>
      </div>
    </div>
  );
}
