import { describe, it, after } from 'node:test';
import assert from 'node:assert/strict';
import {
  fetchSpeechCapabilities,
  transcribeAudio,
  synthesizeSpeech,
  fetchSpokenDisclaimer,
  composeSpokenAnswer,
  setAuthTokens,
} from '../src/api.js';

describe('Speech API Client Service', () => {
  const originalFetch = globalThis.fetch;
  const originalLocalStorage = globalThis.localStorage;

  // Mock localStorage
  const storage = new Map();
  globalThis.localStorage = {
    getItem: (k) => storage.get(k) || null,
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  };

  after(() => {
    globalThis.fetch = originalFetch;
    globalThis.localStorage = originalLocalStorage;
  });

  it('fetchSpeechCapabilities requests /api/v1/speech/capabilities', async () => {
    let capturedUrl = '';

    globalThis.fetch = async (url) => {
      capturedUrl = url;
      return {
        ok: true,
        json: async () => ({
          speech_enabled: true,
          configured_provider: 'bhashini',
          languages: { en: { stt_supported: true, tts_supported: true } },
        }),
      };
    };

    const caps = await fetchSpeechCapabilities();
    assert.ok(capturedUrl.includes('/api/v1/speech/capabilities'));
    assert.strictEqual(caps.speech_enabled, true);
  });

  it('transcribeAudio constructs FormData without manual Content-Type header', async () => {
    let capturedHeaders = null;
    let capturedBody = null;

    setAuthTokens('test-jwt-token-xyz', null);

    globalThis.fetch = async (url, opts) => {
      capturedHeaders = opts?.headers;
      capturedBody = opts?.body;
      return {
        ok: true,
        json: async () => ({
          transcript: 'Ayurvedic patent exclusion under Section 3(p)',
          language: 'en',
          provider_id: 'bhashini',
          confidence: 0.94,
          is_mock: false,
        }),
      };
    };

    const mockBlob = new Blob(['mock audio binary bytes'], { type: 'audio/webm' });
    const res = await transcribeAudio(mockBlob, 'en', { domainBias: 'legal_ayurveda' });

    assert.strictEqual(res.transcript, 'Ayurvedic patent exclusion under Section 3(p)');
    assert.strictEqual(res.confidence, 0.94);

    // CRITICAL: Content-Type must NOT be manually set so browser adds multipart boundary
    assert.strictEqual(capturedHeaders['Content-Type'], undefined, 'Must not set manual Content-Type on FormData');
    assert.strictEqual(capturedHeaders['Authorization'], 'Bearer test-jwt-token-xyz');
    assert.ok(capturedBody instanceof FormData);
    assert.strictEqual(capturedBody.get('language'), 'en');
  });

  it('transcribeAudio handles 401 unauthenticated error cleanly', async () => {
    globalThis.fetch = async () => ({
      ok: false,
      status: 401,
      json: async () => ({ detail: 'Not authenticated' }),
    });

    const mockBlob = new Blob(['bytes'], { type: 'audio/wav' });
    await assert.rejects(
      async () => {
        await transcribeAudio(mockBlob, 'hi');
      },
      /Authentication required for speech transcription/
    );
  });

  it('transcribeAudio handles 422 unsupported language error cleanly', async () => {
    globalThis.fetch = async () => ({
      ok: false,
      status: 422,
      json: async () => ({ detail: "Invalid or unsupported language code 'zz'." }),
    });

    const mockBlob = new Blob(['bytes'], { type: 'audio/wav' });
    await assert.rejects(
      async () => {
        await transcribeAudio(mockBlob, 'zz');
      },
      /Language 'zz' is not supported for transcription/
    );
  });

  it('synthesizeSpeech posts JSON with Authorization header and bounds options', async () => {
    let capturedHeaders = null;
    let capturedBody = null;

    setAuthTokens('valid-token-123', null);

    globalThis.fetch = async (url, opts) => {
      capturedHeaders = opts?.headers;
      capturedBody = JSON.parse(opts?.body);
      return {
        ok: true,
        json: async () => ({
          audio_base64: 'UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=',
          mime_type: 'audio/wav',
          provider_id: 'bhashini',
          is_mock: false,
        }),
      };
    };

    const res = await synthesizeSpeech('धारा 3(पी) के तहत पारंपरिक ज्ञान पेटेंट योग्य नहीं है।', 'hi', {
      voiceGender: 'female',
      speed: 1.0,
    });

    assert.ok(res.audio_base64);
    assert.strictEqual(capturedHeaders['Content-Type'], 'application/json');
    assert.strictEqual(capturedHeaders['Authorization'], 'Bearer valid-token-123');
    assert.strictEqual(capturedBody.language, 'hi');
    assert.strictEqual(capturedBody.voice_gender, 'female');
    assert.strictEqual(capturedBody.speed, 1.0);
  });

  it('synthesizeSpeech protects against unsupported options by clamping speed and falling back gender', async () => {
    let capturedBody = null;

    globalThis.fetch = async (url, opts) => {
      capturedBody = JSON.parse(opts?.body);
      return {
        ok: true,
        json: async () => ({
          audio_base64: 'UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=',
          mime_type: 'audio/wav',
          provider_id: 'mock',
          is_mock: true,
        }),
      };
    };

    // Test with out-of-bounds speed (3.5 > 2.0) and unsupported voice gender ('robot')
    await synthesizeSpeech('Test synthesis', 'en', {
      voiceGender: 'robot',
      speed: 3.5,
    });

    assert.strictEqual(capturedBody.voice_gender, 'female', 'Unsupported voice gender must safely fall back to female');
    assert.strictEqual(capturedBody.speed, 2.0, 'Speed > 2.0 must be clamped to 2.0');

    // Test with speed below minimum (0.1 < 0.5)
    await synthesizeSpeech('Test synthesis low speed', 'en', {
      speed: 0.1,
    });
    assert.strictEqual(capturedBody.speed, 0.5, 'Speed < 0.5 must be clamped to 0.5');
  });

  it('fetchSpokenDisclaimer requests /api/v1/speech/disclaimer?language=...', async () => {
    let capturedUrl = '';
    let capturedHeaders = null;

    setAuthTokens('valid-token-disc', null);

    globalThis.fetch = async (url, opts) => {
      capturedUrl = url;
      capturedHeaders = opts?.headers;
      return {
        ok: true,
        json: async () => ({
          language: 'hi',
          disclaimer_text: 'वैधानिक अस्वीकरण: आईपी-शक्ति सहायक केवल सूचनात्मक उद्देश्यों के लिए है।',
          review_status: 'indic_machine_assisted_legal_draft_pending_formal_human_advocate_review',
          human_reviewed: false,
          semantic_points: ['informational_research_assistance', 'non_substitute_for_qualified_advice'],
        }),
      };
    };

    const res = await fetchSpokenDisclaimer('hi');
    assert.ok(capturedUrl.includes('/api/v1/speech/disclaimer?language=hi'));
    assert.strictEqual(capturedHeaders['Authorization'], 'Bearer valid-token-disc');
    assert.strictEqual(res.language, 'hi');
    assert.strictEqual(res.human_reviewed, false);
    assert.ok(res.disclaimer_text.includes('वैधानिक अस्वीकरण'));
  });

  it('composeSpokenAnswer posts JSON to /api/v1/speech/compose', async () => {
    let capturedUrl = '';
    let capturedBody = null;

    globalThis.fetch = async (url, opts) => {
      capturedUrl = url;
      capturedBody = JSON.parse(opts?.body);
      return {
        ok: true,
        json: async () => ({
          language: 'te',
          speech_text: 'పూర్తి వివరణ',
          segments: ['సెక్షన్ 3(p) ప్రకారం సంప్రదాయ విజ్ఞానం పేటెంట్ కాదు.'],
          disclaimer_text: 'చట్టపరమైన నిరాకరణ...',
          disclaimer_placement: 'separate',
          disclaimer_segments: ['చట్టపరమైన నిరాకరణ...'],
          transitions_included: true,
          segment_count: 1,
          total_characters: 55,
        }),
      };
    };

    const res = await composeSpokenAnswer('### Heading\nSection 3(p) content', 'te', {
      disclaimerPlacement: 'separate',
      maxSegmentChars: 1000,
    });

    assert.ok(capturedUrl.includes('/api/v1/speech/compose'));
    assert.strictEqual(capturedBody.language, 'te');
    assert.strictEqual(capturedBody.disclaimer_placement, 'separate');
    assert.strictEqual(capturedBody.max_segment_chars, 1000);
    assert.strictEqual(res.segment_count, 1);
    assert.ok(res.segments.length > 0);
  });

  it('composeSpokenAnswer rejects empty text', async () => {
    await assert.rejects(
      async () => {
        await composeSpokenAnswer('   ', 'en');
      },
      /Text to compose cannot be empty/
    );
  });
});
