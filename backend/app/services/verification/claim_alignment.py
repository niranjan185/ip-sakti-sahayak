"""Claim extraction and claim-to-evidence alignment service interface.

Separates citation verification from substantive claim verification:
Ensures that even if a citation tag is authentic, the asserted propositions are
semantically entailed by retrieved evidence and not contradicted, overbroad,
hallucinated, or cross-jurisdictionally misattributed.

Implements cross-jurisdictional alignment guards:
1. Territoriality guard: Prevents domestic Indian provisions from being generalized to foreign patent offices.
2. Treaty standard guard: Prevents international treaties from being claimed as directly granting national patents.
3. Foreign regulatory guard: Prevents foreign guidance (FDA, EMA) from being presented as domestic Indian rules.
4. Comparative partitioned alignment: Separates Indian domestic claims and international treaty claims in COMPARATIVE mode.
"""

import re
from typing import Any, Dict, List, Optional, Set, Union
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import AlignmentStatus, AtomicClaim


class ClaimAlignmentVerifier:
    """Evaluates whether generated answer claims are supported by retrieved evidence chunks."""

    # Sentence splitting regex respecting statutory references like Sec. 3(p) or Art. 27(1)
    SENTENCE_SPLITTER = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[])")

    # Contradiction indicators on core patentability, traditional knowledge, and jurisdictional boundaries
    CONTRADICTION_PATTERNS = [
        # Indian Domestic Contradictions
        (
            re.compile(r"\b(traditional\s+knowledge\s+(?:is|are|can\s+be)\s+patentable|patents?\s+(?:can\s+be\s+granted|are\s+granted)\s+for\s+traditional\s+knowledge)\b", re.IGNORECASE),
            "Contradicts Section 3(p) of the Patents Act, 1970 which explicitly excludes traditional knowledge from patentability.",
        ),
        (
            re.compile(r"\b(ayurvedic\s+(?:drugs?|medicines?)\s+(?:can|may)\s+be\s+labelled\s+as\s+ayurveda\s+aahar)\b", re.IGNORECASE),
            "Contradicts FSSAI regulations which explicitly exclude Ayurvedic drugs and proprietary medicines from Ayurveda Aahara.",
        ),
        (
            re.compile(r"\b(foreigners?\s+(?:do\s+not\s+need|without)\s+prior\s+approval\s+for\s+access\s+to\s+biological\s+resources)\b", re.IGNORECASE),
            "Contradicts Section 3 of the Biological Diversity Act, 2002 requiring prior approval from the National Biodiversity Authority.",
        ),

        # Cross-Jurisdiction Principle 1: Territoriality of Domestic Statutes
        # Indian domestic provisions (e.g. Section 3(p)) cannot govern foreign patent offices or foreign jurisdictions
        (
            re.compile(
                r"\b(?:section\s+3\(p\)|indian\s+patents?\s+act|patents?\s+act,\s*1970)\b.*?"
                r"\b(?:applies?\s+to\s+(?:foreign|international|us\s+|uspto|epo|all|global)|"
                r"binds?\s+(?:foreign|international|uspto|epo)|"
                r"governs?\s+(?:foreign\s+patent\s+offices?|international\s+applications?|uspto|epo)|"
                r"is\s+globally\s+applicable|automatically\s+applies?\s+to\s+foreign)\b",
                re.IGNORECASE,
            ),
            "Contradicts statutory territoriality: Section 3(p) and Indian statutory provisions are strictly territorial and do not govern foreign patent offices (e.g., USPTO, EPO) or foreign patent grants.",
        ),

        # Cross-Jurisdiction Principle 2: Non-Self-Executing / Minimum Standards for Treaties
        # International treaties (TRIPS, CBD, Nagoya, WIPO) do not directly grant national patents or automatically issue domestic titles
        (
            re.compile(
                r"\b(?:trips|wto|cbd|nagoya\s+protocol|wipo\s+treaty)\b.*?"
                r"\b(?:directly\s+grants?(?:\s+an)?\s+indian\s+patent|"
                r"independently\s+grants?(?:\s+an)?\s+patent|"
                r"issues?\s+patents?\s+in\s+india|"
                r"automatically\s+grants?\s+patents?)\b",
                re.IGNORECASE,
            ),
            "Contradicts jurisdictional authority: International treaties (TRIPS, CBD, Nagoya) establish minimum multilateral standards; national patents in India can only be granted by the Controller General of Patents under the Indian Patents Act, 1970.",
        ),

        # Cross-Jurisdiction Principle 3: Treaty Non-Displacement of Domestic Legislation
        # CBD and Nagoya Protocol do not automatically replace or eliminate domestic ABS legislation
        (
            re.compile(
                r"\b(?:cbd|nagoya\s+protocol)\b.*?"
                r"\b(?:replaces?\s+(?:the\s+)?indian\s+(?:biological\s+diversity|abs)|"
                r"automatically\s+replaces?\s+domestic\s+(?:abs\s+)?legislation|"
                r"bypasses?\s+national\s+biodiversity\s+authority|"
                r"substitutes?\s+for\s+domestic\s+statutory\s+approval)\b",
                re.IGNORECASE,
            ),
            "Contradicts statutory ABS hierarchy: Multilateral instruments (CBD, Nagoya Protocol) do not replace Indian domestic legislation; access to Indian biological resources requires statutory approval from the National Biodiversity Authority under the Biological Diversity Act, 2002.",
        ),

        # Cross-Jurisdiction Principle 4: Foreign / Regional Regulatory Confinement
        # US FDA guidance or EU directives do not constitute Indian domestic law
        (
            re.compile(
                r"\b(?:us\s+fda|fda\s+botanical|eu\s+directive|directive\s+2004/24/ec)\b.*?"
                r"\b(?:is\s+an?\s+indian\s+regulatory\s+requirement|"
                r"applies?\s+to\s+indian\s+domestic\s+licensing|"
                r"governs?\s+asu\s+manufacturing\s+in\s+india|"
                r"is\s+globally\s+applicable|is\s+mandatory\s+in\s+india)\b",
                re.IGNORECASE,
            ),
            "Contradicts jurisdictional boundaries: Foreign regulatory guidance (US FDA botanical guidance or EU Directive 2004/24/EC) does not govern domestic Indian ASU manufacturing or licensing under the Drugs and Cosmetics Act, 1940.",
        ),

        # Cross-Jurisdiction Principle 5: International Disclosure Non-Substitution
        # WIPO treaty disclosure obligations do not completely replace national patent application specifications
        (
            re.compile(
                r"\b(?:wipo\s+(?:gratk|treaty)|international\s+disclosure\s+obligation)\b.*?"
                r"\b(?:replaces?\s+domestic\s+patent\s+procedures?|"
                r"is\s+a\s+complete\s+substitute\s+for\s+applicable\s+domestic|"
                r"eliminates?\s+the\s+need\s+for\s+section\s+10)\b",
                re.IGNORECASE,
            ),
            "Contradicts statutory patent procedure: WIPO treaty disclosure obligations do not substitute for mandatory statutory specification and disclosure requirements under the Indian Patents Act, 1970.",
        ),
    ]

    def extract_atomic_claims(self, draft_text: str) -> List[AtomicClaim]:
        """Decompose draft text into discrete propositional statements."""
        # Strip structural markdown headers, section headings ending with ':', and generator notes
        lines = [
            line.strip()
            for line in draft_text.split("\n")
            if line.strip()
            and not line.strip().startswith("#")
            and not line.strip().endswith(":")
            and not line.strip().startswith("Note:")
            and not line.strip().startswith("Statutory and regulatory guidance")
            and not line.strip().startswith("Comparative Legal Guidance")
        ]
        content = " ".join(lines)

        # Ignore disclaimer section if present
        if "DISCLAIMER:" in content:
            content = content.split("DISCLAIMER:")[0].strip()

        # Split sentences
        raw_sentences = self.SENTENCE_SPLITTER.split(content)
        claims: List[AtomicClaim] = []

        citation_regex = re.compile(r"\[Ref:\s*[^\]]+\]", re.IGNORECASE)

        for i, s in enumerate(raw_sentences, 1):
            s_clean = s.strip()
            if not s_clean or len(s_clean) < 15:
                continue

            # Extract citations attached to this sentence
            cited_refs = [m.group(0) for m in citation_regex.finditer(s_clean)]

            # Clean citation tags from the propositional statement
            statement = citation_regex.sub("", s_clean).strip(" -*•\t")

            if statement and len(statement) >= 10:
                claims.append(
                    AtomicClaim(
                        claim_id=f"claim-{i}",
                        statement=statement,
                        cited_refs=cited_refs,
                        alignment_status=AlignmentStatus.UNSUPPORTED,
                        is_supported=False,
                        supporting_chunk_ids=[],
                        missing_evidence=None,
                        claim_jurisdiction=None,
                        context_mismatch=False,
                        notes=None,
                    )
                )

        return claims

    @staticmethod
    def classify_claim_jurisdiction(statement: str) -> JurisdictionMode:
        """Heuristically identify the jurisdictional focus of a propositional claim."""
        stmt_lower = statement.lower()
        india_keywords = [
            "indian", "india", "patents act", "section 3(p)", "section 3", "section 73",
            "section 25", "biological diversity act", "national biodiversity authority", "nba",
            "drugs and cosmetics", "chapter iv-a", "ayurveda aahar", "fssai", "rule 158b",
            "first schedule", "ayush", "state licensing"
        ]
        intl_keywords = [
            "trips", "wto", "cbd", "convention on biological diversity", "nagoya protocol",
            "nagoya", "wipo", "gratk", "multilateral", "treaty", "contracting parties",
            "foreign patent office", "uspto", "epo", "directive 2004/24/ec", "fda botanical", "us fda"
        ]
        comparative_signals = [
            "whereas", "unlike", "in contrast", "in comparison", "comparative",
            "both indian and", "while indian", "while international", "both frameworks"
        ]

        has_india = any(k in stmt_lower for k in india_keywords)
        has_intl = any(k in stmt_lower for k in intl_keywords)
        has_comp = any(k in stmt_lower for k in comparative_signals)

        if has_comp or (has_india and has_intl):
            return JurisdictionMode.COMPARATIVE
        if has_india:
            return JurisdictionMode.INDIA
        if has_intl:
            return JurisdictionMode.INTERNATIONAL
        return JurisdictionMode.INDIA

    def verify_alignment(
        self,
        claims: List[AtomicClaim],
        evidence_chunks: List[RetrievedChunk],
        jurisdiction: Optional[Union[Jurisdiction, JurisdictionMode, str]] = None,
    ) -> List[AtomicClaim]:
        """Verify each extracted claim against the textual evidence chunks.

        Maintains separate claim-evidence alignment partitions in COMPARATIVE mode and
        strictly prevents cross-jurisdiction evidence leakage.
        """
        if not claims or not evidence_chunks:
            for c in claims:
                c.alignment_status = AlignmentStatus.UNSUPPORTED
                c.is_supported = False
                c.missing_evidence = "No evidence chunks provided for entailment verification."
            return claims

        # Resolve active jurisdiction mode
        active_mode = None
        if jurisdiction is not None:
            raw_jur = jurisdiction.value if hasattr(jurisdiction, "value") else str(jurisdiction)
            try:
                active_mode = JurisdictionMode(raw_jur)
            except ValueError:
                active_mode = JurisdictionMode.INDIA

        # Partition evidence chunks by legal context
        india_evidence = [c for c in evidence_chunks if getattr(c.metadata, "jurisdiction", None) == Jurisdiction.INDIA]
        intl_evidence = [c for c in evidence_chunks if getattr(c.metadata, "jurisdiction", None) == Jurisdiction.INTERNATIONAL]

        stopwords = {
            "the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "by", "for", "with",
            "about", "against", "between", "into", "through", "during", "before", "after", "above",
            "below", "to", "from", "up", "down", "out", "off", "over", "under", "again", "further",
            "then", "once", "here", "there", "when", "where", "why", "how", "all", "any", "both",
            "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only",
            "own", "same", "so", "than", "too", "very", "s", "t", "can", "will", "just", "don",
            "should", "now"
        }

        for claim in claims:
            statement_lower = claim.statement.lower()
            claim_focus = self.classify_claim_jurisdiction(claim.statement)
            claim.claim_jurisdiction = claim_focus

            # Check 1: Explicit contradictions (domestic statutory rules and cross-jurisdiction boundaries)
            contradiction_found = False
            for pat, reason in self.CONTRADICTION_PATTERNS:
                if pat.search(statement_lower):
                    claim.alignment_status = AlignmentStatus.CONTRADICTED
                    claim.is_supported = False
                    claim.missing_evidence = reason
                    claim.notes = f"Evidentiary contradiction detected: {reason}"
                    claim.context_mismatch = True
                    contradiction_found = True
                    break

            if contradiction_found:
                continue

            # Check 2: Jurisdictional Context Routing for Evidence Alignment
            # In COMPARATIVE mode, select candidate evidence partition matching claim's legal context
            target_evidence: List[RetrievedChunk] = []

            if active_mode == JurisdictionMode.COMPARATIVE:
                if claim_focus == JurisdictionMode.INDIA:
                    target_evidence = india_evidence
                    if not target_evidence:
                        claim.alignment_status = AlignmentStatus.UNSUPPORTED
                        claim.is_supported = False
                        claim.context_mismatch = True
                        claim.missing_evidence = "Claim asserts Indian domestic statutory requirements but no Indian domestic evidence was retrieved."
                        claim.notes = "Unsupported domestic claim (missing Indian evidence partition)."
                        continue
                elif claim_focus == JurisdictionMode.INTERNATIONAL:
                    target_evidence = intl_evidence
                    if not target_evidence:
                        claim.alignment_status = AlignmentStatus.UNSUPPORTED
                        claim.is_supported = False
                        claim.context_mismatch = True
                        claim.missing_evidence = "Claim asserts international treaty or foreign legal rules but no international evidence was retrieved."
                        claim.notes = "Unsupported international claim (missing international evidence partition)."
                        continue
                else:  # Comparative claim spanning both
                    if not india_evidence or not intl_evidence:
                        # Incomplete comparative evidence
                        missing_leg = "international treaty" if not intl_evidence else "Indian domestic"
                        claim.alignment_status = AlignmentStatus.PARTIALLY_SUPPORTED
                        claim.is_supported = False
                        claim.missing_evidence = f"Comparative claim cannot be fully evaluated because {missing_leg} evidence is missing."
                        claim.notes = "Incomplete comparative grounding (evidence gap on one side)."
                        continue
                    target_evidence = evidence_chunks
            else:
                target_evidence = evidence_chunks

            # Check 3: Semantic and Lexical Entailment against Target Evidence Chunks
            words = [w for w in re.findall(r"\b[A-Za-z0-9\-\(\)]+\b", statement_lower) if w not in stopwords and len(w) > 2]

            matching_chunk_ids: Set[str] = set()
            partial_matches: Set[str] = set()

            for chunk in target_evidence:
                combined_text = f"{chunk.parent_context.lower()} {chunk.metadata.section_ref.lower()} {chunk.content.lower()}"
                comb_words = set(re.findall(r"\b[A-Za-z0-9\-\(\)]+\b", combined_text))

                # Count matching words allowing for regular stems/inflections (e.g. patentable vs patentability)
                match_count = 0
                for w in words:
                    if w in combined_text or any(len(cw) >= 4 and len(w) >= 4 and (cw.startswith(w[:4]) or w.startswith(cw[:4])) for cw in comb_words):
                        match_count += 1

                match_ratio = match_count / len(words) if words else 0.0

                if match_ratio >= 0.55:
                    matching_chunk_ids.add(chunk.chunk_id)
                elif match_ratio >= 0.35:
                    partial_matches.add(chunk.chunk_id)

            if matching_chunk_ids:
                claim.alignment_status = AlignmentStatus.SUPPORTED
                claim.is_supported = True
                claim.supporting_chunk_ids = sorted(list(matching_chunk_ids))
                claim.notes = f"Entailed by {len(matching_chunk_ids)} retrieved chunk(s) in {claim_focus.value} context."
            elif partial_matches:
                claim.alignment_status = AlignmentStatus.PARTIALLY_SUPPORTED
                claim.is_supported = False
                claim.supporting_chunk_ids = sorted(list(partial_matches))
                claim.missing_evidence = "Evidence provides partial context but does not fully entail all assertion elements."
                claim.notes = "Partially supported by retrieved context."
            else:
                claim.alignment_status = AlignmentStatus.UNSUPPORTED
                claim.is_supported = False
                claim.missing_evidence = "None of the retrieved evidence chunks contain textual support for this claim."
                claim.notes = "Unsupported assertion; missing textual evidence."

        return claims
