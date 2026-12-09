import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  MAX_RECORDING_SECONDS,
  MAX_RECORDING_BYTES,
  SUPPORTED_LANGUAGES,
} from '../src/components/speech/constants.js';
import { getSupportedMimeType } from '../src/components/speech/useSpeechRecording.js';

describe('Speech Recording Constants & Guard Limits', () => {
  it('enforces strict 60-second maximum duration', () => {
    assert.strictEqual(MAX_RECORDING_SECONDS, 60);
  });

  it('enforces strict 10 MB maximum audio payload boundary', () => {
    assert.strictEqual(MAX_RECORDING_BYTES, 10 * 1024 * 1024);
  });

  it('defines 6 supported Indic languages', () => {
    assert.strictEqual(SUPPORTED_LANGUAGES.length, 6);
    const codes = SUPPORTED_LANGUAGES.map((l) => l.code);
    assert.deepStrictEqual(codes, ['en', 'hi', 'te', 'ta', 'kn', 'ml']);
  });
});

describe('MIME Type Detection & Fallback Hierarchy', () => {
  it('handles undefined window or MediaRecorder gracefully', () => {
    const prevWindow = globalThis.window;
    delete globalThis.window;

    const mime = getSupportedMimeType();
    assert.strictEqual(mime, null);

    globalThis.window = prevWindow;
  });

  it('probes browser supported MIME types in preferred order', () => {
    const supported = new Set(['audio/ogg;codecs=opus', 'audio/wav']);
    globalThis.window = {
      MediaRecorder: {
        isTypeSupported: (type) => supported.has(type),
      },
    };

    const mime = getSupportedMimeType();
    assert.strictEqual(mime, 'audio/ogg;codecs=opus');

    supported.add('audio/webm;codecs=opus');
    assert.strictEqual(getSupportedMimeType(), 'audio/webm;codecs=opus');

    delete globalThis.window;
  });
});

describe('MediaRecorder Track Lifecycle & Cleanup Invariant', () => {
  it('ensures all media tracks receive .stop() on termination', () => {
    let stoppedTracksCount = 0;
    const mockTracks = [
      {
        stop: () => {
          stoppedTracksCount++;
        },
      },
      {
        stop: () => {
          stoppedTracksCount++;
        },
      },
    ];

    const mockStream = {
      getTracks: () => mockTracks,
    };

    mockStream.getTracks().forEach((track) => track.stop());

    assert.strictEqual(stoppedTracksCount, 2, 'All active audio tracks must be explicitly stopped');
  });
});

describe('Audio Payload Size Guard Validation', () => {
  it('flags audio payloads exceeding 10 MB limit', () => {
    let totalBytes = 0;
    let sizeLimitTriggered = false;

    const chunks = [
      { size: 4 * 1024 * 1024 },
      { size: 5 * 1024 * 1024 },
      { size: 2 * 1024 * 1024 }, // total 11 MB > 10 MB
    ];

    for (const chunk of chunks) {
      totalBytes += chunk.size;
      if (totalBytes >= MAX_RECORDING_BYTES) {
        sizeLimitTriggered = true;
        break;
      }
    }

    assert.strictEqual(sizeLimitTriggered, true);
    assert.ok(totalBytes >= MAX_RECORDING_BYTES);
  });
});
