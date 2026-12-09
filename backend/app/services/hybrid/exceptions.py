"""Exceptions for the Hybrid Graph-RAG Retrieval and Entity Linking Service."""


class HybridRetrievalError(Exception):
    """Base exception for all hybrid retrieval and entity linking errors."""
    pass


class EntityLinkingError(HybridRetrievalError):
    """Raised when an error occurs during entity extraction or resolution."""
    pass


class AmbiguousEntityError(HybridRetrievalError):
    """Raised when an entity reference cannot be uniquely resolved and strict resolution was requested."""
    def __init__(self, message: str, candidate_ids: list):
        super().__init__(message)
        self.candidate_ids = candidate_ids


class GraphRetrievalError(HybridRetrievalError):
    """Raised when graph neighborhood expansion or relational traversal fails."""
    pass


class TraversalDepthExceededError(HybridRetrievalError):
    """Raised when requested traversal depth exceeds the mandatory safety limit (d <= 2)."""
    pass


class JurisdictionViolationError(HybridRetrievalError):
    """Raised when cross-jurisdiction data contamination is detected."""
    pass


class MissingProvenanceError(HybridRetrievalError):
    """Raised when a graph relationship lacks verifiable primary source documentary provenance."""
    pass


class GraphUnavailableError(HybridRetrievalError):
    """Raised when the SQLite property graph database is inaccessible or locked."""
    pass

