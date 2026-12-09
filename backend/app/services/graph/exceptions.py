"""Custom exceptions for the Legal Knowledge Graph engine.

These exceptions enforce strict ontological boundaries, relational integrity,
temporal date validation, and documentary provenance requirements.
"""


class GraphError(Exception):
    """Base exception for all graph engine errors."""
    pass


class NodeNotFoundError(GraphError):
    """Raised when a referenced node does not exist in the graph."""
    pass


class DuplicateNodeError(GraphError):
    """Raised when attempting to insert a node with an existing canonical ID."""
    pass


class InvalidNodeTypeError(GraphError):
    """Raised when a node type is not one of the 17 approved ontology types."""
    pass


class EdgeNotFoundError(GraphError):
    """Raised when a referenced edge does not exist in the graph."""
    pass


class DuplicateEdgeError(GraphError):
    """Raised when attempting to insert an edge that already exists."""
    pass


class InvalidRelationshipTypeError(GraphError):
    """Raised when a relationship type is not one of the 20 approved ontology types."""
    pass


class InvalidRelationshipCategoryError(GraphError):
    """Raised when a relationship category is invalid."""
    pass


class InvalidRelationshipDirectionError(GraphError):
    """Raised when relationship endpoints violate domain or range type constraints."""
    pass


class SelfLoopError(GraphError):
    """Raised when an edge has identical source and target IDs."""
    pass


class CycleDetectedError(GraphError):
    """Raised when adding an edge would create a cycle in a hierarchical DAG relationship."""
    pass


class InvalidDateError(GraphError):
    """Raised when a date string is not in valid ISO 8601 YYYY-MM-DD format."""
    pass


class InvalidDateRangeError(GraphError):
    """Raised when a temporal date range is logically inconsistent (e.g., effective_until < effective_from)."""
    pass


class InvalidAttributesError(GraphError):
    """Raised when attributes cannot be serialized/deserialized or are not valid JSON objects."""
    pass


class ProvenanceError(GraphError):
    """Raised when provenance metadata is malformed or invalid."""
    pass


class UnverifiedRelationshipMissingProvenanceError(GraphError):
    """Raised when attempting to mark a relationship as VERIFIED without qualifying documentary evidence."""
    pass


class TransactionError(GraphError):
    """Raised when a database transaction fails and is rolled back."""
    pass


class SchemaMigrationError(GraphError):
    """Raised when database schema version validation or migration fails."""
    pass

