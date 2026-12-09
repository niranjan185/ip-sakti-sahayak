"""Prior-art evidence formatter and statutory context provider.

Constructs canonical citations for retrieved classical monographs, attaches relevant
statutory patent provisions (Section 3(p), 3(e), 3(d)), and standardizes disclaimers.
"""

from typing import List

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.schemas.classical_retrieval import ClassicalCitation
from backend.app.services.classical_retrieval.classical_citation_formatter import ClassicalCitationFormatter
from backend.app.services.prior_art.novelty_safety_guard import (
    CORPUS_LIMITATION_DISCLAIMER,
    MANDATORY_PRIOR_ART_DISCLAIMER,
)


class PriorArtEvidenceFormatter:
    """Formats classical monograph citations and statutory patent context."""

    STATUTORY_PROVISIONS = [
        (
            "Section 3(p), Patents Act, 1970",
            "Excludes from patentability 'an invention which in effect, is traditional knowledge or which is an "
            "aggregation or duplication of known properties of traditionally known component or components'. "
            "Classical formulation documentation in PCIM&H pharmacopoeias and First Schedule DCA 1940 texts constitutes "
            "anticipatory prior art under this provision.",
        ),
        (
            "Section 3(e), Patents Act, 1970",
            "Excludes 'a substance obtained by a mere admixture resulting only in the aggregation of the properties "
            "of the components thereof or a process for producing such substance'. For polyherbal mixtures, IPO guidelines "
            "require empirical demonstration of synergistic interaction beyond additive properties of individual herbs.",
        ),
        (
            "Section 3(d), Patents Act, 1970",
            "Excludes the mere discovery of a new form of a known substance without demonstrable enhancement of efficacy, "
            "or mere new use of a known substance/combination.",
        ),
        (
            "IPO Guidelines on Traditional Knowledge (2012)",
            "Mandates examination of Ayurvedic patent claims against public classical literature (API, AFI, Charaka, "
            "Sushruta, Sarangadhara) to identify known therapeutic combinations, traditional processing methods, and "
            "dosage forms prior to assessing novelty and inventive step.",
        ),
    ]

    @classmethod
    def format_citation(cls, record: ClassicalFormulationRecord) -> ClassicalCitation:
        """Format canonical citation for an approved classical formulation monograph."""
        return ClassicalCitationFormatter.format_citation(record)

    @classmethod
    def get_statutory_context(cls) -> List[str]:
        """Return standardized statutory patent context notes."""
        return [f"{title}: {desc}" for title, desc in cls.STATUTORY_PROVISIONS]

    @classmethod
    def get_evidentiary_limitations(cls) -> List[str]:
        """Return explicit statements of evidentiary scope and unindexed sources."""
        return [
            "Current prior-art index is limited to 7 verified reference monographs from API Part-II, Vol. I and AFI Part-I.",
            "Unindexed classical literature (e.g. remaining 53 First Schedule DCA 1940 treatises, unverified vernacular texts) must be searched independently.",
            "International patent office registries (USPTO, EPO, WIPO PATENTSCOPE, JPO) and scientific journals are not searched by this endpoint.",
            "TKDL confidential databases are strictly excluded per repository policy and ADR-011.",
        ]

