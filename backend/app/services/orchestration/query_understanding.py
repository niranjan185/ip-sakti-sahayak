"""Query Understanding & Semantic Parameter Extraction for Phase 6 Orchestration.

Performs deterministic semantic query analysis, entity and parameter extraction,
preserves unconfirmed factual parameters (preventing hallucinated assumptions),
and detects botanical ambiguities and sovereign jurisdiction boundaries.
"""

import logging
import re
from typing import Any, Dict, List, Optional

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import QueryUnderstandingResult, TaskType
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService
from backend.app.services.orchestration.intent_classifier import IntentClassifier

logger = logging.getLogger(__name__)


class QueryUnderstandingService:
    """Extracts typed execution parameters and contextual domain constraints from user inquiries."""

    # Regex patterns for parameter extraction
    CITIZENSHIP_PATTERNS = {
        "INDIAN": [r"\bindian\s+citizen\b", r"\bindian\s+national\b", r"\bindian\s+applicant\b", r"\bindian\s+researcher\b"],
        "FOREIGN": [
            r"\bforeign\s+citizen\b",
            r"\bforeign\s+national\b",
            r"\bnon-indian\b",
            r"\bforeign\s+entity\b",
            r"\bforeign\s+company\b",
            r"\bforeign\s+multinational\b",
            r"\bmultinational\s+corporation\b",
            r"\bmnc\b",
            r"\bforeign\s+invest(?:or|ment)\b",
            r"\bincorporated\s+outside\s+india\b",
            r"\bforeign\s+controlled\b",
        ],
        "NRI": [r"\bnri\b", r"\bnon-resident\s+indian\b"],
    }

    ENTITY_PATTERNS = {
        "INDIVIDUAL": [r"\bindividual\b", r"\bperson\b", r"\bresearcher\b", r"\binventor\b", r"\bvaidya\b", r"\bpractitioner\b"],
        "COMPANY": [r"\bcompany\b", r"\bcorporate\b", r"\bcorporation\b", r"\benterprise\b", r"\bfirm\b", r"\bstartup\b", r"\bmanufacturer\b"],
        "RESEARCH_INSTITUTION": [r"\buniversity\b", r"\binstitute\b", r"\blaboratory\b", r"\br&d\s+center\b", r"\bacca?demic\b"],
    }

    FORMULATION_NAMES = [
        "trikatu",
        "triphala",
        "hingwashtak",
        "sudarshana",
        "chyawanprash",
        "sitopaladi",
        "talasadi",
        "brahmi ghrita",
        "ashwagandharishta",
        "arjunarishta",
    ]

    DOSAGE_FORMS = [
        "churna",
        "ghrita",
        "taila",
        "bhasma",
        "asava",
        "arishta",
        "kwatha",
        "vati",
        "gutika",
        "avaleha",
        "leha",
        "extract",
        "tablet",
        "capsule",
        "syrup",
        "ointment",
    ]

    COMMERCIAL_PATTERNS = {
        "commercial_utilization": [r"\bcommercial\b", r"\bsell\b", r"\bselling\b", r"\bmarket\b", r"\bmarketing\b", r"\bmanufactur\b"],
        "research_only": [r"\bresearch\s+only\b", r"\bpure\s+research\b", r"\bnon-commercial\b", r"\bacademic\s+study\b"],
        "export": [r"\bexport\b", r"\bforeign\s+export\b", r"\bship\s+abroad\b", r"\boverseas\b"],
    }

    def __init__(
        self,
        intent_classifier: Optional[IntentClassifier] = None,
        botanical_governance: Optional[BotanicalEntityGovernanceService] = None,
    ) -> None:
        self.intent_classifier = intent_classifier or IntentClassifier()
        self.botanical_governance = botanical_governance or BotanicalEntityGovernanceService()

    def understand_query(
        self,
        query: str,
        requested_jurisdiction: Optional[JurisdictionMode] = None,
        as_of_date: Optional[str] = None,
        initial_context: Optional[Dict[str, Any]] = None,
    ) -> QueryUnderstandingResult:
        """Analyze query, extract structured constraints, and isolate factual uncertainties."""
        if not query or not query.strip():
            raise ValueError("Query string cannot be empty or whitespace only.")

        raw_query = query.strip()
        if len(raw_query) > 2000:
            raise ValueError(f"Query length ({len(raw_query)} chars) exceeds maximum allowable 2000 characters.")

        normalized_query = " ".join(raw_query.lower().split())
        initial_context = initial_context or {}

        # 1. Detect domains
        detected_domains = self.intent_classifier.classify_domains(raw_query)

        # 2. Determine sovereign jurisdiction scope
        is_comparative = False
        if requested_jurisdiction:
            if isinstance(requested_jurisdiction, str):
                try:
                    jurisdiction = JurisdictionMode(requested_jurisdiction)
                except ValueError:
                    jurisdiction = JurisdictionMode.INDIA
            else:
                jurisdiction = requested_jurisdiction
            if jurisdiction == JurisdictionMode.COMPARATIVE:
                is_comparative = True
        elif TaskType.COMPARATIVE_RESEARCH in detected_domains:
            jurisdiction = JurisdictionMode.COMPARATIVE
            is_comparative = True
        elif TaskType.INTERNATIONAL_LEGAL_RESEARCH in detected_domains:
            jurisdiction = JurisdictionMode.INTERNATIONAL
        else:
            jurisdiction = JurisdictionMode.INDIA

        # 3. Extract applicant context
        applicant_context = self._extract_applicant_context(raw_query, initial_context)

        # 4. Extract formulation and botanical context
        formulation_context = self._extract_formulation_context(raw_query, initial_context)

        # 5. Extract commercial context
        commercial_context = self._extract_commercial_context(raw_query, initial_context)

        # 6. Extract temporal context
        temporal_context = as_of_date or self._extract_temporal_context(raw_query)

        # 7. Detect botanical multi-species ambiguities
        botanical_ambiguities = self._detect_botanical_ambiguities(raw_query, formulation_context)
        if botanical_ambiguities and TaskType.BOTANICAL_DISAMBIGUATION not in detected_domains:
            detected_domains.append(TaskType.BOTANICAL_DISAMBIGUATION)

        # 8. Identify missing information & conditional branch necessity
        missing_information: List[str] = []
        is_clarification_required = False
        clarification_prompt = None

        if TaskType.ABS_ASSESSMENT in detected_domains and not applicant_context.get("is_known", False):
            missing_information.append("Applicant nationality and entity legal personality (Indian vs Foreign entity)")
            clarification_prompt = (
                "To determine exact Biological Diversity Act compliance (Section 7 SBB intimation vs Section 3 NBA approval), "
                "please specify whether the applicant is an Indian citizen/domestic entity or a foreign national/entity with foreign participation."
            )

        if botanical_ambiguities:
            for amb in botanical_ambiguities:
                missing_information.append(
                    f"Botanical species ambiguity for '{amb.get('term')}': "
                    f"maps to multiple candidate species ({amb.get('candidates')})"
                )

        # 9. Synthesize user objective
        overall_objective = self._synthesize_objective(
            detected_domains=detected_domains,
            jurisdiction=jurisdiction,
            formulation_context=formulation_context,
            applicant_context=applicant_context,
            raw_query=raw_query,
        )

        return QueryUnderstandingResult(
            query=raw_query,
            normalized_query=normalized_query,
            overall_objective=overall_objective,
            detected_domains=detected_domains,
            jurisdiction=jurisdiction,
            is_comparative=is_comparative,
            applicant_context=applicant_context,
            formulation_context=formulation_context,
            commercial_context=commercial_context,
            temporal_context=temporal_context,
            missing_information=missing_information,
            is_clarification_required=is_clarification_required,
            clarification_prompt=clarification_prompt,
            botanical_ambiguities=botanical_ambiguities,
        )

    def _extract_applicant_context(self, query: str, initial_context: Dict[str, Any]) -> Dict[str, Any]:
        """Extract applicant parameters without assuming missing facts."""
        init_applicant = initial_context.get("applicant", {})
        if init_applicant.get("citizenship") and init_applicant.get("citizenship") != "UNKNOWN":
            return {
                "is_known": True,
                "citizenship": str(init_applicant.get("citizenship")),
                "entity_type": str(init_applicant.get("entity_type", "INDIVIDUAL")),
                "has_foreign_participation": bool(init_applicant.get("has_foreign_participation", False)),
            }

        # Check regex patterns in query text
        detected_cit = "UNKNOWN"
        for cit_key, patterns in self.CITIZENSHIP_PATTERNS.items():
            if any(re.search(p, query, re.IGNORECASE) for p in patterns):
                detected_cit = cit_key
                break

        detected_entity = "UNKNOWN"
        for ent_key, patterns in self.ENTITY_PATTERNS.items():
            if any(re.search(p, query, re.IGNORECASE) for p in patterns):
                detected_entity = ent_key
                break

        is_known = detected_cit != "UNKNOWN"
        has_foreign = detected_cit in ["FOREIGN", "NRI"]

        return {
            "is_known": is_known,
            "citizenship": detected_cit,
            "entity_type": detected_entity if detected_entity != "UNKNOWN" else ("INDIVIDUAL" if is_known else "UNKNOWN"),
            "has_foreign_participation": has_foreign,
        }

    def _extract_formulation_context(self, query: str, initial_context: Dict[str, Any]) -> Dict[str, Any]:
        """Extract formulation name, dosage form, and ingredient candidates."""
        formulation_name = initial_context.get("formulation_name")
        if not formulation_name:
            for name in self.FORMULATION_NAMES:
                if re.search(rf"\b{re.escape(name)}\b", query, re.IGNORECASE):
                    formulation_name = name.title()
                    break

        dosage_form = initial_context.get("dosage_form") or initial_context.get("modality")
        if not dosage_form:
            for df in self.DOSAGE_FORMS:
                if re.search(rf"\b{re.escape(df)}\b", query, re.IGNORECASE):
                    dosage_form = df.title()
                    break

        ingredients = list(initial_context.get("ingredients") or initial_context.get("ingredient_names") or [])

        return {
            "formulation_name": formulation_name,
            "dosage_form": dosage_form,
            "ingredients": ingredients,
        }

    def _extract_commercial_context(self, query: str, initial_context: Dict[str, Any]) -> Dict[str, Any]:
        """Extract commercial intent flags."""
        res = {
            "commercial_utilization": bool(initial_context.get("commercial_utilization", False)),
            "research_only": bool(initial_context.get("research_only", False)),
            "export": bool(initial_context.get("export", False)),
        }
        for key, patterns in self.COMMERCIAL_PATTERNS.items():
            if any(re.search(p, query, re.IGNORECASE) for p in patterns):
                res[key] = True

        # Default: if neither specified and commercial mentioned, mark commercial_utilization True
        return res

    def _extract_temporal_context(self, query: str) -> Optional[str]:
        """Extract point-in-time temporal date or year from query."""
        match = re.search(r"\b(20[0-2][0-9])\b", query)
        if match:
            year = match.group(1)
            return f"{year}-01-01"
        return None

    ENGLISH_STOPWORDS = {
        "and", "or", "the", "a", "an", "of", "in", "for", "with", "to", "at", "by", "from",
        "on", "is", "are", "was", "were", "what", "how", "explain", "research", "under",
        "patent", "patents", "act", "section", "indian", "international", "rule", "rules",
        "clause", "scope", "regulations", "prior", "art", "novelty", "query", "memory",
        "formulation", "containing", "about", "regarding", "traditional", "knowledge",
        "requirements", "issues", "filing", "company", "wants", "commercialize", "proprietary",
        "syrup", "who", "which", "where", "when", "why", "can", "could", "would", "should",
    }

    def _detect_botanical_ambiguities(
        self, query: str, formulation_context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Identify terms in query or ingredients that map to multiple candidate botanical species."""
        ambiguities: List[Dict[str, Any]] = []
        clean_tokens = [re.sub(r"[^\w\s]", "", t).lower().strip() for t in query.split()]
        checked_terms = set()

        candidates_to_check: List[str] = []

        # 1. Ingredients always checked
        for ing in formulation_context.get("ingredients", []):
            if isinstance(ing, str) and ing.strip():
                candidates_to_check.append(ing.lower().strip())
            elif isinstance(ing, dict) and "name" in ing and str(ing["name"]).strip():
                candidates_to_check.append(str(ing["name"]).lower().strip())

        # 2. Query tokens / bigrams that match known botanical indices directly
        for i, token in enumerate(clean_tokens):
            if token and len(token) >= 3 and token not in self.ENGLISH_STOPWORDS:
                # Check single token against exact indices
                if (
                    token in self.botanical_governance._sanskrit_index
                    or token in self.botanical_governance._binomial_index
                ):
                    candidates_to_check.append(token)

            # Check bigram
            if i < len(clean_tokens) - 1:
                bigram = f"{clean_tokens[i]} {clean_tokens[i+1]}"
                if (
                    bigram in self.botanical_governance._sanskrit_index
                    or bigram in self.botanical_governance._binomial_index
                ):
                    candidates_to_check.append(bigram)

        for candidate in candidates_to_check:
            if candidate in checked_terms:
                continue
            checked_terms.add(candidate)

            entities = self.botanical_governance.resolve_term(candidate)
            for ent in entities:
                amb_val = ent.ambiguity_status.value if hasattr(ent.ambiguity_status, "value") else str(ent.ambiguity_status)
                if (amb_val in ["MULTI_SPECIES_AMBIGUOUS", "AMBIGUOUS"] or len(ent.candidate_species) > 1) and len(ent.candidate_species) > 1:
                    species_list = [f"{c.binomial} ({', '.join(c.vernacular_names)})" for c in ent.candidate_species]
                    ambiguities.append({
                        "term": candidate,
                        "entity_id": ent.entity_id,
                        "sanskrit_name": ent.sanskrit_name,
                        "vernacular_name": ent.vernacular_name,
                        "candidates": species_list,
                        "clarification_prompt": f"'{candidate}' classically corresponds to multiple species: {', '.join(species_list)}. Please specify the intended botanical species.",
                    })

        return ambiguities

    def _synthesize_objective(
        self,
        detected_domains: List[TaskType],
        jurisdiction: JurisdictionMode,
        formulation_context: Dict[str, Any],
        applicant_context: Dict[str, Any],
        raw_query: str,
    ) -> str:
        """Synthesize human-readable objective string."""
        domain_names = [d.value.replace("_", " ").title() for d in detected_domains]
        form_name = formulation_context.get("formulation_name")
        applicant_desc = "unspecified applicant"
        if applicant_context.get("is_known"):
            applicant_desc = f"{applicant_context.get('citizenship')} {applicant_context.get('entity_type')}"

        jur_name = jurisdiction.value if hasattr(jurisdiction, "value") else str(jurisdiction)
        if len(detected_domains) == 1:
            return f"Execute {domain_names[0]} in {jur_name} jurisdiction for: {raw_query}"

        return (
            f"Multi-source legal and regulatory analysis ({', '.join(domain_names)}) "
            f"for {form_name or 'the subject matter'} under {jur_name} jurisdiction ({applicant_desc})."
        )
