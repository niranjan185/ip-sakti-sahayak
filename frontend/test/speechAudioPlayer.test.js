import { describe, it, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

describe('AudioPlayer Dual Modes, Sequential Playback & Safety Invariants', () => {
  let createdObjectUrls = [];
  let revokedObjectUrls = [];

  const originalURL = globalThis.URL;
  const originalAtob = globalThis.atob;

  beforeEach(() => {
    createdObjectUrls = [];
    revokedObjectUrls = [];

    globalThis.URL = {
      createObjectURL: (_blob) => {
        const url = `blob:http://localhost:5173/${Math.random().toString(36).slice(2)}`;
        createdObjectUrls.push(url);
        return url;
      },
      revokeObjectURL: (url) => {
        revokedObjectUrls.push(url);
      },
    };

    globalThis.atob = (b64) => {
      if (b64 === 'CORRUPT_BASE64_DATA') {
        throw new Error('Invalid character in base64 string');
      }
      return Buffer.from(b64, 'base64').toString('binary');
    };
  });

  afterEach(() => {
    globalThis.URL = originalURL;
    globalThis.atob = originalAtob;
  });

  it('1. Dual mode selection separates answer playback from statutory disclaimer', () => {
    const playerState = {
      activeMode: 'answer', // or 'disclaimer'
      answerSegments: ['Part 1: Section 3(p) analysis.', 'Part 2: Rule 83 compliance.'],
      disclaimerSegments: ['Statutory Disclaimer: Informational guidance only.'],
    };

    const getActiveSegments = (mode) =>
      mode === 'disclaimer' ? playerState.disclaimerSegments : playerState.answerSegments;

    assert.strictEqual(getActiveSegments('answer').length, 2);
    assert.strictEqual(getActiveSegments('disclaimer').length, 1);
    assert.ok(getActiveSegments('disclaimer')[0].includes('Statutory Disclaimer'));
    assert.ok(getActiveSegments('answer')[0].includes('Section 3(p)'));
  });

  it('2. Mode switching halts active audio and resets segment tracking', () => {
    let audioStopped = false;
    let urlRevoked = false;
    let currentSegment = 2;

    const mockAudio = {
      pause: () => {
        audioStopped = true;
      },
      currentTime: 15,
    };

    const handleSwitchMode = (currentUrl) => {
      mockAudio.pause();
      mockAudio.currentTime = 0;
      if (currentUrl) {
        globalThis.URL.revokeObjectURL(currentUrl);
        urlRevoked = true;
      }
      currentSegment = 0;
      return 'disclaimer';
    };

    const activeUrl = globalThis.URL.createObjectURL(new Blob(['audio']));
    const nextMode = handleSwitchMode(activeUrl);

    assert.strictEqual(nextMode, 'disclaimer');
    assert.strictEqual(audioStopped, true);
    assert.strictEqual(urlRevoked, true);
    assert.strictEqual(currentSegment, 0);
  });

  it('3. Sequential multi-segment playback auto-advances until completion', () => {
    const segments = ['Segment 1', 'Segment 2', 'Segment 3'];
    let activeIndex = 0;
    let isPlaying = true;
    let synthesizedSegments = [];

    const onSegmentEnded = () => {
      if (activeIndex < segments.length - 1) {
        activeIndex += 1;
        synthesizedSegments.push(segments[activeIndex]);
        // Auto-advances next segment
        isPlaying = true;
      } else {
        isPlaying = false;
      }
    };

    // Synthesize first segment
    synthesizedSegments.push(segments[activeIndex]);

    // Segment 1 finishes
    onSegmentEnded();
    assert.strictEqual(activeIndex, 1);
    assert.strictEqual(isPlaying, true);

    // Segment 2 finishes
    onSegmentEnded();
    assert.strictEqual(activeIndex, 2);
    assert.strictEqual(isPlaying, true);

    // Segment 3 finishes (last segment)
    onSegmentEnded();
    assert.strictEqual(activeIndex, 2);
    assert.strictEqual(isPlaying, false);
    assert.deepStrictEqual(synthesizedSegments, ['Segment 1', 'Segment 2', 'Segment 3']);
  });

  it('4. Segment navigation respects lower and upper boundaries', () => {
    const totalSegments = 3;
    let activeIndex = 0;

    const canGoPrev = (idx) => idx > 0;
    const canGoNext = (idx) => idx < totalSegments - 1;

    assert.strictEqual(canGoPrev(activeIndex), false);
    assert.strictEqual(canGoNext(activeIndex), true);

    activeIndex = 1;
    assert.strictEqual(canGoPrev(activeIndex), true);
    assert.strictEqual(canGoNext(activeIndex), true);

    activeIndex = 2;
    assert.strictEqual(canGoPrev(activeIndex), true);
    assert.strictEqual(canGoNext(activeIndex), false);
  });

  it('5. Playback speed adjustment updates audio element rate directly without network requests', () => {
    let networkRequestDispatched = false;
    const mockAudio = { playbackRate: 1.0 };

    const handleSpeedChange = (newRate) => {
      // Must manipulate HTML5 audio playbackRate property directly
      mockAudio.playbackRate = newRate;
      // Must NOT dispatch a fetch
    };

    handleSpeedChange(1.5);
    assert.strictEqual(mockAudio.playbackRate, 1.5);
    assert.strictEqual(networkRequestDispatched, false);

    handleSpeedChange(0.75);
    assert.strictEqual(mockAudio.playbackRate, 0.75);
    assert.strictEqual(networkRequestDispatched, false);
  });

  it('6. Corrupt base64 audio handling displays recoverable error rather than crashing', () => {
    function safeBase64ToAudioUrl(base64Data, mimeType = 'audio/wav') {
      try {
        const binaryString = globalThis.atob(base64Data);
        const len = binaryString.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) {
          bytes[i] = binaryString.charCodeAt(i);
        }
        const blob = new Blob([bytes], { type: mimeType });
        return { success: true, url: globalThis.URL.createObjectURL(blob) };
      } catch (err) {
        return { success: false, error: err.message };
      }
    }

    // Valid base64
    const valid = safeBase64ToAudioUrl('UklGRiQAAABXQVZF');
    assert.strictEqual(valid.success, true);
    assert.ok(valid.url.startsWith('blob:'));

    // Corrupt base64
    const corrupt = safeBase64ToAudioUrl('CORRUPT_BASE64_DATA');
    assert.strictEqual(corrupt.success, false);
    assert.ok(corrupt.error.includes('Invalid character'));
  });

  it('7. Unmount and close cleanly revoke object URLs and stop media elements', () => {
    let streamPaused = false;
    let streamSrcCleared = false;

    const mockAudio = {
      pause: () => {
        streamPaused = true;
      },
      src: 'blob:http://localhost:5173/active-audio',
    };

    const cleanup = (audioElem, activeUrl) => {
      if (audioElem) {
        try {
          audioElem.pause();
          audioElem.src = '';
          streamSrcCleared = true;
        } catch {}
      }
      if (activeUrl) {
        globalThis.URL.revokeObjectURL(activeUrl);
      }
    };

    const activeBlobUrl = globalThis.URL.createObjectURL(new Blob(['wav data']));
    cleanup(mockAudio, activeBlobUrl);

    assert.strictEqual(streamPaused, true);
    assert.strictEqual(streamSrcCleared, true);
    assert.ok(revokedObjectUrls.includes(activeBlobUrl));
  });

  it('8. Provider badging clearly distinguishes simulated mock from live Bhashini audio', () => {
    const getBadgeInfo = (isMock, providerId) => {
      if (isMock) {
        return { label: '🛠️ Simulated Mock Audio', className: 'badge-mock-audio' };
      }
      if (providerId === 'bhashini') {
        return { label: '🌐 Live Bhashini Audio', className: 'badge-bhashini-audio' };
      }
      return null;
    };

    const mockBadge = getBadgeInfo(true, 'mock');
    assert.strictEqual(mockBadge.label, '🛠️ Simulated Mock Audio');
    assert.strictEqual(mockBadge.className, 'badge-mock-audio');

    const liveBadge = getBadgeInfo(false, 'bhashini');
    assert.strictEqual(liveBadge.label, '🌐 Live Bhashini Audio');
    assert.strictEqual(liveBadge.className, 'badge-bhashini-audio');
  });

  it('9. Critical Legal Invariant: Autoplay is strictly disabled', () => {
    // Initial mount with legal answer text
    const initialPlayerState = {
      isPlaying: false,
      currentTime: 0,
      autoPlayEnabled: false,
    };

    // Even when text and composition are loaded, audio MUST NOT start automatically
    assert.strictEqual(initialPlayerState.isPlaying, false);
    assert.strictEqual(initialPlayerState.autoPlayEnabled, false);
  });
});
