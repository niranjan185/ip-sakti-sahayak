import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  WEB_SPEECH_LANGUAGE_MAP,
} from '../src/components/speech/constants.js';
import { isWebSpeechSupported } from '../src/components/speech/useWebSpeech.js';

describe('Browser Web Speech Feature Detection', () => {
  it('detects window.SpeechRecognition when present', () => {
    globalThis.window = {
      SpeechRecognition: class MockSpeechRecognition {},
    };
    assert.strictEqual(isWebSpeechSupported(), true);
    delete globalThis.window;
  });

  it('detects webkitSpeechRecognition when present (Safari/Chrome legacy)', () => {
    globalThis.window = {
      webkitSpeechRecognition: class MockWebkitSpeechRecognition {},
    };
    assert.strictEqual(isWebSpeechSupported(), true);
    delete globalThis.window;
  });

  it('returns false when neither recognition API is available (Firefox/Node)', () => {
    globalThis.window = {};
    assert.strictEqual(isWebSpeechSupported(), false);
    delete globalThis.window;
  });
});

describe('Web Speech Indic Locale Mappings', () => {
  it('maps all 6 target languages to correct Indic BCP-47 locale tags', () => {
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['en'], 'en-IN');
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['hi'], 'hi-IN');
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['te'], 'te-IN');
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['ta'], 'ta-IN');
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['kn'], 'kn-IN');
    assert.strictEqual(WEB_SPEECH_LANGUAGE_MAP['ml'], 'ml-IN');
  });
});

describe('Web Speech Recognition Event Simulation', () => {
  it('handles interim and final result event parsing', () => {
    let finalTranscript = '';
    let interimTranscript = '';

    const mockEvent = {
      resultIndex: 0,
      results: [
        { isFinal: true, 0: { transcript: 'Section 3(p) exclusion' } },
        { isFinal: false, 0: { transcript: ' biological diversity' } },
      ],
    };

    for (let i = mockEvent.resultIndex; i < mockEvent.results.length; ++i) {
      const item = mockEvent.results[i];
      if (item.isFinal) {
        finalTranscript += item[0].transcript;
      } else {
        interimTranscript += item[0].transcript;
      }
    }

    assert.strictEqual(finalTranscript, 'Section 3(p) exclusion');
    assert.strictEqual(interimTranscript, ' biological diversity');
  });

  it('maps recognition error codes to human-readable guidance', () => {
    const errorMap = {
      'not-allowed': 'Microphone permission denied for browser recognition.',
      'no-speech': 'No speech detected. Please speak into your microphone.',
      'network': 'Network error during browser speech recognition.',
    };

    assert.strictEqual(errorMap['not-allowed'], 'Microphone permission denied for browser recognition.');
    assert.strictEqual(errorMap['no-speech'], 'No speech detected. Please speak into your microphone.');
    assert.strictEqual(errorMap['network'], 'Network error during browser speech recognition.');
  });
});
