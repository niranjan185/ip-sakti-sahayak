import React, { useState, useRef, useEffect, useCallback } from 'react';
import { synthesizeSpeech, composeSpokenAnswer, fetchSpokenDisclaimer } from '../../api';

/**
 * Convert base64 audio to Blob and Object URL.
 */
function base64ToAudioUrl(base64Data, mimeType = 'audio/wav') {
  try {
    const binaryString = atob(base64Data);
    const len = binaryString.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
      bytes[i] = binaryString.charCodeAt(i);
    }
    const blob = new Blob([bytes], { type: mimeType });
    return URL.createObjectURL(blob);
  } catch (err) {
    throw new Error(`Failed to decode synthesized audio stream: ${err.message}`);
  }
}

const LANGUAGE_LABELS = {
  en: 'English',
  hi: 'Hindi (हिन्दी)',
  te: 'Telugu (తెలుగు)',
  ta: 'Tamil (தமிழ்)',
  kn: 'Kannada (ಕನ್ನಡ)',
  ml: 'Malayalam (മലയാളം)',
};

export default function AudioPlayer({
  text,
  language = 'en',
  domain = 'general',
  initialMode = 'answer',
  onClose,
  className = '',
}) {
  // Mode: 'answer' | 'disclaimer'
  const [activeMode, setActiveMode] = useState(initialMode || 'answer');

  // Composition data
  const [answerSegments, setAnswerSegments] = useState([]);
  const [disclaimerSegments, setDisclaimerSegments] = useState([]);
  const [disclaimerReviewStatus, setDisclaimerReviewStatus] = useState(null);
  const [isComposing, setIsComposing] = useState(true);

  // Playback state
  const [activeSegmentIndex, setActiveSegmentIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [playbackRate, setPlaybackRate] = useState(1.0);
  const [isSynthesizing, setIsSynthesizing] = useState(false);
  const [isMock, setIsMock] = useState(false);
  const [providerId, setProviderId] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);

  const audioRef = useRef(null);
  const audioUrlRef = useRef(null);
  const playbackRateRef = useRef(playbackRate);
  playbackRateRef.current = playbackRate;

  // Revoke object URL helper
  const revokeUrl = useCallback(() => {
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
      setAudioUrl(null);
    }
  }, []);

  // Sync initialMode prop if changed from parent
  useEffect(() => {
    if (initialMode && (initialMode === 'answer' || initialMode === 'disclaimer')) {
      setActiveMode(initialMode);
    }
  }, [initialMode]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      const currentAudio = audioRef.current;
      if (currentAudio) {
        try {
          currentAudio.pause();
          currentAudio.src = '';
        } catch {}
      }
      revokeUrl();
    };
  }, [revokeUrl]);

  // Compose speech text and disclaimer whenever text or language changes
  useEffect(() => {
    let isCancelled = false;
    if (!text || !text.trim()) {
      setIsComposing(false);
      return;
    }

    setIsComposing(true);
    setErrorMessage(null);
    revokeUrl();

    composeSpokenAnswer(text, language, {
      disclaimerPlacement: 'separate',
      includeTransitions: true,
      maxSegmentChars: 1200,
    })
      .then((res) => {
        if (isCancelled) return;
        setAnswerSegments(res.segments && res.segments.length > 0 ? res.segments : [text]);
        setDisclaimerSegments(
          res.disclaimer_segments && res.disclaimer_segments.length > 0
            ? res.disclaimer_segments
            : [res.disclaimer_text || '']
        );
        setDisclaimerReviewStatus(res.disclaimer_review_status || null);
        setIsComposing(false);
      })
      .catch((_err) => {
        if (isCancelled) return;
        // Fallback: local segmentation if compose endpoint is unreachable
        const fallbackSegments = [text.trim().slice(0, 1500)];
        setAnswerSegments(fallbackSegments);

        // Fetch disclaimer directly as fallback (with domain context)
        fetchSpokenDisclaimer(language, { domain })
          .then((discRes) => {
            if (isCancelled) return;
            const fullDisclaimer = discRes.domain_notice
              ? `${discRes.disclaimer_text} ${discRes.domain_notice}`
              : discRes.disclaimer_text;
            setDisclaimerSegments([fullDisclaimer]);
            setDisclaimerReviewStatus({
              human_reviewed: discRes.human_reviewed,
              review_status: discRes.review_status,
              semantic_points: discRes.semantic_points,
              domain: discRes.domain,
            });
            setIsComposing(false);
          })
          .catch(() => {
            if (isCancelled) return;
            setDisclaimerSegments([
              'Legal Disclaimer: IP-SAKTI Sahayak provides informational research assistance and is not a substitute for qualified legal advice.',
            ]);
            setIsComposing(false);
          });
      });

    return () => {
      isCancelled = true;
    };
  }, [text, language, revokeUrl]);

  // Current active segments based on active mode
  const currentSegments = activeMode === 'disclaimer' ? disclaimerSegments : answerSegments;
  const currentSegmentText = currentSegments[activeSegmentIndex] || '';
  const totalSegments = currentSegments.length;

  // Synthesize and play a specific segment
  const synthesizeAndPlaySegment = useCallback(
    async (segmentText, autoPlay = true) => {
      if (!segmentText || !segmentText.trim()) return;

      revokeUrl();
      setIsSynthesizing(true);
      setErrorMessage(null);

      try {
        const res = await synthesizeSpeech(segmentText, language, {
          voiceGender: 'female',
          speed: 1.0,
        });

        if (!res.audio_base64) {
          throw new Error('No audio data received from synthesis service.');
        }

        setIsMock(res.is_mock === true);
        setProviderId(res.provider_id || (res.is_mock ? 'mock' : 'bhashini'));

        const url = base64ToAudioUrl(res.audio_base64, res.mime_type || 'audio/wav');
        audioUrlRef.current = url;
        setAudioUrl(url);
        setIsSynthesizing(false);

        if (audioRef.current) {
          audioRef.current.src = url;
          audioRef.current.playbackRate = playbackRateRef.current;
          if (autoPlay) {
            audioRef.current
              .play()
              .then(() => setIsPlaying(true))
              .catch(() => setIsPlaying(false));
          }
        }
      } catch (err) {
        setIsSynthesizing(false);
        setIsPlaying(false);
        setErrorMessage(err.message || 'Speech synthesis failed.');
      }
    },
    [language, revokeUrl]
  );

  // Switch between Answer and Disclaimer modes
  const handleSwitchMode = (newMode) => {
    if (newMode === activeMode) return;

    if (audioRef.current) {
      try {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      } catch {}
    }
    revokeUrl();
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    setErrorMessage(null);
    setActiveSegmentIndex(0);
    setActiveMode(newMode);
  };

  // Play / Pause toggle
  const handlePlayPause = () => {
    if (!audioRef.current) return;

    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
    } else {
      if (audioUrl) {
        audioRef.current
          .play()
          .then(() => setIsPlaying(true))
          .catch((e) => setErrorMessage(`Playback error: ${e.message}`));
      } else {
        synthesizeAndPlaySegment(currentSegmentText, true);
      }
    }
  };

  // Stop audio
  const handleStop = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      setIsPlaying(false);
      setCurrentTime(0);
    }
  };

  // Previous Segment
  const handlePrevSegment = () => {
    if (activeSegmentIndex > 0) {
      const newIdx = activeSegmentIndex - 1;
      setActiveSegmentIndex(newIdx);
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      revokeUrl();
      setCurrentTime(0);
      synthesizeAndPlaySegment(currentSegments[newIdx], isPlaying);
    }
  };

  // Next Segment
  const handleNextSegment = () => {
    if (activeSegmentIndex < totalSegments - 1) {
      const newIdx = activeSegmentIndex + 1;
      setActiveSegmentIndex(newIdx);
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      revokeUrl();
      setCurrentTime(0);
      synthesizeAndPlaySegment(currentSegments[newIdx], isPlaying);
    }
  };

  // Auto-advance sequential playback on segment end
  const handleEnded = () => {
    if (activeSegmentIndex < totalSegments - 1) {
      const nextIdx = activeSegmentIndex + 1;
      setActiveSegmentIndex(nextIdx);
      setCurrentTime(0);
      synthesizeAndPlaySegment(currentSegments[nextIdx], true);
    } else {
      setIsPlaying(false);
      setCurrentTime(0);
    }
  };

  // Speed selection (purely client-side with robust NaN/Infinity bounds safety)
  const handleSpeedChange = (newRate) => {
    let safeRate = parseFloat(newRate);
    if (isNaN(safeRate) || !isFinite(safeRate) || safeRate <= 0) {
      safeRate = 1.0;
    } else {
      safeRate = Math.min(Math.max(safeRate, 0.5), 2.0);
    }
    setPlaybackRate(safeRate);
    if (audioRef.current) {
      audioRef.current.playbackRate = safeRate;
    }
  };

  const handleTimeUpdate = () => {
    if (audioRef.current) {
      setCurrentTime(audioRef.current.currentTime);
      if (audioRef.current.duration && !isNaN(audioRef.current.duration)) {
        setDuration(audioRef.current.duration);
      }
    }
  };

  const handleRetry = () => {
    synthesizeAndPlaySegment(currentSegmentText, true);
  };

  const formatSeconds = (sec) => {
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const langDisplayName = LANGUAGE_LABELS[language] || language.toUpperCase();

  return (
    <div
      className={`audio-player-card ${className}`}
      role="region"
      aria-label="Spoken legal answer and statutory disclaimer player"
    >
      <audio
        ref={audioRef}
        onTimeUpdate={handleTimeUpdate}
        onEnded={handleEnded}
        onError={() => setErrorMessage('Error playing synthesized audio buffer.')}
      />

      {/* Top Header Row */}
      <div className="audio-player-top">
        <div className="audio-player-info">
          <span className="player-icon" aria-hidden="true">🔊</span>
          <span className="player-label font-semibold">
            Spoken Guidance ({langDisplayName})
          </span>
          {isMock ? (
            <span className="badge badge-mock-audio" title="Generated using offline mock synthesis">
              🛠️ Simulated Mock Audio
            </span>
          ) : providerId === 'bhashini' ? (
            <span className="badge badge-bhashini-audio" title="Synthesized via Bhashini Cloud Service">
              🌐 Live Bhashini Audio
            </span>
          ) : null}
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="btn-player-close"
            aria-label="Close audio player"
          >
            ✕
          </button>
        )}
      </div>

      {/* Playback Mode Selector: Answer vs Legal Disclaimer */}
      <div className="audio-player-mode-row" role="tablist" aria-label="Audio playback mode">
        <button
          type="button"
          role="tab"
          aria-selected={activeMode === 'answer'}
          onClick={() => handleSwitchMode('answer')}
          className={`btn-mode-tab ${activeMode === 'answer' ? 'is-active' : ''}`}
        >
          📖 Spoken Answer {answerSegments.length > 1 ? `(${answerSegments.length} parts)` : ''}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeMode === 'disclaimer'}
          onClick={() => handleSwitchMode('disclaimer')}
          className={`btn-mode-tab btn-mode-disclaimer ${activeMode === 'disclaimer' ? 'is-active' : ''}`}
        >
          🛡️ Legal Disclaimer
        </button>
      </div>

      {/* Notice Banner for Disclaimer Review Status */}
      {activeMode === 'disclaimer' && disclaimerReviewStatus && (
        <div className="player-disclaimer-status-box" role="status">
          {disclaimerReviewStatus.human_reviewed ? (
            <span className="disclaimer-status-text text-green-700">
              ✓ Canonical English Statutory Baseline (Human-Reviewed)
            </span>
          ) : (
            <span className="disclaimer-status-text text-amber-700">
              ⚠️ Indic Spoken Draft (Informational Guidance — Pending Advocate Review)
            </span>
          )}
        </div>
      )}

      {/* Multi-Segment Sequential Navigation Header */}
      {totalSegments > 1 && (
        <div className="player-segment-bar">
          <div className="segment-counter">
            Part {activeSegmentIndex + 1} of {totalSegments}
          </div>
          <div className="segment-nav-controls">
            <button
              type="button"
              onClick={handlePrevSegment}
              disabled={activeSegmentIndex === 0 || isSynthesizing}
              className="btn-segment-nav"
              aria-label="Previous audio part"
            >
              ⏮️ Prev
            </button>
            <div className="segment-indicator-dots" aria-hidden="true">
              {currentSegments.map((_, sIdx) => (
                <span
                  key={sIdx}
                  className={`segment-dot ${sIdx === activeSegmentIndex ? 'is-active' : ''}`}
                />
              ))}
            </div>
            <button
              type="button"
              onClick={handleNextSegment}
              disabled={activeSegmentIndex === totalSegments - 1 || isSynthesizing}
              className="btn-segment-nav"
              aria-label="Next audio part"
            >
              Next ⏭️
            </button>
          </div>
        </div>
      )}

      {/* Loading States */}
      {isComposing && (
        <div className="player-loading-state" role="status">
          <span className="spinner-small" /> Structuring speech text & segments...
        </div>
      )}

      {isSynthesizing && (
        <div className="player-loading-state" role="status">
          <span className="spinner-small" /> Synthesizing audio buffer ({langDisplayName})...
        </div>
      )}

      {/* Error Banner */}
      {errorMessage && (
        <div className="player-error-banner" role="alert">
          <span className="error-icon">⚠️</span> {errorMessage}
          <button type="button" onClick={handleRetry} className="btn-retry-tts">
            Retry
          </button>
        </div>
      )}

      {/* Audio Playback Controls */}
      {!isComposing && !isSynthesizing && !errorMessage && (
        <div className="player-controls-row">
          <button
            type="button"
            onClick={handlePlayPause}
            className="btn-play-pause"
            aria-label={
              isPlaying
                ? `Pause ${activeMode === 'disclaimer' ? 'disclaimer' : 'answer'}`
                : `Play ${activeMode === 'disclaimer' ? 'disclaimer' : 'answer'}`
            }
          >
            {isPlaying ? '⏸️ Pause' : '▶️ Play'}
          </button>

          <button
            type="button"
            onClick={handleStop}
            className="btn-stop-audio"
            aria-label="Stop audio playback"
            title="Stop audio playback"
          >
            ⏹️ Stop
          </button>

          <div className="player-time-display font-mono">
            {formatSeconds(currentTime)} / {formatSeconds(duration || 0)}
          </div>

          <div className="player-speed-selector" role="group" aria-label="Playback speed">
            {[0.75, 1.0, 1.25, 1.5].map((rate) => (
              <button
                key={rate}
                type="button"
                onClick={() => handleSpeedChange(rate)}
                className={`btn-speed-pill ${playbackRate === rate ? 'is-active' : ''}`}
                aria-label={`${rate}x speed`}
              >
                {rate}x
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
