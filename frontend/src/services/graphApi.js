/**
 * Knowledge Graph API service for IP-SAKTI Sahayak.
 * Connects to /api/v1/graph endpoints with typed payload handling,
 * client-side depth bounding guards (max_depth <= 2), and request cancellation.
 */

const API_BASE_URL = (typeof import.meta?.env !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) || 'http://localhost:8000';

/**
 * Check Knowledge Graph database operational health and record counts.
 */
export async function checkGraphHealth(signal = null) {
  const endpoint = `${API_BASE_URL}/api/v1/graph/health`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Graph health error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Fetch canonical entity metadata, attributes, verified provenance, and temporal validity.
 */
export async function fetchEntityDetails(entityId, signal = null) {
  if (!entityId || !entityId.trim()) {
    throw new Error('Entity ID is required for lookup.');
  }

  const encodedId = encodeURIComponent(entityId.trim());
  const endpoint = `${API_BASE_URL}/api/v1/graph/entities/${encodedId}`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Entity lookup error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Disambiguate and link entity mentions to canonical graph nodes.
 */
export async function resolveEntity(queryText, context = null, signal = null) {
  if (!queryText || !queryText.trim()) {
    throw new Error('Query text is required for entity resolution.');
  }

  const endpoint = `${API_BASE_URL}/api/v1/graph/entities/resolve`;

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        query: queryText.trim(),
        context: context ? context.trim() : null,
      }),
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Entity resolution error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Fetch paginated 1-hop relationships with verified documentary evidence.
 */
export async function fetchEntityRelationships(
  entityId,
  { relationshipType = null, direction = 'both', jurisdiction = null, limit = 20, offset = 0 } = {},
  signal = null
) {
  if (!entityId || !entityId.trim()) {
    throw new Error('Entity ID is required for relationship lookup.');
  }

  const encodedId = encodeURIComponent(entityId.trim());
  const queryParams = new URLSearchParams();

  if (relationshipType) queryParams.set('relationship_type', relationshipType);
  if (direction) queryParams.set('direction', direction);
  if (jurisdiction) queryParams.set('jurisdiction', jurisdiction);
  if (limit) queryParams.set('limit', String(limit));
  if (offset) queryParams.set('offset', String(offset));

  const endpoint = `${API_BASE_URL}/api/v1/graph/entities/${encodedId}/relationships?${queryParams.toString()}`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Relationship lookup error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Execute bounded multi-hop traversal from an anchor node.
 * Strictly enforces max_depth <= 2 at the client level before issuing request.
 */
export async function traverseGraph(
  {
    startNodeId,
    relationshipTypes = null,
    direction = 'outgoing',
    maxDepth = 2,
    jurisdiction = null,
    asOfDate = null,
    limit = 50,
  },
  signal = null
) {
  if (!startNodeId || !startNodeId.trim()) {
    throw new Error('Starting entity ID is required for graph traversal.');
  }

  // Strict client-side depth safety clamp: max_depth cannot exceed 2
  const boundedDepth = Math.min(2, Math.max(1, parseInt(maxDepth, 10) || 2));

  const endpoint = `${API_BASE_URL}/api/v1/graph/traverse`;

  const payload = {
    start_node_id: startNodeId.trim(),
    relationship_types: relationshipTypes && relationshipTypes.length > 0 ? relationshipTypes : null,
    direction: direction || 'outgoing',
    max_depth: boundedDepth,
    jurisdiction: jurisdiction || null,
    as_of_date: asOfDate || null,
    limit: Math.min(100, Math.max(1, parseInt(limit, 10) || 50)),
  };

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Graph traversal error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Discover statutory amendment relationships modifying or enacted by an entity.
 */
export async function fetchEntityAmendments(entityId, signal = null) {
  if (!entityId || !entityId.trim()) {
    throw new Error('Entity ID is required for amendment lookup.');
  }

  const encodedId = encodeURIComponent(entityId.trim());
  const endpoint = `${API_BASE_URL}/api/v1/graph/entities/${encodedId}/amendments`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Amendment lookup error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

/**
 * Evaluate point-in-time statutory temporal status.
 */
export async function fetchEntityTemporalStatus(entityId, asOfDate = null, signal = null) {
  if (!entityId || !entityId.trim()) {
    throw new Error('Entity ID is required for temporal status lookup.');
  }

  const encodedId = encodeURIComponent(entityId.trim());
  const queryParams = new URLSearchParams();
  if (asOfDate) queryParams.set('as_of_date', asOfDate);

  const endpoint = `${API_BASE_URL}/api/v1/graph/entities/${encodedId}/temporal-status?${queryParams.toString()}`;

  try {
    const response = await fetch(endpoint, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    });

    if (!response.ok) {
      let errorMessage = `Temporal status error (${response.status})`;
      try {
        const errorData = await response.json();
        if (errorData && errorData.detail) {
          errorMessage = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
        }
      } catch {
        // Fall back
      }
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(`Unable to connect to backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`);
    }
    throw err;
  }
}

