"""Botanical and Ayurvedic formulation terminology recognition service.

Phase 7 — Task 7.1: Connects multilingual query terms to the canonical PCIM&H / BSI taxonomy,
strictly enforcing ADR-011 multi-species ambiguity preservation for Brahmi, Shankhapushpi, etc.
"""

from typing import Any, Dict, List, Optional, Set
from backend.app.schemas.classical_formulary import BotanicalAmbiguityStatus
from backend.app.schemas.multilingual import (
    BotanicalCandidateInfo,
    BotanicalEntityMatch,
    LanguageCode,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService


class BotanicalTerminologyRecognizer:
    """Recognizes botanical taxa and classical formulations across 6 languages while preserving ambiguity."""

    # Multilingual vernacular expansions mapping to canonical entity_ids
    VERNACULAR_TO_ENTITY_ID: Dict[str, str] = {
        # Ashwagandha (Withania somnifera) - Unambiguous
        "ashwagandha": "bot-ashwagandha",
        "asvagandha": "bot-ashwagandha",
        "asgandh": "bot-ashwagandha",
        "asgand": "bot-ashwagandha",
        "withania somnifera": "bot-ashwagandha",
        "withania": "bot-ashwagandha",
        "indian ginseng": "bot-ashwagandha",
        "winter cherry": "bot-ashwagandha",
        "अश्वगंधा": "bot-ashwagandha",
        "असगंध": "bot-ashwagandha",
        "అశ్వగంధ": "bot-ashwagandha",
        "పెన్నేరు": "bot-ashwagandha",
        "அஸ்வகந்தா": "bot-ashwagandha",
        "அமுக்கரா": "bot-ashwagandha",
        "ಅಶ್ವಗಂಧ": "bot-ashwagandha",
        "ಅಸಗದ್ದಿ": "bot-ashwagandha",
        "അശ്വഗന്ധ": "bot-ashwagandha",
        "അമുക്കുരം": "bot-ashwagandha",

        # Brahmi - MULTI-SPECIES AMBIGUOUS (Bacopa monnieri / Centella asiatica)
        "brahmi": "bot-brahmi",
        "brāhmī": "bot-brahmi",
        "jalbrahmi": "bot-brahmi",
        "mandukaparni": "bot-brahmi",
        "gotu kola": "bot-brahmi",
        "water hyssop": "bot-brahmi",
        "bacopa monnieri": "bot-brahmi",
        "herpestis monnieria": "bot-brahmi",
        "herpestis": "bot-brahmi",
        "centella asiatica": "bot-brahmi",
        "hydrocotyle asiatica": "bot-brahmi",
        "hydrocotyle": "bot-brahmi",
        "ब्राह्मी": "bot-brahmi",
        "मंडूकपर्णी": "bot-brahmi",
        "బ్రాహ్మి": "bot-brahmi",
        "సాంబరేణు": "bot-brahmi",
        "பிராமி": "bot-brahmi",
        "வல்லாரை": "bot-brahmi",
        "ಬ್ರಾಹ್ಮಿ": "bot-brahmi",
        "ಒಂದೆಲಗ": "bot-brahmi",
        "ബ്രഹ്മി": "bot-brahmi",
        "ബ്രാഹ്മി": "bot-brahmi",
        "മുത്തിൾ": "bot-brahmi",

        # Shankhapushpi - MULTI-SPECIES AMBIGUOUS (Convolvulus pluricaulis / Evolvulus alsinoides / Clitoria ternatea)
        "shankhapushpi": "bot-shankhapushpi",
        "śaṅkhapuṣpī": "bot-shankhapushpi",
        "convolvulus pluricaulis": "bot-shankhapushpi",
        "evolvulus alsinoides": "bot-shankhapushpi",
        "clitoria ternatea": "bot-shankhapushpi",
        "aparajita": "bot-shankhapushpi",
        "शंखपुष्पी": "bot-shankhapushpi",
        "अपराजिता": "bot-shankhapushpi",
        "శంఖపుష్పి": "bot-shankhapushpi",
        "శంఖుపువ్వు": "bot-shankhapushpi",
        "சங்குபுஷ்பி": "bot-shankhapushpi",
        "சங்குப்பூ": "bot-shankhapushpi",
        "ಶಂಖಪುಷ್ಪಿ": "bot-shankhapushpi",
        "ശംഖപുഷ്പി": "bot-shankhapushpi",

        # Guduchi / Giloy (Tinospora cordifolia) - Unambiguous
        "guduchi": "bot-guduchi",
        "giloy": "bot-guduchi",
        "giloe": "bot-guduchi",
        "tinospora cordifolia": "bot-guduchi",
        "गिलोय": "bot-guduchi",
        "गुडूची": "bot-guduchi",
        "తిప్పతీగ": "bot-guduchi",
        "சீந்தில்": "bot-guduchi",
        "ಅಮೃತ ಬಳ್ಳಿ": "bot-guduchi",
        "ചിറ്റമൃത്": "bot-guduchi",

        # Amalaki / Amla (Phyllanthus emblica) - Unambiguous
        "amalaki": "bot-amalaki",
        "amla": "bot-amalaki",
        "phyllanthus emblica": "bot-amalaki",
        "आंवला": "bot-amalaki",
        "ఉసిరి": "bot-amalaki",
        "நெல்லி": "bot-amalaki",
        "ನೆಲ್ಲಿಕಾಯಿ": "bot-amalaki",
        "നെല്ലിക്ക": "bot-amalaki",

        # Haritaki (Terminalia chebula) - Unambiguous
        "haritaki": "bot-haritaki",
        "harad": "bot-haritaki",
        "terminalia chebula": "bot-haritaki",
        "हरड़": "bot-haritaki",
        "కరక్కాయ": "bot-haritaki",
        "கடுக்காய்": "bot-haritaki",
        "ಅಳಲೆಕಾಯಿ": "bot-haritaki",
        "കടുക്ക": "bot-haritaki",
    }

    def __init__(
        self,
        governance_service: Optional[BotanicalEntityGovernanceService] = None,
    ) -> None:
        self.governance_service = governance_service or BotanicalEntityGovernanceService()

    def recognize_botanical_entities(self, query: str) -> List[BotanicalEntityMatch]:
        """Recognize botanical entities in user query and resolve multi-species ambiguity status.

        Invariants Enforced (ADR-011):
        1. When 'Brahmi' or 'Shankhapushpi' is recognized, ambiguity is flagged as MULTI_SPECIES_AMBIGUOUS.
        2. Candidate species binomials and taxonomy references are enumerated without forcing a singular taxon.
        3. Clarification prompt is attached.

        Args:
            query: Input user query text.

        Returns:
            List of BotanicalEntityMatch objects.
        """
        if not query:
            return []

        lower_query = query.lower()
        matched_entities: List[BotanicalEntityMatch] = []
        seen_entity_ids: Set[str] = set()

        # Step 1: Scan query against vernacular mapping
        for term, entity_id in self.VERNACULAR_TO_ENTITY_ID.items():
            if term in lower_query and entity_id not in seen_entity_ids:
                seen_entity_ids.add(entity_id)

                # Fetch governance record
                entity = self.governance_service.get_entity(entity_id)
                if not entity:
                    continue

                ambiguity_info = self.governance_service.check_ambiguity(entity_id)
                is_ambiguous = entity.ambiguity_status == BotanicalAmbiguityStatus.MULTI_SPECIES_AMBIGUOUS

                candidates = [
                    BotanicalCandidateInfo(
                        binomial=c.binomial,
                        authority=c.authority,
                        family=c.family,
                        vernacular_names=c.vernacular_names,
                    )
                    for c in entity.candidate_species
                ]

                matched_entities.append(
                    BotanicalEntityMatch(
                        surface_term=term,
                        entity_id=entity.entity_id,
                        sanskrit_name=entity.sanskrit_name,
                        vernacular_name=entity.vernacular_name,
                        accepted_binomial=entity.accepted_botanical_binomial if not is_ambiguous else None,
                        is_ambiguous=is_ambiguous,
                        ambiguity_status=entity.ambiguity_status.value,
                        candidate_species=candidates,
                        clarification_prompt=ambiguity_info.get("clarification_prompt") if is_ambiguous else None,
                    )
                )

        return matched_entities

