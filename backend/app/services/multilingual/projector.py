"""Bilingual Query Projector for Cross-Lingual Legal Retrieval.

Projects native Indic legal queries into dual-representation search strings
by appending verified, canonical English statutory anchors and botanical binomials
without translating, replacing, or distorting the original user query.

Adheres strictly to:
- ADR-015: Single-host, zero-external-daemon architecture.
- ADR-011: Botanical entity ambiguity preservation (never force multi-species into one).
- ADR-009: Citation provenance and legal integrity.
"""

import logging
import re
from typing import Dict, List, Optional, Set, Tuple

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.multilingual import (
    BilingualProjectionResult,
    GlossaryCategory,
    LanguageCode,
    LanguageUnderstandingResult,
    LegalProvisionKind,
    ProjectedAnchor,
    ProjectedAnchorKind,
)
from backend.app.services.multilingual.facade import IndicLanguageUnderstandingSubsystem

logger = logging.getLogger(__name__)

# Canonical statutory concept terms to prevent dense vector dilution
CANONICAL_PROVISION_CONCEPTS: Dict[str, List[str]] = {
    # Patents Act provisions
    "Section 3(p)": ["traditional knowledge", "inventions not patentable"],
    "Section 3(d)": ["known substance", "efficacy", "new use"],
    "Section 3(e)": ["mere admixture", "aggregation of properties"],
    "Section 3(j)": ["plants and animals", "biological processes"],
    "Section 3(c)": ["scientific principle", "living thing"],
    "Section 3(h)": ["method of agriculture", "horticulture"],
    "Section 3(i)": ["medicinal", "method of treatment"],
    "Section 3": ["what are not inventions", "patentable subject matter"],
    "Section 73": ["controller general institutional powers", "patent office administration", "powers of controller"],
    # Drugs & Cosmetics Rules
    "Rule 158B": ["Ayurveda Siddha Unani license", "safety study", "proof of effectiveness"],
    "Rule 158": ["conditions of licence", "Ayurvedic drugs"],
    "First Schedule": ["classical ayurvedic books", "samhitas", "first schedule drugs cosmetics"],
    "The First Schedule": ["classical ayurvedic books", "samhitas", "first schedule drugs cosmetics"],
    # Biological Diversity Act provisions
    "Section 3": ["biological resources", "National Biodiversity Authority approval"],
    "Section 3(2)": ["biodiversity foreign access prior approval", "non-indian approval", "National Biodiversity Authority approval"],
    "Section 6": ["intellectual property rights", "prior approval National Biodiversity Authority"],
    "Section 7": ["prior intimation State Biodiversity Board"],
    "Section 19": ["application to National Biodiversity Authority"],
    "Section 21": ["benefit sharing determination"],
    # Ayurveda Aahar Food Provisions
    "Page 1": ["ayurveda aahar regulatory exclusion", "food safety standards ayurveda aahara"],
    # International Treaties
    "Article 27": ["TRIPS patentable subject matter", "exclusions from patentability"],
    "Article 27(3)(b)": ["TRIPS microorganisms", "plant varieties"],
    "Article 27.3(b)": ["TRIPS microorganisms", "plant varieties"],
    "Article 15": ["CBD access to genetic resources", "prior informed consent"],
    "Article 6": ["Nagoya Protocol access to genetic resources", "prior informed consent"],
}


class BilingualQueryProjector:
    """Constructs dual-representation bilingual search queries with verified English legal anchors."""

    def __init__(
        self,
        nlu_subsystem: Optional[IndicLanguageUnderstandingSubsystem] = None,
    ):
        self.nlu_subsystem = nlu_subsystem or IndicLanguageUnderstandingSubsystem()

    def project_query(
        self,
        query: str,
        language_result: Optional[LanguageUnderstandingResult] = None,
        jurisdiction: Optional[JurisdictionMode] = None,
        product_category: Optional[str] = None,
    ) -> BilingualProjectionResult:
        """Construct bilingual projected query incorporating verified English legal anchors."""
        raw_query = str(query or "").strip()
        if not raw_query:
            return BilingualProjectionResult(
                original_query="",
                normalized_query="",
                projected_query="",
                source_language=LanguageCode.UNKNOWN,
                target_retrieval_language=LanguageCode.ENGLISH,
                anchors=[],
                contributing_glossary_ids=[],
                warnings=["Empty query string provided for projection"],
                has_projection=False,
                projection_notes="Empty query; zero anchors generated",
            )

        # Step 1: Run NLU understanding if not pre-computed
        nlu = language_result or self.nlu_subsystem.analyze_query(raw_query)
        detected_lang = nlu.detected_language
        normalized_text = nlu.normalized_query

        # Step 2: Handle pure English queries with no Indic or Ayurvedic terms
        # Retain original query without modification to prevent English baseline regressions
        # Queries with explicit statutory references in English do not require projection.
        # However, concept-only queries (lacking explicit statutory references) must project
        # statutory anchors (e.g. Traditional Knowledge -> Section 3(p)) across all languages.
        has_explicit_legal_refs = bool(nlu.legal_references)
        has_glossary_statutory_anchors = any(
            bool(getattr(t, "source_reference", None))
            for t in nlu.protected_terms
        )
        has_ayurvedic_terms = bool(nlu.botanical_entities) or any(
            t.category in (
                GlossaryCategory.AYURVEDA_TERMINOLOGY,
                GlossaryCategory.CLASSICAL_FORMULATIONS,
                GlossaryCategory.BOTANICAL_COMMON_NAMES,
                GlossaryCategory.BOTANICAL_SCIENTIFIC_NAMES,
                GlossaryCategory.SANSKRIT_IAST_TERMINOLOGY,
                GlossaryCategory.TRANSLITERATIONS_VARIANTS,
            )
            for t in nlu.protected_terms
        )

        should_bypass_english = (
            detected_lang == LanguageCode.ENGLISH
            and not nlu.mixed_language
            and not has_ayurvedic_terms
            and (has_explicit_legal_refs or not has_glossary_statutory_anchors)
        )

        if should_bypass_english:
            return BilingualProjectionResult(
                original_query=nlu.original_query,
                normalized_query=normalized_text,
                projected_query=normalized_text,
                source_language=LanguageCode.ENGLISH,
                target_retrieval_language=LanguageCode.ENGLISH,
                anchors=[],
                contributing_glossary_ids=[],
                warnings=[],
                has_projection=False,
                projection_notes="English native query: baseline query retained without projection",
            )

        anchors: List[ProjectedAnchor] = []
        glossary_ids: Set[str] = set()
        warnings: List[str] = list(nlu.normalization_warnings)
        seen_anchor_texts: Set[str] = set()

        def _add_anchor(
            text: str,
            kind: ProjectedAnchorKind,
            surface: str,
            provenance: str,
            is_ambiguous: bool = False,
            confidence: float = 1.0,
        ):
            clean_text = text.strip()
            if not clean_text or clean_text.lower() in seen_anchor_texts:
                return
            seen_anchor_texts.add(clean_text.lower())
            anchors.append(
                ProjectedAnchor(
                    anchor_text=clean_text,
                    kind=kind,
                    source_surface=surface,
                    provenance=provenance,
                    is_ambiguous=is_ambiguous,
                    confidence=confidence,
                )
            )

        # Step 3: Botanical Entities with ADR-011 Ambiguity Governance
        for bot in nlu.botanical_entities:
            if bot.is_ambiguous:
                # Check if the query explicitly specified a scientific binomial
                explicit_binomial = None
                normalized_lower = normalized_text.lower()
                for c in bot.candidate_species:
                    if c.binomial and c.binomial.lower() in normalized_lower:
                        explicit_binomial = c.binomial
                        break
                if explicit_binomial is None:
                    synonym_to_binomial = {
                        "herpestis monnieria": "Bacopa monnieri",
                        "herpestis": "Bacopa monnieri",
                        "hydrocotyle asiatica": "Centella asiatica",
                        "hydrocotyle": "Centella asiatica",
                    }
                    candidate_set = {c.binomial for c in bot.candidate_species if c.binomial}
                    for syn_term, mapped_binomial in synonym_to_binomial.items():
                        if syn_term in normalized_lower and mapped_binomial in candidate_set:
                            explicit_binomial = mapped_binomial
                            break

                if explicit_binomial:
                    # User explicitly requested a single scientific taxon
                    _add_anchor(
                        text=explicit_binomial,
                        kind=ProjectedAnchorKind.BOTANICAL_BINOMIAL,
                        surface=bot.surface_term,
                        provenance=f"Explicit Botanical Taxon ({bot.entity_id})",
                        is_ambiguous=False,
                        confidence=1.0,
                    )
                    _add_anchor(
                        text="Ayurvedic Pharmacopoeia of India",
                        kind=ProjectedAnchorKind.STATUTORY_ACT,
                        surface=bot.surface_term,
                        provenance="PCIM&H Pharmacopoeial Authority",
                        is_ambiguous=False,
                        confidence=0.90,
                    )
                    # Preserve ADR-011 by enumerating alternative candidate taxa with secondary confidence
                    for c in bot.candidate_species:
                        if c.binomial and c.binomial != explicit_binomial:
                            _add_anchor(
                                text=c.binomial,
                                kind=ProjectedAnchorKind.BOTANICAL_BINOMIAL,
                                surface=bot.surface_term,
                                provenance=f"ADR-011 Alternative Taxon ({bot.entity_id})",
                                is_ambiguous=True,
                                confidence=0.40,
                            )
                else:
                    # Generic inquiry (e.g. Brahmi without scientific specification)
                    species_names = [c.binomial for c in bot.candidate_species if c.binomial]
                    if species_names:
                        for sp in species_names:
                            _add_anchor(
                                text=sp,
                                kind=ProjectedAnchorKind.BOTANICAL_BINOMIAL,
                                surface=bot.surface_term,
                                provenance=f"ADR-011 Candidate Taxon ({bot.entity_id})",
                                is_ambiguous=True,
                                confidence=0.85,
                            )
                        _add_anchor(
                            text="ADR-011",
                            kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                            surface=bot.surface_term,
                            provenance="ADR-011 Botanical Ambiguity Governance",
                            is_ambiguous=True,
                            confidence=0.90,
                        )
                        _add_anchor(
                            text="Ayurvedic Pharmacopoeia of India",
                            kind=ProjectedAnchorKind.STATUTORY_ACT,
                            surface=bot.surface_term,
                            provenance="PCIM&H Pharmacopoeial Authority",
                            is_ambiguous=False,
                            confidence=0.90,
                        )
                        has_regulatory_context = any(
                            k in normalized_text.lower()
                            for k in [
                                "rule 158", "158b", "licen",
                                "नियम 158", "लाइसेंस",
                                "రూల్ 158", "లైసెన్స్",
                                "விதி 158", "உரிமம்",
                                "ನಿಯಮ 158", "ಪರವಾನಗಿ",
                                "ചട്ടം 158", "ലൈസൻസ്",
                            ]
                        )
                        if has_regulatory_context:
                            _add_anchor(
                                text="Rule 158B",
                                kind=ProjectedAnchorKind.STATUTORY_RULE,
                                surface=bot.surface_term,
                                provenance="The Drugs Rules, 1945",
                                is_ambiguous=False,
                                confidence=0.85,
                            )
                        warnings.append(
                            f"Botanical entity '{bot.vernacular_name}' maps to multiple distinct species "
                            f"({', '.join(species_names)}); all candidate taxa included in bilingual projection."
                        )
            elif bot.accepted_binomial:
                _add_anchor(
                    text=bot.accepted_binomial,
                    kind=ProjectedAnchorKind.BOTANICAL_BINOMIAL,
                    surface=bot.surface_term,
                    provenance=f"BotanicalTaxonomy ({bot.entity_id})",
                    is_ambiguous=False,
                    confidence=1.0,
                )

        # Step 4: Extract Legal Reference Anchors
        for ref in nlu.legal_references:
            if ref.is_ambiguous or not ref.is_verified_format or not ref.primary_number:
                # Rule: Never invent statutory sections or accept incomplete keywords
                warnings.append(
                    f"Statutory reference '{ref.surface_text}' is ambiguous or incomplete; "
                    "excluded from projection anchors."
                )
                continue

            # Determine anchor kind
            kind = ProjectedAnchorKind.OTHER
            if ref.provision_kind == LegalProvisionKind.SECTION:
                kind = ProjectedAnchorKind.STATUTORY_SECTION
            elif ref.provision_kind == LegalProvisionKind.RULE:
                kind = ProjectedAnchorKind.STATUTORY_RULE
            elif ref.provision_kind == LegalProvisionKind.ARTICLE:
                kind = ProjectedAnchorKind.INTERNATIONAL_ARTICLE
            elif ref.provision_kind == LegalProvisionKind.SCHEDULE:
                kind = ProjectedAnchorKind.SCHEDULE

            _add_anchor(
                text=ref.canonical_reference,
                kind=kind,
                surface=ref.surface_text,
                provenance=f"LegalReferenceExtractor ({ref.provision_kind.value})",
                is_ambiguous=False,
                confidence=1.0,
            )

            # Check if statutory instrument is verified
            # Rule: Never infer an Act solely from an ambiguous section number
            if ref.instrument_hint:
                act_kind = (
                    ProjectedAnchorKind.INTERNATIONAL_TREATY
                    if ref.instrument_hint in ("Convention on Biological Diversity", "WTO TRIPS Agreement", "Nagoya Protocol on ABS")
                    else ProjectedAnchorKind.STATUTORY_ACT
                )
                _add_anchor(
                    text=ref.instrument_hint,
                    kind=act_kind,
                    surface=ref.surface_text,
                    provenance=f"StatutoryInstrumentHint ({ref.instrument_hint})",
                    is_ambiguous=False,
                    confidence=0.95,
                )
                # Vernacular section-to-article disambiguation for international multilateral instruments
                if act_kind == ProjectedAnchorKind.INTERNATIONAL_TREATY and ref.provision_kind == LegalProvisionKind.SECTION:
                    art_ref = f"Article {ref.primary_number}"
                    _add_anchor(
                        text=art_ref,
                        kind=ProjectedAnchorKind.INTERNATIONAL_ARTICLE,
                        surface=ref.surface_text,
                        provenance=f"InternationalArticleDisambiguation ({ref.instrument_hint})",
                        is_ambiguous=False,
                        confidence=0.95,
                    )
                    # Also include canonical concepts for the disambiguated article
                    for concept in CANONICAL_PROVISION_CONCEPTS.get(art_ref, []):
                        _add_anchor(
                            text=concept,
                            kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                            surface=ref.surface_text,
                            provenance=f"CanonicalStatutoryConcept ({art_ref})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )

            # If canonical reference has verified statutory concepts, include them
            canonical_concepts = CANONICAL_PROVISION_CONCEPTS.get(ref.canonical_reference, [])
            for concept in canonical_concepts:
                _add_anchor(
                    text=concept,
                    kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                    surface=ref.surface_text,
                    provenance=f"CanonicalStatutoryConcept ({ref.canonical_reference})",
                    is_ambiguous=False,
                    confidence=0.95,
                )

        # Step 5: Protected Glossary Anchors
        for term in nlu.protected_terms:
            glossary_ids.add(term.category.value)
            canonical = term.canonical_term.strip()

            # Filter out terms that are already captured or too generic
            if canonical.lower() in seen_anchor_texts:
                continue

            # Determine appropriate anchor kind
            if term.category == GlossaryCategory.INTERNATIONAL_TREATIES:
                _add_anchor(
                    text=canonical,
                    kind=ProjectedAnchorKind.INTERNATIONAL_TREATY,
                    surface=term.surface_term,
                    provenance=f"ProtectedGlossary ({term.category.value})",
                    is_ambiguous=False,
                    confidence=0.95,
                )
            elif term.category == GlossaryCategory.INDIAN_ACTS_RULES:
                _add_anchor(
                    text=canonical,
                    kind=ProjectedAnchorKind.STATUTORY_ACT,
                    surface=term.surface_term,
                    provenance=f"ProtectedGlossary ({term.category.value})",
                    is_ambiguous=False,
                    confidence=0.95,
                )
            elif term.category in (
                GlossaryCategory.STATUTORY_TERMINOLOGY,
                GlossaryCategory.LEGAL_REFERENCES,
                GlossaryCategory.AYURVEDA_TERMINOLOGY,
            ):
                _add_anchor(
                    text=canonical,
                    kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                    surface=term.surface_term,
                    provenance=f"ProtectedGlossary ({term.category.value})",
                    is_ambiguous=False,
                    confidence=0.90,
                )
                # If term has a verified statutory source reference, extract section and act anchors
                if term.source_reference:
                    sec_match = re.search(r"\b(Section\s+\d+[A-Za-z]?(?:\([A-Za-z0-9]+\))*)(?:\b|(?<=\)))", term.source_reference, re.IGNORECASE)
                    if sec_match:
                        raw_sec = sec_match.group(1).strip()
                        # Normalize title case while preserving subclause parenthesis e.g. Section 3(p)
                        canon_sec = re.sub(r"\bsection\b", "Section", raw_sec, flags=re.IGNORECASE)
                        _add_anchor(
                            text=canon_sec,
                            kind=ProjectedAnchorKind.STATUTORY_SECTION,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                        for concept in CANONICAL_PROVISION_CONCEPTS.get(canon_sec, []):
                            _add_anchor(
                                text=concept,
                                kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                                surface=term.surface_term,
                                provenance=f"CanonicalStatutoryConcept ({canon_sec})",
                                is_ambiguous=False,
                                confidence=0.95,
                            )
                    rule_match = re.search(r"\b(Rule\s+\d+[A-Za-z]?(?:\([A-Za-z0-9]+\))*)\b", term.source_reference, re.IGNORECASE)
                    if rule_match:
                        canon_rule = rule_match.group(1).title()
                        _add_anchor(
                            text=canon_rule,
                            kind=ProjectedAnchorKind.STATUTORY_RULE,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                    page_match = re.search(r"\b(Page\s+\d+)\b", term.source_reference, re.IGNORECASE)
                    if page_match:
                        canon_page = page_match.group(1).title()
                        _add_anchor(
                            text=canon_page,
                            kind=ProjectedAnchorKind.STATUTORY_SECTION,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                        for concept in CANONICAL_PROVISION_CONCEPTS.get(canon_page, []):
                            _add_anchor(
                                text=concept,
                                kind=ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                                surface=term.surface_term,
                                provenance=f"CanonicalStatutoryConcept ({canon_page})",
                                is_ambiguous=False,
                                confidence=0.95,
                            )
                    if "Patents Act" in term.source_reference:
                        _add_anchor(
                            text="The Patents Act, 1970",
                            kind=ProjectedAnchorKind.STATUTORY_ACT,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                    elif "Biological Diversity Act" in term.source_reference:
                        _add_anchor(
                            text="The Biological Diversity Act, 2002",
                            kind=ProjectedAnchorKind.STATUTORY_ACT,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                    elif "Drugs and Cosmetics" in term.source_reference:
                        _add_anchor(
                            text="The Drugs and Cosmetics Act, 1940",
                            kind=ProjectedAnchorKind.STATUTORY_ACT,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )
                    elif "Ayurvedic Aahar Products" in term.source_reference:
                        _add_anchor(
                            text="Ayurvedic Aahar Products (PIB Delhi Press Release)",
                            kind=ProjectedAnchorKind.STATUTORY_ACT,
                            surface=term.surface_term,
                            provenance=f"ProtectedGlossarySourceRef ({term.source_reference})",
                            is_ambiguous=False,
                            confidence=0.95,
                        )

        # Step 6: Construct Final Projected Query String
        if anchors:
            # Sort anchors deterministically: Sections/Rules/Articles -> Acts/Treaties -> Legal Terms -> Botanical Binomials -> Other
            order_priority = {
                ProjectedAnchorKind.STATUTORY_SECTION: 1,
                ProjectedAnchorKind.STATUTORY_RULE: 2,
                ProjectedAnchorKind.INTERNATIONAL_ARTICLE: 3,
                ProjectedAnchorKind.SCHEDULE: 4,
                ProjectedAnchorKind.STATUTORY_ACT: 5,
                ProjectedAnchorKind.INTERNATIONAL_TREATY: 6,
                ProjectedAnchorKind.PROTECTED_LEGAL_TERM: 7,
                ProjectedAnchorKind.BOTANICAL_BINOMIAL: 8,
                ProjectedAnchorKind.OTHER: 9,
            }
            sorted_anchors = sorted(anchors, key=lambda a: (order_priority.get(a.kind, 99), a.anchor_text))
            anchor_strings = [a.anchor_text for a in sorted_anchors]
            projected_query = f"{normalized_text} ({', '.join(anchor_strings)})"
            has_projection = True
            notes = f"Projected {len(anchors)} verified anchors across {len(glossary_ids)} glossary categories."
        else:
            projected_query = normalized_text
            has_projection = False
            notes = "No verified statutory or botanical anchors detected; native query retained."

        return BilingualProjectionResult(
            original_query=nlu.original_query,
            normalized_query=normalized_text,
            normalized_retrieval_query=getattr(nlu, "normalized_retrieval_query", None) or normalized_text,
            projected_query=projected_query,
            source_language=detected_lang,
            target_retrieval_language=LanguageCode.ENGLISH,
            anchors=anchors,
            contributing_glossary_ids=sorted(list(glossary_ids)),
            warnings=warnings,
            has_projection=has_projection,
            projection_notes=notes,
        )

