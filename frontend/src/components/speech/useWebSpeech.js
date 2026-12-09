import { useState, useRef, useEffect, useCallback } from 'react';
import { WEB_SPEECH_LANGUAGE_MAP } from './constants.js';

/**
 * Check if the browser supports SpeechRecognition or webkitSpeechRecognition.
 */
export function isWebSpeechSupported() {
  if (typeof window === 'undefined') return false;
  return !!(window.SpeechRecognition || window.webkitSpeechRecognition);
}

/**
 * Custom hook encapsulating browser-native Web Speech recognition.
 */
export function useWebSpeech({ language = 'en', onResult, onError, onEnd } = {}) {
  const [isListening, setIsListening] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState('');
  const [finalTranscript, setFinalTranscript] = useState('');
  const [error, setError] = useState(null);

  const recognitionRef = useRef(null);
  const isExplicitStopRef = useRef(false);

  // Clean up recognition instance
  const cleanup = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        recognitionRef.current.abort();
      } catch {
        // Ignore abort errors
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
  }, []);

  useEffect(() => {
    return () => {
      cleanup();
    };
  }, [cleanup]);

  /**
   * Start Web Speech recognition in requested language.
   */
  const startListening = useCallback((targetLanguage = language) => {
    cleanup();
    setError(null);
    setInterimTranscript('');
    isExplicitStopRef.current = false;

    if (typeof window === 'undefined') return false;
    const SpeechRecognitionClass = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognitionClass) {
      const msg = 'Browser Web Speech recognition is not supported in this browser.';
      setError(msg);
      if (onError) onError(msg);
      return false;
    }

    try {
      const recognition = new SpeechRecognitionClass();
      recognitionRef.current = recognition;

      const langCode = (targetLanguage || 'en').toLowerCase();
      recognition.lang = WEB_SPEECH_LANGUAGE_MAP[langCode] || 'en-IN';
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => {
        setIsListening(true);
      };

      recognition.onresult = (event) => {
        let currentInterim = '';
        let currentFinal = '';

        for (let i = event.resultIndex; i < event.results.length; ++i) {
          const item = event.results[i];
          if (item.isFinal) {
            currentFinal += item[0].transcript;
          } else {
            currentInterim += item[0].transcript;
          }
        }

        if (currentFinal) {
          setFinalTranscript((prev) => {
            const updated = prev ? `${prev} ${currentFinal.trim()}` : currentFinal.trim();
            if (onResult) onResult({ final: updated, interim: currentInterim });
            return updated;
          });
        }

        setInterimTranscript(currentInterim);
      };

      recognition.onerror = (event) => {
        let msg = `Speech recognition error: ${event.error}`;
        if (event.error === 'not-allowed') {
          msg = 'Microphone permission denied for browser recognition.';
        } else if (event.error === 'no-speech') {
          msg = 'No speech detected. Please speak into your microphone.';
        } else if (event.error === 'network') {
          msg = 'Network error during browser speech recognition.';
        } else if (event.error === 'aborted') {
          msg = null; // Normal user cancellation
        }

        if (msg) {
          setError(msg);
          if (onError) onError(msg);
        }
      };

      recognition.onend = () => {
        setIsListening(false);
        if (onEnd && !isExplicitStopRef.current) {
          onEnd();
        }
      };

      recognition.start();
      return true;
    } catch (err) {
      const msg = `Failed to start browser recognition: ${err.message}`;
      setError(msg);
      if (onError) onError(msg);
      setIsListening(false);
      return false;
    }
  }, [language, cleanup, onError, onResult, onEnd]);

  /**
   * Stop Web Speech recognition cleanly.
   */
  const stopListening = useCallback(() => {
    isExplicitStopRef.current = true;
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Ignore stop error
      }
    }
    setIsListening(false);
  }, []);

  /**
   * Abort Web Speech recognition and discard interim transcript.
   */
  const resetListening = useCallback(() => {
    cleanup();
    setInterimTranscript('');
    setFinalTranscript('');
    setError(null);
  }, [cleanup]);

  return {
    isSupported: isWebSpeechSupported(),
    isListening,
    interimTranscript,
    finalTranscript,
    setFinalTranscript,
    error,
    setError,
    startListening,
    stopListening,
    resetListening,
  };
}
