"""Deterministic query framing and entity classification layer.

Classifies incoming queries into semantic legal categories (Authority, Provision/Definition,
Procedure, Patentability/Exclusion, Labelling, Traditional Knowledge, Biodiversity ABS)
and extracts target legal entities to guide authority-aware reranking without inventing facts.
"""

from enum import Enum
import re
from typing import List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import DocumentType


class QueryCategory(str, Enum):
    """Semantic legal categories governing intent and authority weighting."""
    AUTHORITY_INSTITUTION = "authority_institution"
    PROVISION_DEFINITION = "provision_definition"
    PROCEDURE_APPLICATION = "procedure_application"
    ELIGIBILITY_PATENTABILITY = "eligibility_patentability"
    LABELLING_REGULATORY = "labelling_regulatory"
    TRADITIONAL_KNOWLEDGE_ASU = "traditional_knowledge_asu"
    BIODIVERSITY_ABS = "biodiversity_abs"
    GENERAL_LEGAL = "general_legal"


class QueryFraming(BaseModel):
    """Deterministic framing metadata extracted from user query."""
    query: str = Field(..., description="Original search query text")
    primary_category: QueryCategory = Field(..., description="Dominant legal inquiry category")
    categories: List[QueryCategory] = Field(default_factory=list, description="All identified category signals")
    extracted_entities: List[str] = Field(default_factory=list, description="Specific legal or institutional entities identified")
    preferred_document_types: List[DocumentType] = Field(default_factory=list, description="Document types prioritized by intent")
    boost_terms: List[str] = Field(default_factory=list, description="Domain terms relevant for authority alignment")


class QueryFramer:
    """Rule-based, deterministic query entity framing and classification."""

    # Categorization patterns
    AUTHORITY_PATTERNS = [
        re.compile(r"\b(who|which\s+authority|which\s+body|which\s+institution|responsible|appoint|officer|controller|office|board|commission|ministry|fssai|cdsco|nba|sbb)\b", re.IGNORECASE),
        re.compile(r"\b(where\s+to\s+apply|jurisdiction\s+of|authority\s+for|statutory\s+authority)\b", re.IGNORECASE),
    ]

    PROVISION_PATTERNS = [
        re.compile(r"\b(section|sec\b|rule|clause|sub-section|proviso|schedule|article)\s*(\d+[A-Za-z]?(\([A-Za-z0-9]+\))*)?", re.IGNORECASE),
        re.compile(r"\b(meaning|defined|definition|what\s+is\s+the\s+definition|what\s+does\s+section|statutory\s+meaning)\b", re.IGNORECASE),
    ]

    PROCEDURE_PATTERNS = [
        re.compile(r"\b(how\s+to\s+apply|procedure|application\s+process|form\s+[A-Za-z0-9\-]+|fee|timeline|deadline|filing|grant\s+of|registration\s+process)\b", re.IGNORECASE),
    ]

    ELIGIBILITY_PATTERNS = [
        re.compile(r"\b(patentable|patentability|patented|patenting|allows?\s+.*patent|exclude[sd]?|exclusion[s]?|not\s+an?\s+inventions?|not\s+inventions?|novelty|inventive\s+step|prior\s+art|revocation|grounds\s+for\s+rejection)\b", re.IGNORECASE),
        re.compile(r"\b(section\s*3\s*\([a-p]\)|section\s*3\b)", re.IGNORECASE),
    ]

    LABELLING_PATTERNS = [
        re.compile(r"\b(labels?|labelling|logos?|warnings?|packagings?|dietary\s+use|ayurveda\s+aahar|poshan|ayush\s+aahar|fssai\s+regulations?)\b", re.IGNORECASE),
    ]

    TK_PATTERNS = [
        re.compile(r"\b(traditional\s+knowledge|ayurveda|ayurvedic|siddha|unani|asu|samhita[s]?|charaka|sushruta|ashtanga|first\s+schedule|classical\s+books?)\b", re.IGNORECASE),
        re.compile(r"\b(3\s*\(p\)|3p\b)", re.IGNORECASE),
    ]

    ABS_PATTERNS = [
        re.compile(r"\b(biological\s+diversity|biodiversity|access\s+and\s+benefit|benefit\s+sharing|nba|national\s+biodiversity|biological\s+resources?|prior\s+approvals?)\b", re.IGNORECASE),
    ]

    # Specific entity extractors
    SECTION_EXTRACTOR = re.compile(r"\b(?:section|sec\.?)\s*(\d+[A-Za-z]?(?:\s*\([a-z0-9]+\))*)", re.IGNORECASE)
    RULE_EXTRACTOR = re.compile(r"\b(?:rule)\s*(\d+[A-Za-z]?(?:\s*\([a-z0-9]+\))*)", re.IGNORECASE)
    SCHEDULE_EXTRACTOR = re.compile(r"\b(?:first|second|third|fourth|fifth|\d+(?:st|nd|rd|th)?)\s+schedule\b", re.IGNORECASE)
    INSTITUTION_EXTRACTOR = re.compile(r"\b(controller\s+general|controller\s+of\s+patents|patent\s+office|national\s+biodiversity\s+authority|state\s+biodiversity\s+board|fssai|cdsco|ministry\s+of\s+ayush)\b", re.IGNORECASE)

    def frame_query(self, query: str) -> QueryFraming:
        """Analyze search query and return deterministic framing metadata."""
        cleaned = query.strip()
        matched_categories: List[QueryCategory] = []

        # Check category signals
        if any(p.search(cleaned) for p in self.AUTHORITY_PATTERNS):
            matched_categories.append(QueryCategory.AUTHORITY_INSTITUTION)
        if any(p.search(cleaned) for p in self.ELIGIBILITY_PATTERNS):
            matched_categories.append(QueryCategory.ELIGIBILITY_PATENTABILITY)
        if any(p.search(cleaned) for p in self.LABELLING_PATTERNS):
            matched_categories.append(QueryCategory.LABELLING_REGULATORY)
        if any(p.search(cleaned) for p in self.TK_PATTERNS):
            matched_categories.append(QueryCategory.TRADITIONAL_KNOWLEDGE_ASU)
        if any(p.search(cleaned) for p in self.ABS_PATTERNS):
            matched_categories.append(QueryCategory.BIODIVERSITY_ABS)
        if any(p.search(cleaned) for p in self.PROCEDURE_PATTERNS):
            matched_categories.append(QueryCategory.PROCEDURE_APPLICATION)
        if any(p.search(cleaned) for p in self.PROVISION_PATTERNS):
            matched_categories.append(QueryCategory.PROVISION_DEFINITION)

        if not matched_categories:
            matched_categories.append(QueryCategory.GENERAL_LEGAL)

        # Determine primary category based on priority
        # Authority questions prioritize institutional chunks
        primary = matched_categories[0]
        if QueryCategory.AUTHORITY_INSTITUTION in matched_categories and (
            re.search(r"\b(who|which\s+authority|which\s+body|responsible)\b", cleaned, re.IGNORECASE)
        ):
            primary = QueryCategory.AUTHORITY_INSTITUTION
        elif QueryCategory.ELIGIBILITY_PATENTABILITY in matched_categories:
            primary = QueryCategory.ELIGIBILITY_PATENTABILITY
        elif QueryCategory.LABELLING_REGULATORY in matched_categories:
            primary = QueryCategory.LABELLING_REGULATORY
        elif QueryCategory.TRADITIONAL_KNOWLEDGE_ASU in matched_categories:
            primary = QueryCategory.TRADITIONAL_KNOWLEDGE_ASU
        elif QueryCategory.BIODIVERSITY_ABS in matched_categories:
            primary = QueryCategory.BIODIVERSITY_ABS
        elif QueryCategory.PROCEDURE_APPLICATION in matched_categories:
            primary = QueryCategory.PROCEDURE_APPLICATION
        elif QueryCategory.PROVISION_DEFINITION in matched_categories:
            primary = QueryCategory.PROVISION_DEFINITION

        # Extract specific entities
        entities: List[str] = []
        for match in self.SECTION_EXTRACTOR.finditer(cleaned):
            entities.append(f"Section {match.group(1).strip()}")
        for match in self.RULE_EXTRACTOR.finditer(cleaned):
            entities.append(f"Rule {match.group(1).strip()}")
        for match in self.SCHEDULE_EXTRACTOR.finditer(cleaned):
            entities.append(match.group(0).title())
        for match in self.INSTITUTION_EXTRACTOR.finditer(cleaned):
            entities.append(match.group(0).title())

        # Determine preferred document types based on category
        preferred_doc_types: List[DocumentType] = []
        if primary in [QueryCategory.AUTHORITY_INSTITUTION, QueryCategory.ELIGIBILITY_PATENTABILITY, QueryCategory.PROVISION_DEFINITION]:
            preferred_doc_types.append(DocumentType.STATUTE)
            preferred_doc_types.append(DocumentType.RULE)
        elif primary in [QueryCategory.PROCEDURE_APPLICATION, QueryCategory.LABELLING_REGULATORY]:
            preferred_doc_types.append(DocumentType.RULE)
            preferred_doc_types.append(DocumentType.REGULATION)
            preferred_doc_types.append(DocumentType.STATUTE)
        else:
            preferred_doc_types = [DocumentType.STATUTE, DocumentType.RULE, DocumentType.REGULATION]

        # Boost terms
        boost_terms: List[str] = []
        if primary == QueryCategory.AUTHORITY_INSTITUTION:
            boost_terms.extend(["controller", "controller general", "patent office", "national biodiversity authority"])
        elif primary == QueryCategory.ELIGIBILITY_PATENTABILITY:
            boost_terms.extend(["traditional knowledge", "not patentable", "section 3(p)"])
        elif primary == QueryCategory.LABELLING_REGULATORY:
            boost_terms.extend(["ayurveda aahara", "warning", "dietary use", "logo"])

        return QueryFraming(
            query=cleaned,
            primary_category=primary,
            categories=matched_categories,
            extracted_entities=entities,
            preferred_document_types=preferred_doc_types,
            boost_terms=boost_terms,
        )
