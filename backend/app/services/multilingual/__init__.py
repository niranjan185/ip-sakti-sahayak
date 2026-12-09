"""Indic Language Understanding and Multilingual Subsystem.

Phase 7 — Task 7.1: Indic Language Understanding, Normalization & Protected Glossaries.
"""

from backend.app.schemas.multilingual import (
    BilingualProjectionResult,
    BotanicalCandidateInfo,
    BotanicalEntityMatch,
    ClaimVerificationSummary,
    ContradictionCategory,
    CrossLingualRetrievalStrategy,
    GlossaryCategory,
    LanguageCode,
    LanguageUnderstandingResult,
    LegalProvisionKind,
    LegalReferenceCandidate,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
    MultilingualContradiction,
    MultilingualSynthesisMode,
    MultilingualSynthesisResult,
    ProjectedAnchor,
    ProjectedAnchorKind,
    ProtectedTermMatch,
    RetrievalStrategyComparison,
    ScriptType,
)
from backend.app.services.multilingual.botanical_recognizer import BotanicalTerminologyRecognizer
from backend.app.services.multilingual.citation_preserver import MultilingualCitationPreserver
from backend.app.services.multilingual.claim_extractor import MultilingualClaimExtractor
from backend.app.services.multilingual.claim_verifier import MultilingualClaimEvidenceVerifier
from backend.app.services.multilingual.comparative_selector import (
    ComparativeEvidenceSelectionResult,
    ComparativeEvidenceSelector,
    EvidenceSelectionDecision,
)
from backend.app.services.multilingual.contradiction_detector import MultilingualContradictionDetector
from backend.app.services.multilingual.facade import IndicLanguageUnderstandingSubsystem
from backend.app.services.multilingual.glossary import ProtectedLegalGlossaryService
from backend.app.services.multilingual.language_detector import LanguageDetectionService
from backend.app.services.multilingual.legal_reference_extractor import LegalReferenceExtractor
from backend.app.services.multilingual.normalizer import QueryNormalizationService
from backend.app.services.multilingual.projector import BilingualQueryProjector
from backend.app.services.multilingual.retrieval import CrossLingualRetriever
from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService

__all__ = [
    "LanguageCode",
    "ScriptType",
    "GlossaryCategory",
    "LegalProvisionKind",
    "LegalReferenceCandidate",
    "BotanicalEntityMatch",
    "BotanicalCandidateInfo",
    "ProtectedTermMatch",
    "LanguageUnderstandingResult",
    "ProjectedAnchorKind",
    "ProjectedAnchor",
    "BilingualProjectionResult",
    "CrossLingualRetrievalStrategy",
    "RetrievalStrategyComparison",
    "MultilingualClaimVerificationStatus",
    "ContradictionCategory",
    "MultilingualClaim",
    "MultilingualContradiction",
    "ClaimVerificationSummary",
    "MultilingualSynthesisMode",
    "MultilingualSynthesisResult",
    "LanguageDetectionService",
    "QueryNormalizationService",
    "ProtectedLegalGlossaryService",
    "LegalReferenceExtractor",
    "BotanicalTerminologyRecognizer",
    "IndicLanguageUnderstandingSubsystem",
    "BilingualQueryProjector",
    "CrossLingualRetriever",
    "MultilingualCitationPreserver",
    "MultilingualClaimExtractor",
    "MultilingualClaimEvidenceVerifier",
    "MultilingualContradictionDetector",
    "ComparativeEvidenceSelector",
    "ComparativeEvidenceSelectionResult",
    "EvidenceSelectionDecision",
    "MultilingualAnswerSynthesisService",
]


