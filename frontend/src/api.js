/**
 * API client service for IP-SAKTI Sahayak backend.
 * Connects to /api/v1/query and /api/v1/classification endpoints with typed payload handling.
 */

const API_BASE_URL = typeof import.meta?.env !== 'undefined' && import.meta.env?.VITE_API_BASE_URL !== undefined
  ? import.meta.env.VITE_API_BASE_URL
  : (typeof import.meta?.env !== 'undefined' && import.meta.env?.PROD ? '' : 'http://localhost:8000');

let authToken = typeof localStorage !== 'undefined' ? localStorage.getItem('ipsakti_access_token') : null;
let refreshTokenValue = typeof localStorage !== 'undefined' ? localStorage.getItem('ipsakti_refresh_token') : null;

export function getAuthToken() {
  return authToken;
}

export function setAuthTokens(access, refresh) {
  authToken = access;
  refreshTokenValue = refresh;
  if (access) {
    localStorage.setItem('ipsakti_access_token', access);
  } else {
    localStorage.removeItem('ipsakti_access_token');
  }
  if (refresh) {
    localStorage.setItem('ipsakti_refresh_token', refresh);
  } else {
    localStorage.removeItem('ipsakti_refresh_token');
  }
}

export function getAuthHeaders(extraHeaders = {}) {
  const headers = { ...extraHeaders };
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }
  return headers;
}

export async function loginUser(username, password) {
  const endpoint = `${API_BASE_URL}/api/v1/auth/login`;
  const resp = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (!resp.ok) {
    let err = 'Login failed';
    try {
      const b = await resp.json();
      if (b.detail) err = b.detail;
    } catch {}
    throw new Error(err);
  }
  const data = await resp.json();
  setAuthTokens(data.access_token, data.refresh_token);
  return data;
}

export async function logoutUser() {
  if (refreshTokenValue) {
    try {
      await fetch(`${API_BASE_URL}/api/v1/auth/logout`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshTokenValue }),
      });
    } catch {}
  }
  setAuthTokens(null, null);
}

export async function fetchCurrentUser() {
  if (!authToken) return null;
  try {
    const resp = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
      headers: getAuthHeaders({ 'Accept': 'application/json' }),
    });
    if (!resp.ok) {
      if (resp.status === 401) {
        setAuthTokens(null, null);
      }
      return null;
    }
    return await resp.json();
  } catch {
    return null;
  }
}

/**
 * Submit an Ayurveda legal query to the RAG pipeline.
 * Optionally applies category-conditioned retrieval soft boosts when a productCategory is specified.
 */
export async function submitLegalQuery(queryText, jurisdiction = 'INDIA', productCategory = null, queryLanguage = null, responseLanguage = null) {
  if (!queryText || queryText.trim().length < 3) {
    throw new Error('Query must be at least 3 characters in length.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/query`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json',
      }),
      body: JSON.stringify({
        query: queryText.trim(),
        jurisdiction: jurisdiction,
        product_category: productCategory || null,
        query_language: queryLanguage || null,
        response_language: responseLanguage || null,
      }),
    });

    if (!response.ok) {
      let errorMessage = `Server error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' 
            ? errorData.detail 
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back to HTTP status message
      }
      throw new Error(errorMessage);
    }

    const data = await response.json();
    return data;
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Fetch the 4 non-technical diagnostic questions for product classification.
 */
export async function fetchDiagnosticQuestions() {
  const endpoint = `${API_BASE_URL}/api/v1/classification/questions`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      let errorMessage = `Server error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    const data = await response.json();
    return data;
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Submit answered diagnostic questions to receive preliminary classification.
 */
export async function submitDiagnosticAnswers(answers) {
  if (!answers || Object.keys(answers).length === 0) {
    throw new Error('At least one answer must be submitted for diagnosis.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/classification/diagnose`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ answers }),
    });

    if (!response.ok) {
      let errorMessage = `Server error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    const data = await response.json();
    return data;
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Fetch the complete grounded product taxonomy.
 */
export async function fetchProductTaxonomy() {
  const endpoint = `${API_BASE_URL}/api/v1/classification/taxonomy`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`Failed to load taxonomy (${response.status})`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/* =========================================================================
 * PHASE 4: ACCESS & BENEFIT-SHARING (ABS) APIS
 * ========================================================================= */

/**
 * Submit an ABS assessment request to the deterministic decision engine.
 */
export async function submitABSAssessment(assessmentPayload) {
  if (!assessmentPayload || !assessmentPayload.applicant || !assessmentPayload.biological_resource) {
    throw new Error('Applicant and biological resource information are required for ABS assessment.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/abs/assess`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(assessmentPayload),
    });

    if (!response.ok) {
      let errorMessage = `ABS Assessment server error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Fetch ABS regulatory pathways overview metadata and statutory scope.
 */
export async function fetchABSOverview() {
  const endpoint = `${API_BASE_URL}/api/v1/abs/overview`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch ABS overview (${response.status})`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/* =========================================================================
 * PHASE 4: CLASSICAL FORMULATION & BOTANICAL APIS
 * ========================================================================= */

/**
 * Retrieve classical formulation monographs or search constituent botanical ingredients.
 */
export async function retrieveClassical(requestPayload) {
  const endpoint = `${API_BASE_URL}/api/v1/classical/retrieve`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestPayload),
    });

    if (!response.ok) {
      let errorMessage = `Classical retrieval error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Compare two or more classical formulations by monograph IDs.
 */
export async function compareClassical(monographIds) {
  if (!monographIds || monographIds.length < 2) {
    throw new Error('At least two classical monograph IDs are required for comparison.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/classical/compare`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ monograph_ids: monographIds }),
    });

    if (!response.ok) {
      let errorMessage = `Classical comparison error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Fetch classical formulary corpus overview and list of verified reference monographs.
 */
export async function fetchClassicalOverview() {
  const endpoint = `${API_BASE_URL}/api/v1/classical/overview`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch classical overview (${response.status})`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/* =========================================================================
 * PHASE 4: PRIOR-ART EVIDENTIARY MATCHER APIS
 * ========================================================================= */

/**
 * Match a candidate formulation against classical prior art across 5 similarity tiers.
 */
export async function matchPriorArt(matchPayload) {
  if (!matchPayload || !matchPayload.proposed_formulation) {
    throw new Error('Proposed formulation payload is required for prior-art matching.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/prior-art/match`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(matchPayload),
    });

    if (!response.ok) {
      let errorMessage = `Prior-art matching error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Compare a candidate formulation directly against specific reference monograph IDs.
 */
export async function comparePriorArt(comparePayload) {
  if (!comparePayload || !comparePayload.proposed_formulation || !comparePayload.target_monograph_ids) {
    throw new Error('Formulation details and target monograph IDs are required for comparison.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/prior-art/compare`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(comparePayload),
    });

    if (!response.ok) {
      let errorMessage = `Prior-art comparison error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string'
            ? errorData.detail
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/**
 * Fetch prior-art research assistant overview, 5 tier definitions, and statutory patent context.
 */
export async function fetchPriorArtOverview() {
  const endpoint = `${API_BASE_URL}/api/v1/prior-art/overview`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch prior-art overview (${response.status})`);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        `Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
      );
    }
    throw err;
  }
}

/* =========================================================================
 * PHASE 5: KNOWLEDGE GRAPH & HYBRID GRAPH-RAG APIS
 * ========================================================================= */
export * from './services/graphApi.js';
export * from './services/hybridApi.js';

/* =========================================================================
 * PHASE 6: AGENTIC MULTI-SOURCE ORCHESTRATION APIS
 * ========================================================================= */

/**
 * Initiate an asynchronous multi-source research workflow.
 */
export async function createOrchestrationWorkflow(query, jurisdiction = 'INDIA', evaluationDate = null, requestId = null) {
  if (!query || query.trim().length < 3) {
    throw new Error('Research query must be at least 3 characters.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json',
      }),
      body: JSON.stringify({
        query: query.trim(),
        jurisdiction: jurisdiction,
        evaluation_date: evaluationDate || null,
        request_id: requestId || null,
      }),
    });

    if (!response.ok) {
      let errorMessage = `Server error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Fetch workflow lifecycle progress, task completion counts, and error summaries.
 */
export async function fetchWorkflowStatus(workflowId) {
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}`;
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: getAuthHeaders({ 'Accept': 'application/json' }),
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch workflow status (${response.status})`);
  }
  return await response.json();
}

/**
 * Fetch safe, read-only DAG task plan for a workflow.
 */
export async function fetchWorkflowPlan(workflowId) {
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/plan`;
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: getAuthHeaders({ 'Accept': 'application/json' }),
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch workflow plan (${response.status})`);
  }
  return await response.json();
}

/**
 * Fetch task-level inspection statuses and evidence counts.
 */
export async function fetchWorkflowTasks(workflowId) {
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/tasks`;
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: getAuthHeaders({ 'Accept': 'application/json' }),
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch workflow tasks (${response.status})`);
  }
  return await response.json();
}

/**
 * Retrieve final synthesized GroundedResearchReport.
 * Returns null if report is still pending (HTTP 202).
 */
export async function fetchWorkflowReport(workflowId) {
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/report`;
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: getAuthHeaders({ 'Accept': 'application/json' }),
  });

  if (response.status === 202) {
    return { isReady: false, status: 'PENDING' };
  }
  if (!response.ok) {
    throw new Error(`Failed to fetch workflow report (${response.status})`);
  }
  const data = await response.json();
  return { isReady: true, report: data };
}

/**
 * Request cooperative cancellation of an active workflow.
 */
export async function cancelOrchestrationWorkflow(workflowId) {
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/cancel`;
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: getAuthHeaders({ 'Accept': 'application/json' }),
  });

  if (!response.ok) {
    throw new Error(`Failed to cancel workflow (${response.status})`);
  }
  return await response.json();
}

/**
 * Get SSE streaming URL for live progress events.
 */
export function getWorkflowEventsUrl(workflowId) {
  return `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/events`;
}

/**
 * Connect to real-time Server-Sent Events (SSE) stream via fetch and ReadableStream
 * supporting Authorization: Bearer <token> and Last-Event-ID resumption.
 */
export function streamWorkflowEvents(workflowId, onEvent, onError, lastEventId = null) {
  const controller = new AbortController();
  const endpoint = `${API_BASE_URL}/api/v1/orchestrator/workflows/${workflowId}/events`;
  const headers = getAuthHeaders({ 'Accept': 'text/event-stream' });
  if (lastEventId) {
    headers['Last-Event-ID'] = String(lastEventId);
  }

  (async () => {
    try {
      const resp = await fetch(endpoint, {
        method: 'GET',
        headers,
        signal: controller.signal,
      });

      if (!resp.ok) {
        throw new Error(`SSE connection failed (${resp.status})`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const parts = buffer.split('\n\n');
        buffer = parts.pop();

        for (const frame of parts) {
          if (!frame.trim() || frame.startsWith(':')) continue;
          const lines = frame.split('\n');
          let currentEvent = 'message';
          let currentData = '';
          let currentId = null;

          for (const line of lines) {
            if (line.startsWith('event:')) {
              currentEvent = line.substring(6).trim();
            } else if (line.startsWith('data:')) {
              currentData += (currentData ? '\n' : '') + line.substring(5).trim();
            } else if (line.startsWith('id:')) {
              currentId = line.substring(3).trim();
            }
          }

          if (currentData) {
            try {
              const parsed = JSON.parse(currentData);
              onEvent({ event: currentEvent, data: parsed, id: currentId });
            } catch {
              onEvent({ event: currentEvent, data: currentData, id: currentId });
            }
          }
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError' && onError) {
        onError(err);
      }
    }
  })();

  return {
    close: () => controller.abort(),
  };
}

/**
 * Inspect multilingual speech capabilities and active providers.
 * GET /api/v1/speech/capabilities
 */
export async function fetchSpeechCapabilities() {
  const endpoint = `${API_BASE_URL}/api/v1/speech/capabilities`;
  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: getAuthHeaders({ 'Accept': 'application/json' }),
    });

    if (!response.ok) {
      let errorMessage = `Failed to fetch speech capabilities (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData?.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      throw new Error(errorMessage);
    }
    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to speech backend at ${API_BASE_URL}.`);
    }
    throw err;
  }
}

/**
 * Transcribe recorded speech audio into text for user review and editing.
 * POST /api/v1/speech/transcribe
 *
 * CRITICAL LEGAL INVARIANT:
 * This endpoint delivers text strictly to the client for human review and editing.
 * It NEVER automatically submits or triggers a legal query.
 */
export async function transcribeAudio(audioBlob, language = 'en', options = {}) {
  if (!audioBlob || !(audioBlob instanceof Blob)) {
    throw new Error('Valid audio recording Blob is required.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/speech/transcribe`;
  const formData = new FormData();

  const mimeType = audioBlob.type || 'audio/webm';
  let ext = 'webm';
  if (mimeType.includes('wav')) ext = 'wav';
  else if (mimeType.includes('ogg')) ext = 'ogg';
  else if (mimeType.includes('mp4')) ext = 'mp4';
  else if (mimeType.includes('mpeg') || mimeType.includes('mp3')) ext = 'mp3';

  formData.append('file', audioBlob, `recording.${ext}`);
  formData.append('language', language.toLowerCase());
  formData.append('enable_punctuation', options.enablePunctuation !== false ? 'true' : 'false');
  if (options.domainBias) {
    formData.append('domain_bias', options.domainBias);
  }

  // When sending FormData via fetch, NEVER set 'Content-Type': the browser sets boundary
  const headers = getAuthHeaders();
  delete headers['Content-Type'];

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers,
      body: formData,
      signal: options.signal,
    });

    if (!response.ok) {
      let errorMessage = `Transcription failed (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData?.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      if (response.status === 401) {
        throw new Error('Authentication required for speech transcription. Please sign in.');
      } else if (response.status === 422) {
        throw new Error(`Language '${language}' is not supported for transcription: ${errorMessage}`);
      } else if (response.status === 503 || response.status === 502) {
        throw new Error(`Speech transcription service unavailable: ${errorMessage}`);
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Transcription cancelled by user.');
    }
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to speech service at ${API_BASE_URL}.`);
    }
    throw err;
  }
}

/**
 * Retrieve deterministic localized spoken legal disclaimer.
 * GET /api/v1/speech/disclaimer?language=...
 */
export async function fetchSpokenDisclaimer(language = 'en', options = {}) {
  const lang = (language || 'en').toLowerCase();
  let endpoint = `${API_BASE_URL}/api/v1/speech/disclaimer?language=${encodeURIComponent(lang)}`;
  if (options.domain) {
    endpoint += `&domain=${encodeURIComponent(options.domain)}`;
  }

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: getAuthHeaders({ 'Accept': 'application/json' }),
      signal: options.signal,
    });

    if (!response.ok) {
      let errorMessage = `Failed to fetch spoken disclaimer (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData?.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Disclaimer fetch cancelled.');
    }
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to speech service at ${API_BASE_URL}.`);
    }
    throw err;
  }
}

/**
 * Compose a grounded legal answer into bounded speech segments and localized disclaimer.
 * POST /api/v1/speech/compose
 */
export async function composeSpokenAnswer(text, language = 'en', options = {}) {
  if (!text || !text.trim()) {
    throw new Error('Text to compose cannot be empty.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/speech/compose`;
  const payload = {
    text: text.trim(),
    language: (language || 'en').toLowerCase(),
    disclaimer_placement: options.disclaimerPlacement || 'separate',
    include_transitions: options.includeTransitions !== false,
    max_segment_chars: options.maxSegmentChars || 1200,
  };

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
      signal: options.signal,
    });

    if (!response.ok) {
      let errorMessage = `Failed to compose spoken answer (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData?.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Speech composition cancelled.');
    }
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to speech service at ${API_BASE_URL}.`);
    }
    throw err;
  }
}




/**
 * Synthesize verified legal text into spoken audio.
 * POST /api/v1/speech/synthesize
 */
export async function synthesizeSpeech(text, language = 'en', options = {}) {
  if (!text || !text.trim()) {
    throw new Error('Text to synthesize cannot be empty.');
  }

  const validGenders = ['female', 'male', 'neutral'];
  const rawGender = String(options.voiceGender || options.voice_gender || 'female').toLowerCase();
  const voiceGender = validGenders.includes(rawGender) ? rawGender : 'female';

  const rawSpeed = typeof options.speed === 'number' ? options.speed : 1.0;
  // Ensure speed is bounded within backend schema [0.5, 2.0]
  const speed = Math.max(0.5, Math.min(2.0, isNaN(rawSpeed) ? 1.0 : rawSpeed));

  const endpoint = `${API_BASE_URL}/api/v1/speech/synthesize`;
  const payload = {
    text: text.trim().slice(0, 2000),
    language: (language || 'en').toLowerCase(),
    voice_gender: voiceGender,
    speed: speed,
  };

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
      signal: options.signal,
    });

    if (!response.ok) {
      let errorMessage = `Speech synthesis failed (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData?.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {}
      if (response.status === 401) {
        throw new Error('Authentication required for speech synthesis. Please sign in.');
      } else if (response.status === 422) {
        throw new Error(`Speech synthesis configuration or language is not supported: ${errorMessage}`);
      } else if (response.status === 503 || response.status === 502) {
        throw new Error(`Speech synthesis service unavailable: ${errorMessage}`);
      } else if (response.status === 504) {
        throw new Error(`Speech synthesis request timed out: ${errorMessage}`);
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Synthesis cancelled.');
    }
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to speech service at ${API_BASE_URL}.`);
    }
    throw err;
  }
}





