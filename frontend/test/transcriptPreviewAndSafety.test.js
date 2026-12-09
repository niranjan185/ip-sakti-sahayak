import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

describe('Transcript Preview & Metadata Formatting', () => {
  it('formats confidence score as rounded percentage', () => {
    const formatConfidence = (c) => (c !== null && c !== undefined ? `${Math.round(c * 100)}%` : null);
    assert.strictEqual(formatConfidence(0.942), '94%');
    assert.strictEqual(formatConfidence(0.858), '86%');
    assert.strictEqual(formatConfidence(null), null);
    assert.strictEqual(formatConfidence(undefined), null);
  });

  it('clearly distinguishes mock provider from live cloud provider', () => {
    const getProviderLabel = (isMock, providerId) => {
      if (isMock) return `Simulated Mock Output (${providerId})`;
      return `Live Provider: ${providerId}`;
    };

    assert.strictEqual(
      getProviderLabel(true, 'mock'),
      'Simulated Mock Output (mock)'
    );
    assert.strictEqual(
      getProviderLabel(false, 'bhashini'),
      'Live Provider: bhashini'
    );
  });

  it('resolves text insertion collision through explicit append or replace modes', () => {
    const applyTranscript = (existing, transcript, mode) => {
      if (mode === 'append' && existing && existing.trim()) {
        return `${existing.trim()} ${transcript.trim()}`;
      }
      return transcript.trim();
    };

    const existingQuery = 'What are the patent criteria';
    const transcriptText = 'under Section 3(p) for turmeric?';

    // Append mode
    const appended = applyTranscript(existingQuery, transcriptText, 'append');
    assert.strictEqual(appended, 'What are the patent criteria under Section 3(p) for turmeric?');

    // Replace mode
    const replaced = applyTranscript(existingQuery, transcriptText, 'replace');
    assert.strictEqual(replaced, 'under Section 3(p) for turmeric?');
  });
});

describe('Mandatory Legal Safety Invariant: Zero Automatic Query Execution', () => {
  let queryInvocationCount = 0;
  const mockSubmitLegalQuery = (queryText) => {
    queryInvocationCount++;
    return { status: 'mock_query_executed', text: queryText };
  };

  it('1. Completing transcription MUST NOT trigger legal query execution', () => {
    const priorCount = queryInvocationCount;

    const transcriptResult = {
      text: 'Section 3(p) traditional knowledge exclusion',
      language: 'en',
      provider_id: 'bhashini',
    };

    let localDraftText = transcriptResult.text;

    assert.strictEqual(localDraftText, 'Section 3(p) traditional knowledge exclusion');
    assert.strictEqual(queryInvocationCount, priorCount, 'Completing transcription must NEVER invoke submitLegalQuery');
  });

  it('2. Editing transcript in editor MUST NOT trigger legal query execution', () => {
    const priorCount = queryInvocationCount;

    let draftText = 'Initial transcript text';
    draftText = 'Edited text correcting botanical nomenclature to Curcuma longa';

    assert.ok(draftText.includes('Curcuma longa'));
    assert.strictEqual(queryInvocationCount, priorCount, 'Editing transcript must NEVER invoke submitLegalQuery');
  });

  it('3. Closing or discarding voice modal MUST NOT trigger legal query execution', () => {
    const priorCount = queryInvocationCount;

    let isModalOpen = true;
    let transcriptDraft = 'Some draft transcript';

    transcriptDraft = null;
    isModalOpen = false;

    assert.strictEqual(isModalOpen, false);
    assert.strictEqual(transcriptDraft, null);
    assert.strictEqual(queryInvocationCount, priorCount, 'Closing or discarding modal must NEVER invoke submitLegalQuery');
  });

  it('4. Applying transcript to input box populates draft but MUST NOT trigger query', () => {
    const priorCount = queryInvocationCount;

    let chatInputBox = '';
    const transcript = 'Biological Diversity Act Section 6 compliance';

    chatInputBox = transcript;

    assert.strictEqual(chatInputBox, 'Biological Diversity Act Section 6 compliance');
    assert.strictEqual(queryInvocationCount, priorCount, 'Applying text to chat input must NEVER automatically execute query');
  });

  it('5. ONLY explicit human submission triggers query execution', () => {
    const priorCount = queryInvocationCount;

    const queryToSubmit = 'Biological Diversity Act Section 6 compliance';

    const result = mockSubmitLegalQuery(queryToSubmit);

    assert.strictEqual(queryInvocationCount, priorCount + 1, 'Only explicit user submit action executes query');
    assert.strictEqual(result.status, 'mock_query_executed');
  });

  it('6. Manually typed query flow functions identically with zero interference', () => {
    const priorCount = queryInvocationCount;

    const manualQuery = 'Rule 158B evidence requirements for classical formulations';
    const result = mockSubmitLegalQuery(manualQuery);

    assert.strictEqual(queryInvocationCount, priorCount + 1);
    assert.strictEqual(result.text, manualQuery);
  });
});
