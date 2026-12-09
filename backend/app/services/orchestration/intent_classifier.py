"""Intent classification for Phase 6 Multi-Source Orchestration.

Identifies relevant specialist capability domains from natural-language queries
using deterministic regex matching, domain vocabulary, and statutory synonyms.
"""

import re
from typing import Dict, List, Set

from backend.app.schemas.orchestrator import TaskType


class IntentClassifier:
    """Classifies user queries into one or more specialist TaskTypes."""

    # Domain keyword patterns
    CLASSIFICATION_PATTERNS = [
        r"\bclassif(?:y|ication)\b",
        r"\bdiagnostic\b",
        r"\bproprietary\b",
        r"\bpatent\s+or\s+proprietary\b",
        r"\bclassical\s+vs\s+patent\b",
        r"\bfirst\s+schedule\b",
        r"\bschedule\s+1\b",
        r"\bsection\s+3\(a\)\b",
        r"\bsection\s+3\(h\)\b",
        r"\basu\s+drug\b",
        r"\bayurvedic\s+drug\b",
        r"\bcosmetic\b",
        r"\bfssai\b",
        r"\bhealth\s+supplement\b",
        r"\bayush\s+license\b",
    ]

    ABS_PATTERNS = [
        r"\babs\b",
        r"\baccess\s+and\s+benefit[-\s]sharing\b",
        r"\bbiological\s+resource\b",
        r"\bnba\b",
        r"\bsbb\b",
        r"\bstate\s+biodiversity\s+board\b",
        r"\bnational\s+biodiversity\s+authority\b",
        r"\bform\s+(?:i|1|iii|3|ii|2)\b",
        r"\bsection\s+3\(1\)\b",
        r"\bsection\s+3\(2\)\b",
        r"\bsection\s+6\b",
        r"\bsection\s+7\b",
        r"\bbenefit[-\s]sharing\b",
        r"\bcommercial\s+utiliz(?:e|ation)\b",
        r"\bforeign\s+entity\b",
        r"\bforeign\s+company\b",
        r"\bforeign\s+invest(?:or|ment)\b",
        r"\bbiodiversity\s+act\s+(?:access|approval|permission|compliance|application|form|rule)\b",
    ]

    CLASSICAL_PATTERNS = [
        r"\bclassical\s+formulation\b",
        r"\btraditional\s+formulation\b",
        r"\bmonograph\b",
        r"\btrikatu\b",
        r"\btriphala\b",
        r"\bhingwashtak\b",
        r"\bsudarshana\b",
        r"\bchurna\b",
        r"\bghrita\b",
        r"\btaila\b",
        r"\bbhasma\b",
        r"\basava\b",
        r"\barishta\b",
        r"\bkwatha\b",
        r"\bvannari\b",
        r"\btreatise\b",
        r"\bcharaka\s+samhita\b",
        r"\bsushruta\s+samhita\b",
        r"\bashtanga\s+hridaya\b",
        r"\bsharngadhara\s+samhita\b",
        r"\bbhavaprakasha\b",
        r"\bsahasrayoga\b",
        r"\bayurvedic\s+formulary\b",
        r"\bafi\b",
        r"\bapi\b",
        r"\bfirst\s+schedule\s+text\b",
    ]

    PRIOR_ART_PATTERNS = [
        r"\bprior\s+art\b",
        r"\bprior-art\b",
        r"\bnovelty\b",
        r"\binventive\s+step\b",
        r"\bnon-obvious(?:ness)?\b",
        r"\banticipation\b",
        r"\bcomposition\s+overlap\b",
        r"\bingredient\s+overlap\b",
        r"\bexact\s+match\b",
        r"\bformulation\s+similarity\b",
        r"\bknown\s+recipe\b",
        r"\bpatentability\s+search\b",
    ]

    LEGAL_PATTERNS = [
        r"\bsection\s+3\(p\)\b",
        r"\bsection\s+3\(d\)\b",
        r"\bsection\s+3\(e\)\b",
        r"\bsection\s+2\(1\)\(j\)\b",
        r"\bsection\s+\d+\b",
        r"\bpatents?\s+act\b",
        r"\btkdl\b",
        r"\btraditional\s+knowledge\b",
        r"\bpatentable\b",
        r"\bpatentability\b",
        r"\bopposition\b",
        r"\brevocation\b",
        r"\baggregation\b",
        r"\bmere\s+admixture\b",
        r"\bsynerg(?:y|istic)\b",
        r"\bpenalt(?:y|ies)\b",
        r"\boffence\b",
        r"\bcriminal\b",
        r"\bcivil\b",
        r"\bstatut(?:e|ory)\b",
        r"\bprovisions?\b",
    ]

    INTERNATIONAL_PATTERNS = [
        r"\btrips\b",
        r"\bwipo\b",
        r"\bcbd\b",
        r"\bconvention\s+on\s+biological\s+diversity\b",
        r"\bnagoya\s+protocol\b",
        r"\barticle\s+27\b",
        r"\barticle\s+27\.3\(b\)\b",
        r"\bdoha\s+declaration\b",
        r"\binternational\s+treaty\b",
        r"\bforeign\s+patent\b",
        r"\bparis\s+convention\b",
        r"\bpct\b",
    ]

    COMPARATIVE_PATTERNS = [
        r"\bcompar(?:e|ative|ison)\b",
        r"\bversus\b",
        r"\bvs\.?\b",
        r"\bdifference\s+between\b",
        r"\bcontrast\b",
        r"\bharmoniz(?:e|ation)\b",
        r"\bboth\s+india\s+and\b",
        r"\bindian\s+and\s+international\b",
        r"\bindia\s+vs\b",
    ]

    BOTANICAL_PATTERNS = [
        r"\bbrahmi\b",
        r"\bshankhpushpi\b",
        r"\brasna\b",
        r"\bvidanga\b",
        r"\bdaruharidra\b",
        r"\bbala\b",
        r"\bsharapunkha\b",
        r"\bpunarnava\b",
        r"\bbacopa\s+monnieri\b",
        r"\bcentella\s+asiatica\b",
        r"\bconvolvulus\s+pluricaulis\b",
        r"\bclitoria\s+ternatea\b",
        r"\bbotanical\s+(?:identity|name|ambiguity)\b",
        r"\btaxonomic\b",
        r"\bbinomial\b",
    ]

    def __init__(self) -> None:
        # Compile patterns for performance
        self._compiled_classification = [re.compile(p, re.IGNORECASE) for p in self.CLASSIFICATION_PATTERNS]
        self._compiled_abs = [re.compile(p, re.IGNORECASE) for p in self.ABS_PATTERNS]
        self._compiled_classical = [re.compile(p, re.IGNORECASE) for p in self.CLASSICAL_PATTERNS]
        self._compiled_prior_art = [re.compile(p, re.IGNORECASE) for p in self.PRIOR_ART_PATTERNS]
        self._compiled_legal = [re.compile(p, re.IGNORECASE) for p in self.LEGAL_PATTERNS]
        self._compiled_international = [re.compile(p, re.IGNORECASE) for p in self.INTERNATIONAL_PATTERNS]
        self._compiled_comparative = [re.compile(p, re.IGNORECASE) for p in self.COMPARATIVE_PATTERNS]
        self._compiled_botanical = [re.compile(p, re.IGNORECASE) for p in self.BOTANICAL_PATTERNS]

    def classify_domains(self, query: str) -> List[TaskType]:
        """Identify which TaskTypes are relevant to the input query."""
        if not query or not query.strip():
            return []

        text = query.strip()
        matched: List[TaskType] = []

        is_comparative = any(p.search(text) for p in self._compiled_comparative)
        has_international = any(p.search(text) for p in self._compiled_international)

        if is_comparative:
            matched.append(TaskType.COMPARATIVE_RESEARCH)

        if has_international and not is_comparative:
            matched.append(TaskType.INTERNATIONAL_LEGAL_RESEARCH)

        if any(p.search(text) for p in self._compiled_classification):
            matched.append(TaskType.PRODUCT_CLASSIFICATION)

        if any(p.search(text) for p in self._compiled_abs):
            matched.append(TaskType.ABS_ASSESSMENT)

        if any(p.search(text) for p in self._compiled_classical):
            matched.append(TaskType.CLASSICAL_FORMULATION)

        if any(p.search(text) for p in self._compiled_prior_art):
            matched.append(TaskType.PRIOR_ART)

        if any(p.search(text) for p in self._compiled_botanical):
            matched.append(TaskType.BOTANICAL_DISAMBIGUATION)

        if any(p.search(text) for p in self._compiled_legal):
            matched.append(TaskType.LEGAL_RAG)

        # Fallback: if no specific domain matched, default to LEGAL_RAG
        if not matched:
            matched.append(TaskType.LEGAL_RAG)

        return matched

