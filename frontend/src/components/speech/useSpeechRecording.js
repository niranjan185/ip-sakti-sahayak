import { useState, useRef, useEffect, useCallback } from 'react';
import { MAX_RECORDING_SECONDS, MAX_RECORDING_BYTES } from './constants.js';

export { MAX_RECORDING_SECONDS, MAX_RECORDING_BYTES };

const PREFERRED_MIME_TYPES = [
  'audio/webm;codecs=opus',
  'audio/webm',
  'audio/ogg;codecs=opus',
  'audio/ogg',
  'audio/mp4',
  'audio/wav',
];

/**
 * Detect the best audio MIME type supported by the current browser.
 */
export function getSupportedMimeType() {
  if (typeof window === 'undefined' || typeof window.MediaRecorder === 'undefined') {
    return null;
  }
  for (const mimeType of PREFERRED_MIME_TYPES) {
    if (window.MediaRecorder.isTypeSupported(mimeType)) {
      return mimeType;
    }
  }
  return ''; // Browser will pick default
}

/**
 * Custom hook to manage MediaRecorder audio capture with 60s limit and 10MB guard.
 */
export function useSpeechRecording({ onAutoStop } = {}) {
  const [recordingState, setRecordingState] = useState('IDLE'); // IDLE | REQUESTING_PERMISSION | READY | RECORDING | PAUSED | PROCESSING | ERROR
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState(null);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioMimeType, setAudioMimeType] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);

  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const timerIntervalRef = useRef(null);
  const totalBytesRef = useRef(0);
  const audioUrlRef = useRef(null);

  // Helper to stop all tracks in media stream to prevent phantom recording indicators
  const stopTracks = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        try {
          track.stop();
        } catch {
          // Ignore track stop errors
        }
      });
      streamRef.current = null;
    }
  }, []);

  const clearTimer = useCallback(() => {
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current);
      timerIntervalRef.current = null;
    }
  }, []);

  const revokeUrl = useCallback(() => {
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
      setAudioUrl(null);
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearTimer();
      stopTracks();
      revokeUrl();
    };
  }, [clearTimer, stopTracks, revokeUrl]);

  /**
   * Request microphone permission and prepare MediaRecorder.
   */
  const requestPermission = useCallback(async () => {
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      const msg = 'Microphone access is not supported by your browser environment.';
      setError(msg);
      setRecordingState('ERROR');
      return false;
    }

    if (typeof window === 'undefined' || !window.MediaRecorder) {
      const msg = 'MediaRecorder audio recording is not supported in this browser.';
      setError(msg);
      setRecordingState('ERROR');
      return false;
    }

    setError(null);
    setRecordingState('REQUESTING_PERMISSION');

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          channelCount: 1,
        },
      });

      streamRef.current = stream;

      // Handle user or system revoking track
      stream.getAudioTracks().forEach((track) => {
        track.onended = () => {
          if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
            try {
              mediaRecorderRef.current.stop();
            } catch {}
          }
        };
      });

      setRecordingState('READY');
      return true;
    } catch (err) {
      stopTracks();
      let msg = 'Failed to access microphone.';
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        msg = 'Microphone access denied. Please allow microphone permissions in your browser settings.';
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        msg = 'No microphone device found on your system.';
      } else if (err.name === 'NotReadableError') {
        msg = 'Microphone is already in use by another application.';
      }
      setError(msg);
      setRecordingState('ERROR');
      return false;
    }
  }, [stopTracks]);

  /**
   * Start recording audio.
   */
  const startRecording = useCallback(async () => {
    setError(null);
    revokeUrl();
    setAudioBlob(null);
    setDuration(0);
    audioChunksRef.current = [];
    totalBytesRef.current = 0;

    let stream = streamRef.current;
    if (!stream || !stream.active) {
      const granted = await requestPermission();
      if (!granted) return;
      stream = streamRef.current;
    }

    try {
      const chosenMime = getSupportedMimeType();
      const options = chosenMime ? { mimeType: chosenMime } : {};
      const recorder = new MediaRecorder(stream, options);
      mediaRecorderRef.current = recorder;
      const effectiveMime = recorder.mimeType || chosenMime || 'audio/webm';
      setAudioMimeType(effectiveMime);

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
          totalBytesRef.current += event.data.size;

          // 10 MB limit enforcement
          if (totalBytesRef.current >= MAX_RECORDING_BYTES) {
            if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
              try {
                mediaRecorderRef.current.stop();
              } catch {}
            }
            setError('Maximum recording size of 10 MB reached. Recording stopped.');
            if (onAutoStop) onAutoStop('SIZE_LIMIT');
          }
        }
      };

      recorder.onerror = (e) => {
        clearTimer();
        stopTracks();
        setError(`Recording error: ${e.error?.message || 'Unknown recording fault'}`);
        setRecordingState('ERROR');
      };

      recorder.onstop = () => {
        clearTimer();
        stopTracks();

        if (audioChunksRef.current.length === 0 || totalBytesRef.current === 0) {
          setError('Empty recording detected. Please speak clearly into the microphone.');
          setRecordingState('IDLE');
          return;
        }

        const blob = new Blob(audioChunksRef.current, { type: effectiveMime });
        setAudioBlob(blob);
        const url = URL.createObjectURL(blob);
        audioUrlRef.current = url;
        setAudioUrl(url);
        setRecordingState('READY');
      };

      // Request data slices every 500ms
      recorder.start(500);
      setRecordingState('RECORDING');

      // 60-second limit enforcement timer
      let elapsed = 0;
      clearTimer();
      timerIntervalRef.current = setInterval(() => {
        elapsed += 1;
        setDuration(elapsed);

        if (elapsed >= MAX_RECORDING_SECONDS) {
          clearTimer();
          if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
            mediaRecorderRef.current.stop();
          }
          if (onAutoStop) onAutoStop('TIME_LIMIT');
        }
      }, 1000);
    } catch (err) {
      clearTimer();
      stopTracks();
      setError(`Failed to start recording: ${err.message}`);
      setRecordingState('ERROR');
    }
  }, [requestPermission, clearTimer, stopTracks, revokeUrl, onAutoStop]);

  /**
   * Pause recording if supported.
   */
  const pauseRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      try {
        mediaRecorderRef.current.pause();
        clearTimer();
        setRecordingState('PAUSED');
      } catch (err) {
        setError(`Failed to pause recording: ${err.message}`);
      }
    }
  }, [clearTimer]);

  /**
   * Resume recording if paused.
   */
  const resumeRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'paused') {
      try {
        mediaRecorderRef.current.resume();
        setRecordingState('RECORDING');

        // Resume timer
        clearTimer();
        timerIntervalRef.current = setInterval(() => {
          setDuration((prev) => {
            const next = prev + 1;
            if (next >= MAX_RECORDING_SECONDS) {
              clearTimer();
              if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
                mediaRecorderRef.current.stop();
              }
              if (onAutoStop) onAutoStop('TIME_LIMIT');
            }
            return next;
          });
        }, 1000);
      } catch (err) {
        setError(`Failed to resume recording: ${err.message}`);
      }
    }
  }, [clearTimer, onAutoStop]);

  /**
   * Stop recording cleanly.
   */
  const stopRecording = useCallback(() => {
    clearTimer();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        mediaRecorderRef.current.stop();
      } catch {
        // Ignore error if already stopped
      }
    }
    stopTracks();
  }, [clearTimer, stopTracks]);

  /**
   * Discard current recording and reset states.
   */
  const discardRecording = useCallback(() => {
    clearTimer();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        mediaRecorderRef.current.stop();
      } catch {}
    }
    stopTracks();
    revokeUrl();
    audioChunksRef.current = [];
    totalBytesRef.current = 0;
    setAudioBlob(null);
    setAudioMimeType(null);
    setDuration(0);
    setError(null);
    setRecordingState('IDLE');
  }, [clearTimer, stopTracks, revokeUrl]);

  return {
    recordingState,
    setRecordingState,
    duration,
    error,
    setError,
    audioBlob,
    audioMimeType,
    audioUrl,
    requestPermission,
    startRecording,
    pauseRecording,
    resumeRecording,
    stopRecording,
    discardRecording,
    stream: streamRef.current,
    isRecording: recordingState === 'RECORDING',
    isPaused: recordingState === 'PAUSED',
    isSupported: typeof window !== 'undefined' && !!(window.MediaRecorder && navigator.mediaDevices?.getUserMedia),
  };
}
