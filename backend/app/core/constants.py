"""Core architectural constants, enums, and invariant declarations.

These constants strictly adhere to the specifications in ARCHITECTURE.md and PROJECT.md:
- Strict segregation of INDIA and INTERNATIONAL jurisdictions.
- Explicit document types and legal statuses for versioned corpus tracking.
- Evidence/confidence indicator levels (qualitative, non-numerical).
"""

from enum import Enum


class Jurisdiction(str, Enum):
    """Jurisdictional boundaries strictly partitioned in the system."""
    INDIA = "INDIA"
    INTERNATIONAL = "INTERNATIONAL"


class JurisdictionMode(str, Enum):
    """Supported jurisdictional query routing and retrieval modes."""
    INDIA = "INDIA"
    INTERNATIONAL = "INTERNATIONAL"
    COMPARATIVE = "COMPARATIVE"


class DocumentType(str, Enum):
    """Statutory and regulatory document classifications."""
    STATUTE = "Statute"
    RULE = "Rule"
    REGULATION = "Regulation"
    NOTIFICATION = "Notification"
    GUIDELINE = "Guideline"
    TREATY = "Treaty"


class LegalStatus(str, Enum):
    """Enactment and validity state of a legal document version."""
    ACTIVE = "Active"
    AMENDED = "Amended"
    SUPERSEDED = "Superseded"
    REPEALED = "Repealed"
    PENDING = "Pending"


class EvidenceLevel(str, Enum):
    """Qualitative evidence/confidence indicator levels."""
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    ABSTAIN = "Abstain"


# Mandatory statutory disclaimer invariant across all system outputs
LEGAL_DISCLAIMER = (
    "INFORMATIONAL GUIDANCE ONLY — NOT LEGAL ADVICE. IP-SAKTI Sahayak is an academic "
    "research prototype designed to provide source-grounded informational guidance. The system "
    "does not provide legal advice and is not a substitute for qualified legal practitioners, "
    "patent attorneys, regulatory consultants, or authorized statutory bodies. All substantive "
    "assertions must be verified against primary authoritative statutory gazettes, acts, rules, "
    "and regulations."
)
