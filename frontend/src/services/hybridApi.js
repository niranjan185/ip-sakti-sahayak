/**
 * Hybrid Graph-RAG Retrieval API service for IP-SAKTI Sahayak.
 * Connects to /api/v1/hybrid/retrieve endpoint with request validation,
 * provenance firewall handling, and request cancellation.
 */

const API_BASE_URL = (typeof import.meta?.env !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) || 'http://localhost:8000';

/**
 * Submit a hybrid Graph-RAG retrieval request.
 * Fuses dense semantic vector search with knowledge graph multi-hop traversal.
 */
export async function submitHybridRetrieval(
  {
    query,
    jurisdiction = null,
    asOfDate = null,
    topK = 5,
    maxGraphDepth = 2,
    enableGraphExpansion = true,
    enableVectorSearch = true,
    productCategory = null,
    documentIdFilter = null,
    structureTypeFilter = null,
  },
  signal = null
) {
  if (!query || query.trim().length < 3) {
    throw new Error('Query must be at least 3 characters in length for hybrid retrieval.');
  }

  // Strict client-side depth safety clamp: max_graph_depth cannot exceed 2
  const boundedDepth = Math.min(2, Math.max(1, parseInt(maxGraphDepth, 10) || 2));

  const endpoint = `${API_BASE_URL}/api/v1/hybrid/retrieve`;

  const payload = {
    query: query.trim(),
    jurisdiction: jurisdiction || null,
    as_of_date: asOfDate || null,
    top_k: Math.min(50, Math.max(1, parseInt(topK, 10) || 5)),
    max_graph_depth: boundedDepth,
    enable_graph_expansion: Boolean(enableGraphExpansion),
    enable_vector_search: Boolean(enableVectorSearch),
    product_category: productCategory || null,
    document_id_filter: documentIdFilter || null,
    structure_type_filter: structureTypeFilter || null,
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
      let errorMessage = `Hybrid retrieval error (${response.status})`;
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

