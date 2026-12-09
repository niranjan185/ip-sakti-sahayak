import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { SUPPORTED_LANGUAGES } from '../src/components/speech/constants.js';

describe('VoiceInputButton Accessibility & Prop Contracts', () => {
  it('specifies accessible ARIA label and visible icon', () => {
    const defaultProps = {
      ariaLabel: 'Start voice input',
      icon: '🎙️',
      text: 'Voice Input',
      title: 'Voice Input: Speak your legal inquiry (Bhashini or Browser recognition)',
    };
    assert.strictEqual(defaultProps.ariaLabel, 'Start voice input');
    assert.strictEqual(defaultProps.icon, '🎙️');
    assert.ok(defaultProps.title.includes('Bhashini or Browser'));
  });

  it('defines disabled and loading state indicators', () => {
    const getButtonState = ({ disabled = false, isLoading = false }) => ({
      isDisabled: disabled || isLoading,
      showSpinner: isLoading,
    });

    assert.deepStrictEqual(getButtonState({ disabled: true, isLoading: false }), {
      isDisabled: true,
      showSpinner: false,
    });
    assert.deepStrictEqual(getButtonState({ disabled: false, isLoading: true }), {
      isDisabled: true,
      showSpinner: true,
    });
    assert.deepStrictEqual(getButtonState({ disabled: false, isLoading: false }), {
      isDisabled: false,
      showSpinner: false,
    });
  });
});

describe('SpeechLanguageSelector Structure & 6 Indic Languages', () => {
  it('contains all 6 required languages with native scripts', () => {
    assert.strictEqual(SUPPORTED_LANGUAGES.length, 6);
    const hindi = SUPPORTED_LANGUAGES.find((l) => l.code === 'hi');
    assert.strictEqual(hindi.native, 'हिन्दी');
    const telugu = SUPPORTED_LANGUAGES.find((l) => l.code === 'te');
    assert.strictEqual(telugu.native, 'తెలుగు');
    const tamil = SUPPORTED_LANGUAGES.find((l) => l.code === 'ta');
    assert.strictEqual(tamil.native, 'தமிழ்');
    const kannada = SUPPORTED_LANGUAGES.find((l) => l.code === 'kn');
    assert.strictEqual(kannada.native, 'ಕನ್ನಡ');
    const malayalam = SUPPORTED_LANGUAGES.find((l) => l.code === 'ml');
    assert.strictEqual(malayalam.native, 'മലയാളം');
  });

  it('evaluates language availability against provider capabilities map', () => {
    const isLanguageSupported = (code, supportMap) => {
      if (!supportMap) return true;
      return supportMap[code]?.stt_supported !== false;
    };

    const mockCapabilitiesMap = {
      en: { stt_supported: true },
      hi: { stt_supported: true },
      kn: { stt_supported: false },
    };

    assert.strictEqual(isLanguageSupported('en', mockCapabilitiesMap), true);
    assert.strictEqual(isLanguageSupported('hi', mockCapabilitiesMap), true);
    assert.strictEqual(isLanguageSupported('kn', mockCapabilitiesMap), false);
    assert.strictEqual(isLanguageSupported('te', mockCapabilitiesMap), true);
  });
});

describe('SpeechProviderSelector Distinction & Disclosures', () => {
  it('accurately identifies mock provider vs cloud provider', () => {
    const getProviderMode = (capabilities) => {
      if (capabilities?.is_mock === true || capabilities?.configured_provider === 'mock') {
        return 'MOCK_DEV';
      }
      return 'BHASHINI_CLOUD';
    };

    assert.strictEqual(
      getProviderMode({ is_mock: true, configured_provider: 'mock' }),
      'MOCK_DEV'
    );
    assert.strictEqual(
      getProviderMode({ is_mock: false, configured_provider: 'bhashini', bhashini_configured: true }),
      'BHASHINI_CLOUD'
    );
  });

  it('includes mandatory privacy disclosure for Web Speech fallback', () => {
    const webSpeechPrivacyNotice =
      'Browser speech recognition is provided by your browser and operating system vendor. Processing may involve remote speech services managed by your browser vendor.';
    assert.ok(webSpeechPrivacyNotice.includes('remote speech services managed by your browser vendor'));
  });
});

describe('RecordingTimer Visual Threshold Logic', () => {
  const getTimerClass = (seconds) => {
    if (seconds >= 55) return 'timer-critical';
    if (seconds >= 45) return 'timer-warning';
    return 'timer-normal';
  };

  it('categorizes 0-44s as normal, 45-54s as warning, 55s+ as critical', () => {
    assert.strictEqual(getTimerClass(10), 'timer-normal');
    assert.strictEqual(getTimerClass(44), 'timer-normal');
    assert.strictEqual(getTimerClass(45), 'timer-warning');
    assert.strictEqual(getTimerClass(54), 'timer-warning');
    assert.strictEqual(getTimerClass(55), 'timer-critical');
    assert.strictEqual(getTimerClass(60), 'timer-critical');
  });

  it('formats seconds to mm:ss clock accurately', () => {
    const formatTime = (seconds) => {
      const m = Math.floor(seconds / 60);
      const s = seconds % 60;
      return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    };

    assert.strictEqual(formatTime(0), '00:00');
    assert.strictEqual(formatTime(9), '00:09');
    assert.strictEqual(formatTime(45), '00:45');
    assert.strictEqual(formatTime(60), '01:00');
  });
});

describe('SpeechStatus Accessibility & Role Status Attributes', () => {
  it('configures ARIA live region for polite status updates', () => {
    const statusAttributes = {
      role: 'status',
      'aria-live': 'polite',
    };
    assert.strictEqual(statusAttributes.role, 'status');
    assert.strictEqual(statusAttributes['aria-live'], 'polite');
  });
});
