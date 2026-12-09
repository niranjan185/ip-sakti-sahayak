"""Query Semantic Analysis Service for Hybrid Graph-RAG.

Extracts:
- Jurisdiction mode (INDIA, INTERNATIONAL, COMPARATIVE) strictly preserving jurisdictional segregation.
- Query intent (amendment, administrative, formulation lineage, botanical, historical status).
- Explicit historical dates and temporal constraints.
- Structural entity and provision mentions.
"""

import logging
import re
from typing import List, Optional, Tuple

from backend.app.core.constants import JurisdictionMode
from backend.app.services.hybrid.models import (
    AnalyzedQuery,
    HybridRetrievalRequest,
    QueryIntent,
)

logger = logging.getLogger(__name__)


class QueryAnalyzer:
    """Analyzes user legal queries to extract retrieval constraints and routing criteria."""

    def analyze(self, query: str, request: Optional[HybridRetrievalRequest] = None) -> AnalyzedQuery:
        """Perform comprehensive query classification and constraint extraction."""
        clean_q = query.strip()
        norm_q = clean_q.lower()

        # 1. Jurisdiction Classification
        jurisdiction_mode = self._determine_jurisdiction(norm_q, request)

        # 2. Temporal Analysis (As-Of Date Extraction)
        as_of_date, has_temporal, temp_exprs = self._extract_temporal_constraints(clean_q, request)

        # 3. Mention Extractions
        instruments = self._extract_instrument_mentions(norm_q)
        provisions = self._extract_provision_mentions(clean_q)
        botanicals = self._extract_botanical_mentions(norm_q)
        formulations = self._extract_formulation_mentions(norm_q)

        # 4. Intent Classification
        intent = self._classify_intent(
            norm_q=norm_q,
            has_temporal=has_temporal,
            jurisdiction_mode=jurisdiction_mode,
            formulations=formulations,
            botanicals=botanicals,
        )

        return AnalyzedQuery(
            original_query=query,
            clean_query=clean_q,
            jurisdiction_mode=jurisdiction_mode,
            primary_intent=intent,
            as_of_date=as_of_date,
            has_explicit_temporal_constraint=has_temporal,
            temporal_expressions=temp_exprs,
            instrument_mentions=instruments,
            provision_mentions=provisions,
            botanical_mentions=botanicals,
            formulation_mentions=formulations,
        )

    def _determine_jurisdiction(self, norm_q: str, request: Optional[HybridRetrievalRequest]) -> JurisdictionMode:
        """Determine jurisdiction mode, prioritizing explicit request overrides."""
        if request and request.jurisdiction:
            return request.jurisdiction

        # Comparative keywords
        comp_keywords = [
            "compare", "comparison", "versus", " vs ", " vs. ", "difference between",
            "contrast", "international vs", "domestic vs", "both india and"
        ]
        is_comparative = any(kw in norm_q for kw in comp_keywords)

        # International instrument indicators
        intl_keywords = [
            "trips", "trips agreement", "cbd", "convention on biological diversity",
            "nagoya", "nagoya protocol", "gratk", "wipo gratk", "wipo", "wto",
            "pct", "budapest treaty", "us fda", "ema", "european medicines agency"
        ]
        has_intl = any(kw in norm_q for kw in intl_keywords)

        # Domestic Indian instrument indicators
        india_keywords = [
            "patents act", "indian patents", "bda", "biological diversity act",
            "drugs and cosmetics act", "dca", "drugs rules", "bd rules", "ayush",
            "nba", "sbb", "cgpdtm", "cdsco", "ayurveda aahar", "section 3(p)", "section 3(d)",
            "section 3(e)", "first schedule", "fssai"
        ]
        has_india = any(kw in norm_q for kw in india_keywords)

        if is_comparative or (has_india and has_intl):
            return JurisdictionMode.COMPARATIVE
        elif has_intl and not has_india:
            return JurisdictionMode.INTERNATIONAL
        else:
            return JurisdictionMode.INDIA

    def _extract_temporal_constraints(
        self,
        query: str,
        request: Optional[HybridRetrievalRequest],
    ) -> Tuple[Optional[str], bool, List[str]]:
        """Extract explicit historical as-of date from query or request."""
        # 1. Request override takes precedence
        if request and request.as_of_date:
            return request.as_of_date, True, [f"Request as_of_date: {request.as_of_date}"]

        expressions: List[str] = []

        # 2. Exact ISO Date pattern: YYYY-MM-DD
        iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", query)
        if iso_match:
            date_str = iso_match.group(1)
            expressions.append(iso_match.group(0))
            return date_str, True, expressions

        # 3. Natural language patterns
        patterns = [
            (r"\bas of (\d{4})\b", "{year}-01-01"),
            (r"\bin (\d{4})\b", "{year}-06-01"),
            (r"\bprior to (\d{4})\b", "{year}-01-01"),
            (r"\bbefore (\d{4})\b", "{year}-01-01"),
            (r"\bapplicable in (\d{4})\b", "{year}-06-01"),
            (r"\beffective in (\d{4})\b", "{year}-06-01"),
            (r"\bamended in (\d{4})\b", "{year}-06-01"),
        ]

        for regex, date_template in patterns:
            match = re.search(regex, query, re.IGNORECASE)
            if match:
                year = match.group(1)
                # Filter out provision numbers that look like years (e.g. Rule 1945)
                if int(year) >= 1900 and int(year) <= 2050:
                    expressions.append(match.group(0))
                    date_val = date_template.format(year=year)
                    return date_val, True, expressions

        return None, False, []

    def _extract_instrument_mentions(self, norm_q: str) -> List[str]:
        """Extract legal instrument names mentioned in query."""
        instruments = [
            "the patents act 1970", "patents act 1970", "patents act",
            "the biological diversity act 2002", "biological diversity act 2002", "biological diversity act", "bda 2002", "bda",
            "the biological diversity amendment act 2023", "biological diversity amendment act 2023", "bda 2023",
            "the drugs and cosmetics act 1940", "drugs and cosmetics act 1940", "drugs and cosmetics act", "dca 1940", "dca",
            "biological diversity rules 2024", "bd rules 2024", "bd rules",
            "biological diversity rules 2004", "bd rules 2004",
            "the drugs rules 1945", "drugs rules 1945", "drugs rules",
            "patents amendment rules 2024", "patent amendment rules 2024", "patent rules",
            "trips agreement", "trips",
            "convention on biological diversity", "cbd",
            "nagoya protocol", "nagoya",
            "wipo gratk treaty", "gratk treaty", "gratk",
        ]
        found = []
        for inst in instruments:
            if re.search(rf"\b{re.escape(inst)}\b", norm_q):
                found.append(inst)
        return found

    def _extract_provision_mentions(self, query: str) -> List[str]:
        """Extract section, rule, article, and form mentions."""
        provisions = []
        # Sections
        for m in re.finditer(r"\b(?:section|sec\.?)\s+(\d+[a-zA-Z]?(?:\([a-zA-Z0-9]+\))*)\b", query, re.IGNORECASE):
            provisions.append(m.group(0))
        # Rules
        for m in re.finditer(r"\b(?:rule)\s+(\d+[a-zA-Z]?(?:\([a-zA-Z0-9]+\))*)\b", query, re.IGNORECASE):
            provisions.append(m.group(0))
        # Articles
        for m in re.finditer(r"\b(?:article|art\.?)\s+(\d+[a-zA-Z]?(?:\([a-zA-Z0-9]+\))*)\b", query, re.IGNORECASE):
            provisions.append(m.group(0))
        # Forms
        for m in re.finditer(r"\b(?:form)\s+([0-9]+|[ivxlcdm]+)\b", query, re.IGNORECASE):
            provisions.append(m.group(0))
        return provisions

    def _extract_botanical_mentions(self, norm_q: str) -> List[str]:
        """Extract botanical terms mentioned in query."""
        botanicals = [
            "brahmi", "shankhapushpi", "daruharidra", "vidanga", "pashanabheda",
            "amalaki", "ashwagandha", "bibhitaki", "guduchi", "guggulu", "haritaki",
            "hingu", "katuki", "maricha", "nimba", "pippali", "shatavari", "shunthi",
            "tulasi", "vasaka", "yashtimadhu", "bacopa monnieri", "centella asiatica",
            "piper nigrum", "piper longum", "zingiber officinale", "terminalia chebula"
        ]
        found = []
        for bot in botanicals:
            if re.search(rf"\b{re.escape(bot)}\b", norm_q):
                found.append(bot)
        return found

    def _extract_formulation_mentions(self, norm_q: str) -> List[str]:
        """Extract classical formulation terms mentioned in query."""
        formulations = [
            "sitopaladi churna", "sitopaladi", "trikatu churna", "trikatu",
            "triphala churna", "triphala", "brahmi ghrita", "hingwashtaka churna",
            "pashanabhedadi churna", "sudarshana churna"
        ]
        found = []
        for form in formulations:
            if re.search(rf"\b{re.escape(form)}\b", norm_q):
                found.append(form)
        return found

    def _classify_intent(
        self,
        norm_q: str,
        has_temporal: bool,
        jurisdiction_mode: JurisdictionMode,
        formulations: List[str],
        botanicals: List[str],
    ) -> QueryIntent:
        """Classify primary query intent."""
        if jurisdiction_mode == JurisdictionMode.COMPARATIVE:
            return QueryIntent.CROSS_JURISDICTION_COMPARISON

        if any(k in norm_q for k in ["amend", "amended", "amendment", "repeal", "substituted by", "superseded"]):
            return QueryIntent.AMENDMENT_INQUIRY

        if has_temporal or any(k in norm_q for k in ["was in force", "was applicable", "legal status in"]):
            return QueryIntent.HISTORICAL_STATUS

        if any(k in norm_q for k in ["authority", "administer", "competent authority", "nba", "sbb", "cgpdtm", "cdsco", "controller"]):
            return QueryIntent.ADMINISTRATIVE_GOVERNANCE

        if formulations or any(k in norm_q for k in ["classical formulation", "treatise", "sarangadhara", "charaka", "monograph"]):
            return QueryIntent.FORMULATION_LINEAGE

        if botanicals or any(k in norm_q for k in ["biological resource", "cultivated", "access and benefit", "abs"]):
            return QueryIntent.BOTANICAL_REGULATORY

        return QueryIntent.GENERAL_LEGAL_QUERY
