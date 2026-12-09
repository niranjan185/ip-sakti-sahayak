"""Botanical entity governance service.

Implements canonical normalization, multi-species ambiguity resolution, and source-grounded
entity tracking according to PCIM&H pharmacopoeial standards and BSI taxonomy checklists.
Enforces the disambiguation invariant in ADR-011: Never silently resolve ambiguous classical
plant names that map to multiple distinct botanical species.
"""

import json
import logging
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.classical_formulary import (
    BotanicalAmbiguityStatus,
    BotanicalCandidate,
    BotanicalEntity,
    VerificationStatus,
)

logger = logging.getLogger(__name__)


def normalize_text(text: str) -> str:
    """Normalize text by stripping diacritics, punctuation, and extra whitespace, and lowercasing."""
    if not text:
        return ""
    # Decompose unicode characters (e.g., ā -> a + macron)
    nfkd = unicodedata.normalize("NFKD", text)
    # Filter out combining diacritical marks
    ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))
    # Keep alphanumeric characters and spaces
    cleaned = "".join(c.lower() if c.isalnum() or c.isspace() else " " for c in ascii_text)
    return " ".join(cleaned.split())


class BotanicalEntityGovernanceService:
    """Canonical governance service for Ayurvedic botanical nomenclature and ambiguity handling."""

    def __init__(self, taxonomy_path: Optional[str] = None):
        settings = get_settings()
        default_path = settings.BASE_DIR / "data" / "taxonomy" / "botanical_entities.json"
        self.taxonomy_path = Path(taxonomy_path) if taxonomy_path else default_path
        self.authority_hierarchy: Dict[str, Any] = {}
        self.governance_policy: Dict[str, Any] = {}
        self._entities_by_id: Dict[str, BotanicalEntity] = {}
        self._sanskrit_index: Dict[str, List[str]] = {}  # normalized name -> list of entity_ids
        self._binomial_index: Dict[str, List[str]] = {}  # normalized binomial -> list of entity_ids
        self._load_taxonomy()

    def _load_taxonomy(self) -> None:
        """Load and index the botanical taxonomy dataset."""
        if not self.taxonomy_path.exists():
            logger.warning("Botanical entities taxonomy file not found at %s", self.taxonomy_path)
            return

        with open(self.taxonomy_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.authority_hierarchy = data.get("authority_hierarchy", {})
        self.governance_policy = data.get("governance_policy", {})

        for item in data.get("entities", []):
            entity = BotanicalEntity(**item)
            self._entities_by_id[entity.entity_id] = entity

            # Index primary Sanskrit name
            norm_sanskrit = normalize_text(entity.sanskrit_name)
            if entity.entity_id not in self._sanskrit_index.setdefault(norm_sanskrit, []):
                self._sanskrit_index[norm_sanskrit].append(entity.entity_id)

            # Index recognized synonyms
            for syn in entity.recognized_synonyms:
                norm_syn = normalize_text(syn)
                if norm_syn and entity.entity_id not in self._sanskrit_index.setdefault(norm_syn, []):
                    self._sanskrit_index[norm_syn].append(entity.entity_id)

            # Index accepted botanical binomial if present
            if entity.accepted_botanical_binomial:
                norm_bin = normalize_text(entity.accepted_botanical_binomial)
                if entity.entity_id not in self._binomial_index.setdefault(norm_bin, []):
                    self._binomial_index[norm_bin].append(entity.entity_id)

            # Index candidate species binomials and vernacular names
            for cand in entity.candidate_species:
                norm_cand_bin = normalize_text(cand.binomial)
                if entity.entity_id not in self._binomial_index.setdefault(norm_cand_bin, []):
                    self._binomial_index[norm_cand_bin].append(entity.entity_id)
                for vern in cand.vernacular_names:
                    norm_vern = normalize_text(vern)
                    if norm_vern and entity.entity_id not in self._sanskrit_index.setdefault(norm_vern, []):
                        self._sanskrit_index[norm_vern].append(entity.entity_id)

            # Index vernacular name
            norm_vernacular = normalize_text(entity.vernacular_name)
            for part in norm_vernacular.split("/"):
                part_clean = part.strip()
                if part_clean and entity.entity_id not in self._sanskrit_index.setdefault(part_clean, []):
                    self._sanskrit_index[part_clean].append(entity.entity_id)

    def get_entity(self, entity_id: str) -> Optional[BotanicalEntity]:
        """Fetch entity by exact entity_id."""
        return self._entities_by_id.get(entity_id)

    def resolve_by_sanskrit_name(self, name: str) -> List[BotanicalEntity]:
        """Resolve entities matching a Sanskrit name or recognized synonym."""
        norm = normalize_text(name)
        entity_ids = self._sanskrit_index.get(norm, [])
        return [self._entities_by_id[eid] for eid in entity_ids if eid in self._entities_by_id]

    def resolve_by_binomial(self, binomial: str) -> List[BotanicalEntity]:
        """Resolve entities matching a scientific botanical binomial."""
        norm = normalize_text(binomial)
        entity_ids = self._binomial_index.get(norm, [])
        return [self._entities_by_id[eid] for eid in entity_ids if eid in self._entities_by_id]

    def resolve_term(self, term: str) -> List[BotanicalEntity]:
        """Broad resolution across Sanskrit names, synonyms, vernacular terms, and scientific binomials."""
        norm = normalize_text(term)
        matched_ids = set()

        # Check Sanskrit index
        if norm in self._sanskrit_index:
            matched_ids.update(self._sanskrit_index[norm])

        # Check binomial index
        if norm in self._binomial_index:
            matched_ids.update(self._binomial_index[norm])

        # Partial token match if no exact match found
        if not matched_ids:
            for key, eids in self._sanskrit_index.items():
                if norm in key or key in norm:
                    matched_ids.update(eids)
            for key, eids in self._binomial_index.items():
                if norm in key or key in norm:
                    matched_ids.update(eids)

        return [self._entities_by_id[eid] for eid in matched_ids if eid in self._entities_by_id]

    def check_ambiguity(self, entity_id_or_name: str) -> Dict[str, Any]:
        """Evaluate botanical identity ambiguity and return candidate species or disambiguation advice.

        Enforces the ADR-011 Disambiguation Invariant:
        Returns explicit candidate species and prompts for user clarification rather than
        silently picking a single taxon.
        """
        entity = self.get_entity(entity_id_or_name)
        if not entity:
            matches = self.resolve_term(entity_id_or_name)
            if matches:
                entity = matches[0]

        if not entity:
            return {
                "term": entity_id_or_name,
                "found": False,
                "is_ambiguous": False,
                "ambiguity_status": BotanicalAmbiguityStatus.UNRESOLVED.value,
                "message": f"Botanical entity '{entity_id_or_name}' not found in registered PCIM&H / BSI taxonomy.",
                "candidates": [],
                "clarification_required": False,
            }

        is_ambiguous = entity.ambiguity_status == BotanicalAmbiguityStatus.MULTI_SPECIES_AMBIGUOUS
        candidates = [c.model_dump() for c in entity.candidate_species]

        if is_ambiguous:
            candidate_names = [f"{c.binomial} {c.authority or ''}".strip() for c in entity.candidate_species]
            message = (
                f"Classical taxon '{entity.sanskrit_name}' ({entity.vernacular_name}) has MULTI-SPECIES AMBIGUITY. "
                f"In Ayurvedic literature and raw drug trade, it maps to multiple distinct botanical taxa: "
                f"{', '.join(candidate_names)}. For patent novelty or Biological Diversity Act (ABS) compliance, "
                f"the exact botanical binomial must be specified."
            )
            clarification_prompt = (
                f"Does your formulation or query refer to { ' or '.join([c.binomial for c in entity.candidate_species]) }?"
            )
        else:
            message = (
                f"Classical taxon '{entity.sanskrit_name}' maps unambiguously to accepted botanical binomial "
                f"'{entity.accepted_botanical_binomial}' ({entity.botanical_family}) per PCIM&H / BSI standards."
            )
            clarification_prompt = ""

        return {
            "term": entity_id_or_name,
            "found": True,
            "entity_id": entity.entity_id,
            "sanskrit_name": entity.sanskrit_name,
            "vernacular_name": entity.vernacular_name,
            "is_ambiguous": is_ambiguous,
            "ambiguity_status": entity.ambiguity_status.value,
            "accepted_botanical_binomial": entity.accepted_botanical_binomial,
            "botanical_family": entity.botanical_family,
            "candidates": candidates,
            "clarification_required": is_ambiguous,
            "clarification_prompt": clarification_prompt,
            "message": message,
            "pcimh_source_ref": entity.pcimh_source_ref,
            "bsi_source_ref": entity.bsi_source_ref,
            "verification_status": entity.verification_status.value,
        }

    def list_all_entities(self) -> List[BotanicalEntity]:
        """Return all cataloged botanical entities."""
        return list(self._entities_by_id.values())

    def list_ambiguous_entities(self) -> List[BotanicalEntity]:
        """Return all cataloged botanical entities flagged as MULTI_SPECIES_AMBIGUOUS."""
        return [
            e for e in self._entities_by_id.values()
            if e.ambiguity_status == BotanicalAmbiguityStatus.MULTI_SPECIES_AMBIGUOUS
        ]
