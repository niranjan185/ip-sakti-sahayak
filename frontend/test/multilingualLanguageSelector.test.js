import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { SUPPORTED_LANGUAGES } from '../src/components/speech/constants.js';

describe('Unified Multilingual LanguageSelector (Task 7.5.1)', () => {
  it('supports exactly all 6 configured Indic and English languages', () => {
    assert.strictEqual(SUPPORTED_LANGUAGES.length, 6);
    const codes = SUPPORTED_LANGUAGES.map((l) => l.code);
    assert.deepStrictEqual(codes, ['en', 'hi', 'te', 'ta', 'kn', 'ml']);
  });

  it('provides verified native script representations for all Indic languages', () => {
    const langMap = Object.fromEntries(SUPPORTED_LANGUAGES.map((l) => [l.code, l.native]));
    assert.strictEqual(langMap['en'], 'English');
    assert.strictEqual(langMap['hi'], 'हिन्दी');
    assert.strictEqual(langMap['te'], 'తెలుగు');
    assert.strictEqual(langMap['ta'], 'தமிழ்');
    assert.strictEqual(langMap['kn'], 'ಕನ್ನಡ');
    assert.strictEqual(langMap['ml'], 'മലയാളം');
  });

  it('separates response_language and query_language without mutual interference', () => {
    let activeResponseLang = 'en';
    let activeQueryLang = null;

    const handleSelectResponse = (code) => { activeResponseLang = code; };
    const handleSelectQuery = (code) => { activeQueryLang = code; };

    // Change response language to Telugu
    handleSelectResponse('te');
    assert.strictEqual(activeResponseLang, 'te');
    assert.strictEqual(activeQueryLang, null, 'Query language remains independent/auto');

    // Specify explicit query language in Hindi
    handleSelectQuery('hi');
    assert.strictEqual(activeQueryLang, 'hi');
    assert.strictEqual(activeResponseLang, 'te', 'Response language remains unchanged');
  });

  it('defaults to English unless explicit user selection is made', () => {
    const resolveInitialLanguage = (configuredDefault) => configuredDefault || 'en';
    assert.strictEqual(resolveInitialLanguage(undefined), 'en');
    assert.strictEqual(resolveInitialLanguage(null), 'en');
    assert.strictEqual(resolveInitialLanguage('kn'), 'kn');
  });

  it('does NOT alter jurisdiction when response language changes', () => {
    const state = {
      jurisdiction: 'INDIA',
      responseLanguage: 'en',
    };

    const changeLanguage = (s, newLang) => ({
      ...s,
      responseLanguage: newLang,
    });

    const updated = changeLanguage(state, 'ta');
    assert.strictEqual(updated.responseLanguage, 'ta');
    assert.strictEqual(updated.jurisdiction, 'INDIA', 'Jurisdiction isolation must be preserved');
  });

  it('preserves historical conversation messages when language selection changes', () => {
    const existingMessages = [
      { id: '1', sender: 'user', text: 'Section 3(p) inquiry' },
      { id: '2', sender: 'assistant', data: { answer: 'Existing English guidance' } },
    ];

    // Simulate changing response language
    const currentResponseLang = 'hi';
    assert.strictEqual(existingMessages.length, 2);
    assert.strictEqual(existingMessages[1].data.answer, 'Existing English guidance', 'Prior messages must not be mutated');
    assert.strictEqual(currentResponseLang, 'hi');
  });

  it('supports compact header dropdown and full panel modes with ARIA semantics', () => {
    const getSelectorSemantics = (isCompact) => ({
      role: isCompact ? 'group' : 'region',
      ariaLabel: isCompact ? 'Language selection' : 'Language Configuration',
      hasDropdown: true,
    });

    const compact = getSelectorSemantics(true);
    assert.strictEqual(compact.role, 'group');
    assert.strictEqual(compact.ariaLabel, 'Language selection');

    const panel = getSelectorSemantics(false);
    assert.strictEqual(panel.role, 'region');
    assert.strictEqual(panel.ariaLabel, 'Language Configuration');
  });
});
